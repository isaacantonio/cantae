import { api, instrumentalUrl } from "./api.js";
import { AudioEngine } from "./audio-engine.js";
import { LyricsRenderer } from "./lyrics-view.js";
import { loadSession } from "./config.js";
import { changed, fmt, mark, nudge, startsOf } from "./timing-editor.js";

const $ = (id) => document.getElementById(id);

const STATE_LABEL = {
  queued: ["Na fila", ""],
  downloading: ["Baixando", "warn"],
  separating: ["Separando voz", "warn"],
  awaiting_lyrics: ["Aguardando letra", "warn"],
  aligning: ["Alinhando", "warn"],
  done: ["Pronta", "ok"],
  error: ["Erro", "err"],
};

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const fmtTime = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;

let jobs = [];
let editing = null;
let knownDone = new Set();

async function refreshJobs() {
  try {
    jobs = await api.jobs();
  } catch {
    return;
  }
  const body = $("jobs");
  if (!jobs.length) {
    body.innerHTML = `<tr><td colspan="4" class="muted">Nenhuma música na fila.</td></tr>`;
  } else {
    body.innerHTML = jobs
      .slice()
      .reverse()
      .map((j) => {
        const [label, cls] = STATE_LABEL[j.state] || [j.state, ""];
        const review = j.state === "awaiting_lyrics" ? `<button data-edit="${j.id}">Revisar letra</button> ` : "";
        const busy = ["downloading", "separating", "aligning"].includes(j.state);
        const discardLabel = j.state === "done" ? "Tirar da lista" : "Descartar";
        const action = review + (busy ? "" : `<button class="secondary mini" data-discard="${j.id}" title="Remove da lista e apaga os arquivos temporários">${discardLabel}</button>`);
        const name = j.title ? `${esc(j.artist || "")}${j.artist ? " — " : ""}${esc(j.title)}` : "—";
        return `<tr><td class="muted" style="max-width:280px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(j.source)}</td>
          <td>${name}</td><td><span class="pill ${cls}">${label}</span> <span class="muted">${esc(j.message)}</span></td><td>${action}</td></tr>`;
      })
      .join("");
  }
  const done = jobs.filter((j) => j.state === "done").map((j) => j.id);
  if (done.some((id) => !knownDone.has(id))) {
    done.forEach((id) => knownDone.add(id));
    refreshSongs();
  }
}

$("jobs").addEventListener("click", async (e) => {
  const discard = e.target.dataset.discard;
  if (discard) {
    const j = jobs.find((x) => x.id === discard);
    if (j.state !== "done" && !confirm("Descartar esta música da fila? O que já foi baixado e separado será apagado.")) return;
    try {
      await api.discardJob(discard);
    } catch (err) {
      alert(err.message);
    }
    if (editing === discard) $("lyrics-panel").classList.add("hidden");
    refreshJobs();
    return;
  }
  const id = e.target.dataset.edit;
  if (!id) return;
  const j = jobs.find((x) => x.id === id);
  editing = id;
  $("ly-artist").value = j.artist || "";
  $("ly-title").value = j.title || "";
  showSuggestion(j);
  $("ly-error").textContent = "";
  $("lyrics-panel").classList.remove("hidden");
  $("lyrics-panel").scrollIntoView({ behavior: "smooth" });
});

const LYRICS_SOURCE = { online: ["🌐 Da internet", "ok"], ai: ["🤖 Escrita pela IA", "warn"] };
let suggested = "";

/** Preenche a letra sugerida e diz de onde ela veio. */
function showSuggestion(j) {
  suggested = j.suggestion || "";
  $("ly-text").value = suggested;
  const [label, cls] = LYRICS_SOURCE[j.lyricsSource] || ["", ""];
  $("ly-source").textContent = label;
  $("ly-source").className = `pill ${cls}${label ? "" : " hidden"}`;
  $("ly-note").textContent = j.message || "";
}

$("ly-search").onclick = async () => {
  const typed = $("ly-text").value.trim();
  if (typed && typed !== suggested.trim() && !confirm("Você mudou a letra. Trocar pelo que for encontrado na internet?")) return;
  const id = editing;
  $("ly-search").disabled = true;
  $("ly-error").textContent = "";
  $("ly-note").textContent = "Buscando…";
  try {
    const j = await api.searchLyrics(id, $("ly-artist").value, $("ly-title").value);
    if (editing === id) showSuggestion(j);
  } catch (err) {
    if (editing === id) $("ly-note").textContent = err.message;
  } finally {
    $("ly-search").disabled = false;
  }
};

$("ly-confirm").onclick = async () => {
  try {
    await api.confirmLyrics(editing, $("ly-artist").value, $("ly-title").value, $("ly-text").value);
    $("lyrics-panel").classList.add("hidden");
    refreshJobs();
  } catch (err) {
    $("ly-error").textContent = err.message;
  }
};
$("ly-cancel").onclick = () => $("lyrics-panel").classList.add("hidden");

$("add-links").onclick = async () => {
  const links = $("links").value.split("\n").map((s) => s.trim()).filter(Boolean);
  for (const l of links) await api.submit(l);
  $("links").value = "";
  refreshJobs();
};

$("add-files").onclick = async () => {
  for (const f of $("files").files) await api.upload(f);
  $("files").value = "";
  refreshJobs();
};

async function refreshSongs() {
  const songs = await api.songs();
  $("songs").innerHTML = songs.length
    ? songs
        .map((s) => `<tr><td>${esc(s.title)}</td><td>${esc(s.artist || "")}</td><td>${fmtTime(s.durationS)}</td>
          <td><button class="secondary" data-preview="${s.id}">Prévia e ajustes</button></td></tr>`)
        .join("")
    : `<tr><td colspan="4" class="muted">Nenhuma música preparada ainda.</td></tr>`;
}

// ---------- Prévia e ajustes ----------
let engine = null;
let song = null;
let buffer = null;
let raf = null;
let savedStarts = [];
let starts = [];
let tapIndex = null; // linha que o próximo Espaço vai marcar
const renderer = new LyricsRenderer($("pv-current"), $("pv-next"));
const outputDelayS = () => (loadSession().latencyMs || 0) / 2000;
const syncS = () => Number($("pv-sync").value) / 1000;
/** Tempo da letra que está aparecendo agora (mesma conta do jogo). */
const lyricTime = () => engine.currentTime() - outputDelayS() - syncS();

/** Linhas com os inícios editados (palavras andam junto), para a prévia. */
function editedLines() {
  return song.lines.map((l, i) => {
    const d = starts[i] - l.start;
    if (Math.abs(d) < 0.001) return l;
    return { ...l, start: l.start + d, end: l.end + d, words: l.words.map((w) => ({ ...w, start: w.start + d, end: w.end + d })) };
  });
}

function renderTimingList() {
  $("timing-list").innerHTML = song.lines
    .map(
      (l, i) => `<div class="timing-row${starts[i] !== savedStarts[i] ? " edited" : ""}" data-i="${i}">
        <span class="t">${fmt(starts[i])}</span>
        <button class="secondary mini" data-act="minus" title="Adiantar 0,1 s">−</button>
        <button class="secondary mini" data-act="plus" title="Atrasar 0,1 s">+</button>
        <button class="secondary mini" data-act="play" title="Ouvir a partir desta linha">▶</button>
        <button class="secondary mini${song.short?.endLine === i ? " short-end" : ""}" data-act="short" title="A versão curta termina nesta linha">✂</button>
        <span class="txt">${esc(l.text)}</span>
      </div>${song.short?.endLine === i ? `<div class="short-cut">✂ A versão curta termina aqui (${Math.round(song.short.singingS)} s de canto)</div>` : ""}`,
    )
    .join("");
  const dirty = changed(starts, savedStarts);
  $("timing-save").disabled = !dirty;
  $("timing-undo").disabled = !dirty;
  $("timing-status").textContent = dirty ? "Há alterações não salvas." : "";
}

function highlightRows(t) {
  let cur = -1;
  starts.forEach((s, i) => {
    if (t >= s) cur = i;
  });
  document.querySelectorAll(".timing-row").forEach((row) => {
    const i = Number(row.dataset.i);
    row.classList.toggle("current", i === cur);
    row.classList.toggle("tap-next", i === tapIndex);
  });
}

function tick() {
  const t = lyricTime();
  renderer.update(editedLines(), t);
  highlightRows(t);
  raf = requestAnimationFrame(tick);
}

function playFrom(seconds) {
  if (!buffer) return;
  renderer.shown = null;
  cancelAnimationFrame(raf);
  engine.play(buffer, { offset: Math.max(0, seconds) }).then(() => {
    cancelAnimationFrame(raf);
    stopTapping();
  });
  tick();
}

function stopAll() {
  engine?.stop();
  cancelAnimationFrame(raf);
  stopTapping();
}

$("songs").addEventListener("click", async (e) => {
  const id = e.target.dataset.preview;
  if (!id) return;
  engine = engine || new AudioEngine();
  stopAll();
  song = await api.song(id);
  savedStarts = startsOf(song.lines);
  starts = savedStarts.slice();
  $("pv-title").textContent = `${song.artist ? song.artist + " — " : ""}${song.title}`;
  $("pv-sync").value = song.syncOffsetMs;
  $("pv-sync-val").textContent = song.syncOffsetMs;
  $("pv-current").textContent = "Carregando…";
  $("pv-next").textContent = "";
  renderTimingList();
  $("preview-panel").classList.remove("hidden");
  $("preview-panel").scrollIntoView({ behavior: "smooth" });
  buffer = await engine.loadBuffer(instrumentalUrl(id));
  $("pv-current").textContent = "Pronto para tocar";
  renderer.shown = null;
});

$("pv-play").onclick = () => playFrom(0);
$("pv-stop").onclick = stopAll;
$("pv-sync").oninput = (e) => ($("pv-sync-val").textContent = e.target.value);
$("pv-save").onclick = async () => {
  await api.setSync(song.id, Number($("pv-sync").value));
  song.syncOffsetMs = Number($("pv-sync").value);
  $("pv-save").textContent = "Salvo!";
  setTimeout(() => ($("pv-save").textContent = "Salvar atraso geral"), 1500);
};

// Ajuste fino por linha
$("timing-list").addEventListener("click", (e) => {
  const act = e.target.dataset.act;
  const row = e.target.closest(".timing-row");
  if (!act || !row) return;
  const i = Number(row.dataset.i);
  if (act === "minus") starts = nudge(starts, i, -0.1);
  if (act === "plus") starts = nudge(starts, i, 0.1);
  if (act === "play") {
    playFrom(starts[i] + syncS() + outputDelayS() - 2);
    return;
  }
  if (act === "short") {
    api
      .setShortEnd(song.id, song.short?.endLine === i ? null : i) // clicar de novo volta para a escolha automática
      .then((r) => {
        song.short = r.short;
        renderTimingList();
        $("timing-status").textContent = r.short ? "Versão curta atualizada." : "Esta música fica sem versão curta (já é curta).";
      })
      .catch((err) => ($("timing-status").textContent = err.message));
    return;
  }
  renderTimingList();
});

// Marcar no ritmo
function stopTapping() {
  tapIndex = null;
  $("tap-start").textContent = "🎯 Marcar no ritmo";
  $("tap-help").textContent = "";
  document.querySelectorAll(".timing-row.tap-next").forEach((r) => r.classList.remove("tap-next"));
}

$("tap-start").onclick = () => {
  if (tapIndex !== null) {
    stopAll();
    return;
  }
  // começa da linha selecionada (a última em que você clicou ▶) ou do início
  const first = Number(document.querySelector(".timing-row.current")?.dataset.i ?? 0);
  tapIndex = first;
  $("tap-start").textContent = "■ Parar de marcar";
  $("tap-help").textContent = "Aperte Espaço quando a linha destacada começar a ser cantada.";
  playFrom(starts[first] + syncS() + outputDelayS() - 3);
};

document.addEventListener("keydown", (e) => {
  if (tapIndex === null || e.code !== "Space") return;
  e.preventDefault();
  starts = mark(starts, tapIndex, lyricTime());
  tapIndex += 1;
  renderTimingList();
  if (tapIndex >= starts.length) stopAll();
});

// Acerto automático: compara o início de cada linha com o momento em que a voz original começa.
$("auto-timing").onclick = async () => {
  if (changed(starts, savedStarts) && !confirm("Você tem ajustes não salvos, que serão descartados. Continuar?")) return;
  $("timing-status").textContent = "Analisando a voz…";
  try {
    const { changes } = await api.autoTiming(song.id, false);
    if (!changes.length) {
      $("timing-status").textContent = "Tudo certo: nenhuma linha precisa de ajuste.";
      return;
    }
    const list = changes
      .map((c) => `• ${fmt(c.before)} → ${fmt(c.after)} (${c.after > c.before ? "+" : ""}${(c.after - c.before).toFixed(2)} s)  ${c.text.slice(0, 40)}`)
      .join("\n");
    if (!confirm(`${changes.length} linha(s) começam em outro momento na voz original:\n\n${list}\n\nAplicar?`)) {
      $("timing-status").textContent = "";
      return;
    }
    await api.autoTiming(song.id, true);
    song = await api.song(song.id);
    savedStarts = startsOf(song.lines);
    starts = savedStarts.slice();
    renderTimingList();
    $("timing-status").textContent = `${changes.length} linha(s) acertada(s). Ouça com ▶ para conferir.`;
  } catch (err) {
    $("timing-status").textContent = err.message;
  }
};

$("timing-undo").onclick = () => {
  starts = savedStarts.slice();
  renderTimingList();
};

$("timing-save").onclick = async () => {
  try {
    await api.setTiming(song.id, starts);
    song = await api.song(song.id);
    savedStarts = startsOf(song.lines);
    starts = savedStarts.slice();
    renderTimingList();
    $("timing-status").textContent = "Tempos salvos!";
  } catch (err) {
    $("timing-status").textContent = err.message;
  }
};

// Refazer / apagar
$("pv-reprocess").onclick = async () => {
  if (!confirm(`Refazer letra e alinhamento de "${song.title}"?\nA música vai para a fila; revise a letra e confirme.`)) return;
  stopAll();
  await api.reprocess(song.id);
  await refreshJobs();
  document.getElementById("jobs").scrollIntoView({ behavior: "smooth" });
};

$("pv-delete").onclick = async () => {
  if (!confirm(`Apagar "${song.title}" da biblioteca?\nOs arquivos da música serão excluídos e isso não pode ser desfeito.`)) return;
  stopAll();
  await api.deleteSong(song.id);
  song = null;
  $("preview-panel").classList.add("hidden");
  refreshSongs();
};

async function refreshDisk() {
  const { freeGb } = await api.disk();
  $("disk").textContent = `${freeGb} GB`;
}

refreshJobs();
refreshSongs();
refreshDisk();
setInterval(refreshJobs, 2000);
