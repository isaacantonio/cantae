import { api, instrumentalUrl } from "./api.js";
import { AudioEngine } from "./audio-engine.js";
import { LyricsRenderer } from "./lyrics-view.js";
import { loadSession } from "./config.js";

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
        const action = j.state === "awaiting_lyrics" ? `<button data-edit="${j.id}">Revisar letra</button>` : "";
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

$("jobs").addEventListener("click", (e) => {
  const id = e.target.dataset.edit;
  if (!id) return;
  const j = jobs.find((x) => x.id === id);
  editing = id;
  $("ly-artist").value = j.artist || "";
  $("ly-title").value = j.title || "";
  $("ly-text").value = j.suggestion || "";
  $("ly-error").textContent = j.suggestion ? "" : "Letra não encontrada automaticamente: cole a letra.";
  $("lyrics-panel").classList.remove("hidden");
  $("lyrics-panel").scrollIntoView({ behavior: "smooth" });
});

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
          <td><button class="secondary" data-preview="${s.id}">Prévia</button></td></tr>`)
        .join("")
    : `<tr><td colspan="4" class="muted">Nenhuma música preparada ainda.</td></tr>`;
}

// ---------- Prévia ----------
let engine = null;
let song = null;
let buffer = null;
let raf = null;
const renderer = new LyricsRenderer($("pv-current"), $("pv-next"));
const outputDelayS = () => (loadSession().latencyMs || 0) / 2000;

$("songs").addEventListener("click", async (e) => {
  const id = e.target.dataset.preview;
  if (!id) return;
  engine = engine || new AudioEngine();
  engine.stop();
  song = await api.song(id);
  $("pv-title").textContent = `${song.artist ? song.artist + " — " : ""}${song.title}`;
  $("pv-sync").value = song.syncOffsetMs;
  $("pv-sync-val").textContent = song.syncOffsetMs;
  $("pv-current").textContent = "Carregando…";
  $("pv-next").textContent = "";
  $("preview-panel").classList.remove("hidden");
  $("preview-panel").scrollIntoView({ behavior: "smooth" });
  buffer = await engine.loadBuffer(instrumentalUrl(id));
  $("pv-current").textContent = "Pronto para tocar";
  renderer.shown = null;
});

function tick() {
  const t = engine.currentTime() - outputDelayS() - Number($("pv-sync").value) / 1000;
  renderer.update(song.lines, t);
  raf = requestAnimationFrame(tick);
}

$("pv-play").onclick = () => {
  if (!buffer) return;
  renderer.shown = null;
  engine.play(buffer).then(() => cancelAnimationFrame(raf));
  cancelAnimationFrame(raf);
  tick();
};
$("pv-stop").onclick = () => {
  engine?.stop();
  cancelAnimationFrame(raf);
};
$("pv-sync").oninput = (e) => ($("pv-sync-val").textContent = e.target.value);
$("pv-save").onclick = async () => {
  await api.setSync(song.id, Number($("pv-sync").value));
  $("pv-save").textContent = "Salvo!";
  setTimeout(() => ($("pv-save").textContent = "Salvar ajuste"), 1500);
};

async function refreshDisk() {
  const { freeGb } = await api.disk();
  $("disk").textContent = `${freeGb} GB`;
}

refreshJobs();
refreshSongs();
refreshDisk();
setInterval(refreshJobs, 2000);
