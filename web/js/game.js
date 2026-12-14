import { api, coverUrl, instrumentalUrl, saveResultSafe, vocalsUrl } from "./api.js";
import { confetti, countUp } from "./confetti.js";
import { cheerFor, maxScore, medalsFor } from "./medals.js";
import { PitchLine } from "./pitch-line.js";
import { AudioEngine, listInputs } from "./audio-engine.js";
import { loadScoringConfig, loadSession, saveSession } from "./config.js";
import { LyricsRenderer, nextEntryIn } from "./lyrics-view.js";
import { signedSemitones } from "./pitch.js";
import { LiveScorer } from "./scoring.js";
import { encodeWav } from "./wav.js";

const $ = (id) => document.getElementById(id);
const SCREENS = ["screen-setup", "screen-library", "screen-stage", "screen-result"];
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

const HELP = {
  A: "A voz vai do microfone direto para a caixa. O computador ouve o ambiente, com cancelamento de eco.",
  B: "O microfone está ligado no computador. A voz é devolvida para a caixa; prefira caixa ligada por cabo.",
};

let cfg;
let engine;
let session = loadSession();
let selectedSong = null;
let round = null;
let currentScreen = null;
let lastResult = null; // para o celular mostrar o resultado

function show(screen) {
  currentScreen = screen;
  SCREENS.forEach((s) => $(s).classList.toggle("hidden", s !== screen));
  $("topbar").classList.toggle("hidden", screen === "screen-stage");
}

const scenario = () => document.querySelector('input[name="scenario"]:checked').value;

// ---------------- Configuração ----------------
async function openSetup() {
  show("screen-setup");
  const inputs = await listInputs();
  $("device").innerHTML = inputs.map((d, i) => `<option value="${d.deviceId}">${esc(d.label || `Microfone ${i + 1}`)}</option>`).join("");
  if (session.deviceId) $("device").value = session.deviceId;
  document.querySelectorAll('input[name="scenario"]').forEach((r) => (r.checked = r.value === (session.scenario || "A")));
  updateScenarioHelp();
  $("latency-out").textContent = session.latencyMs != null ? `${session.latencyMs} ms` : "—";
  $("noise-out").textContent = session.voiceThreshold != null ? `limiar ${session.voiceThreshold.toFixed(3)}` : "—";
}

function updateScenarioHelp() {
  $("scenario-help").textContent = HELP[scenario()];
  $("noise-box").style.opacity = scenario() === "A" ? 1 : 0.5;
}

async function applyMic() {
  await engine.openMic({ deviceId: $("device").value, scenario: scenario() });
  // O retorno (voz na caixa) só liga durante a música; fora dela evita microfonia.
  engine.enableMonitor(false);
  session = saveSession({ deviceId: $("device").value, scenario: scenario() });
}

document.querySelectorAll('input[name="scenario"]').forEach((r) => r.addEventListener("change", updateScenarioHelp));

$("btn-latency").onclick = async () => {
  $("latency-out").textContent = "medindo…";
  try {
    await applyMic();
    const ms = await engine.measureLatency();
    session = saveSession({ latencyMs: ms });
    $("latency-out").textContent = `${ms} ms`;
  } catch (err) {
    $("latency-out").textContent = err.message;
  }
};

$("btn-noise").onclick = async () => {
  $("noise-out").textContent = "medindo…";
  try {
    await applyMic();
    const songs = await api.songs();
    let stopMusic = () => {};
    if (songs.length) {
      const buf = await engine.loadBuffer(instrumentalUrl(songs[0].id));
      engine.play(buf, { offset: Math.min(30, buf.duration / 3) });
      stopMusic = () => engine.stop();
    }
    await new Promise((r) => setTimeout(r, 600));
    engine.voiceThreshold = 0;
    await engine.measureNoise(4);
    stopMusic();
    session = saveSession({ voiceThreshold: engine.voiceThreshold });
    $("noise-out").textContent = `limiar ${engine.voiceThreshold.toFixed(3)}`;
  } catch (err) {
    $("noise-out").textContent = err.message;
  }
};

$("setup-done").onclick = async () => {
  try {
    await applyMic();
    if (session.voiceThreshold) engine.voiceThreshold = session.voiceThreshold;
    session = saveSession({ configured: true });
    openLibrary();
  } catch (err) {
    $("setup-error").textContent = `Não foi possível abrir o microfone: ${err.message}`;
  }
};

$("open-setup").onclick = (e) => {
  e.preventDefault();
  openSetup();
};

// ---------------- Biblioteca ----------------
let allSongs = [];
let ranking = { players: [] };
const norm = (s) =>
  String(s ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase();

async function openLibrary() {
  show("screen-library");
  allSongs = await api.songs();
  $("empty-library").style.display = allSongs.length ? "none" : "block";
  selectedSong = null;
  renderGrid();
  updateLengthSwitch();
  updateStartButton();
  $("singer").focus();
  try {
    const [players, rank] = await Promise.all([api.players(), api.ranking()]);
    ranking = rank;
    $("players").innerHTML = players.map((p) => `<option value="${esc(p.name)}">`).join("");
    updatePlayerHint();
  } catch {
    /* ranking indisponível: segue sem autocompletar */
  }
}

function renderGrid() {
  const q = norm($("search").value);
  const songs = allSongs.filter((s) => !q || norm(`${s.title} ${s.artist || ""}`).includes(q));
  $("song-grid").innerHTML = songs.length
    ? songs
        .map(
          (s) => `<div class="song-card${s.id === selectedSong ? " selected" : ""}" data-id="${s.id}">
        ${s.hasCover ? `<img src="${coverUrl(s.id)}" alt="">` : `<div class="cover">♫</div>`}
        <div class="meta"><div class="title">${esc(s.title)}</div><div class="muted">${esc(s.artist || "")}</div></div>
      </div>`,
        )
        .join("")
    : allSongs.length
      ? `<p class="muted">Nenhuma música encontrada para “${esc($("search").value)}”.</p>`
      : "";
}
$("search").addEventListener("input", renderGrid);

$("song-grid").addEventListener("click", (e) => {
  const card = e.target.closest(".song-card");
  if (!card) return;
  document.querySelectorAll(".song-card").forEach((c) => c.classList.toggle("selected", c === card));
  selectedSong = card.dataset.id;
  updateLengthSwitch();
  updateStartButton();
});

const isPractice = () => document.querySelector('input[name="mode"]:checked').value === "practice";
const isShort = () => document.querySelector('input[name="length"]:checked').value === "short";

/** A versão curta só existe para músicas longas: desliga a opção quando não há. */
function updateLengthSwitch() {
  const song = allSongs.find((s) => s.id === selectedSong);
  const shortInput = document.querySelector('input[name="length"][value="short"]');
  shortInput.disabled = !!song && !song.shortS;
  if (shortInput.disabled && shortInput.checked) document.querySelector('input[name="length"][value="full"]').checked = true;
  shortInput.parentElement.title = shortInput.disabled
    ? "Esta música já é curta."
    : song
      ? `Termina em ${fmtTime(song.shortS)} (completa: ${fmtTime(song.durationS)}).`
      : "";
}

function fmtTime(s) {
  return `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
}

function updateStartButton() {
  const singer = $("singer").value.trim();
  const song = allSongs.find((s) => s.id === selectedSong);
  $("btn-start").disabled = !(song && singer);
  $("btn-start").textContent = isPractice() ? "Treinar!" : "Cantar!";
  const missing = [!singer && "escreva o nome", !song && "escolha uma música"].filter(Boolean);
  $("play-summary").innerHTML = missing.length
    ? `<span class="muted">Para começar, ${missing.join(" e ")}.</span>`
    : `🎤 <b>${esc(singer)}</b> vai ${isPractice() ? "treinar" : "cantar"} <b>${esc(song.title)}</b>${
        isShort() && song.shortS ? ` <span class="muted">(versão curta, até ${fmtTime(song.shortS)})</span>` : ""
      }`;
}

function updatePlayerHint() {
  const id = norm($("singer").value);
  const p = id && ranking.players.find((x) => x.id === id);
  $("player-hint").textContent = isPractice()
    ? "Treino: a nota não entra no ranking. A voz guia ajuda a aprender a música."
    : p
      ? `Bem-vindo(a) de volta, ${p.name}! ${p.total} pts no ranking (${p.songs} ${p.songs === 1 ? "música" : "músicas"}).`
      : "";
}

$("singer").addEventListener("input", () => {
  updateStartButton();
  updatePlayerHint();
});
document.querySelectorAll('input[name="mode"]').forEach((r) =>
  r.addEventListener("change", () => {
    $("guide-box").classList.toggle("hidden", !isPractice());
    updateStartButton();
    updatePlayerHint();
  }),
);
document.querySelectorAll('input[name="length"]').forEach((r) => r.addEventListener("change", updateStartButton));
$("guide").addEventListener("input", (e) => ($("guide-val").textContent = `${e.target.value}%`));

$("btn-start").onclick = () =>
  startRound(selectedSong, $("singer").value.trim(), {
    practice: isPractice(),
    short: isShort(),
    guideVolume: Number($("guide").value) / 100,
  }).catch(
    (err) => {
      round = null;
      alert(err.message);
      openLibrary().catch(() => {});
    },
  );

// ---------------- Rodada ----------------
let showPitchLine = localStorage.getItem("cantae.pitchLine") !== "off";
let lastBuffer = null;

async function startRound(songId, singer, { practice = false, short = false, guideVolume = 0.35 } = {}) {
  if (!engine.stream) await applyMic();
  const full = await api.song(songId);
  // Versão curta: só as linhas até o fim do refrão escolhido contam, e os pontos são proporcionais.
  const cut = short && full.short ? full.short : null;
  const song = cut ? { ...full, lines: full.lines.slice(0, cut.endLine + 1) } : full;
  // A próxima pessoa costuma cantar a mesma música: reaproveita o áudio já decodificado.
  if (lastBuffer?.id !== songId) lastBuffer = { id: songId, buffer: await engine.loadBuffer(instrumentalUrl(songId)) };
  const buffer = lastBuffer.buffer;
  const guide = practice ? await engine.loadBuffer(vocalsUrl(songId)) : null;
  const latencyS = (session.latencyMs || 0) / 1000;
  round = {
    song,
    singer,
    buffer,
    practice,
    guideVolume,
    short: !!cut,
    factor: cut ? cut.factor : 1,
    endS: cut ? cut.endS : null,
    scorer: new LiveScorer(song, cfg),
    renderer: new LyricsRenderer($("line-current"), $("line-next")),
    pitchLine: new PitchLine($("pitch-line"), song.melody),
    latencyS,
    displayDelayS: latencyS / 2 + (song.syncOffsetMs || 0) / 1000,
    sent: new Set(),
    sessionId: (await api.verifyStart(songId, session.scenario || "A", cut ? song.lines.length : null)).sessionId,
    enteredCount: 0,
    paused: false,
    ended: false,
    raf: null,
  };

  show("screen-stage");
  $("stage-song").textContent = `${song.artist ? song.artist + " — " : ""}${song.title}`;
  $("stage-singer").textContent = singer;
  $("score").textContent = "0";
  $("feedback").textContent = "";
  $("pitch-arrow").textContent = "";
  $("line-current").innerHTML = "";
  $("line-next").textContent = "";
  $("practice-badge").classList.toggle("hidden", !practice);
  $("pitch-line").classList.toggle("hidden", !showPitchLine);
  $("stage-keys").textContent =
    "Espaço: pausar · N: encerrar música · Esc: sair · L: linha de afinação" + (practice ? " · ↑↓: volume da voz guia" : "");

  for (const n of ["3", "2", "1"]) {
    $("countdown").textContent = n;
    $("countdown").classList.remove("hidden");
    await new Promise((r) => setTimeout(r, 800));
  }
  $("countdown").classList.add("hidden");

  engine.enableMonitor((session.scenario || "A") === "B");
  engine.play(buffer, { guide, guideVolume, endAt: round.endS }).then(() => endRound());
  round.offFrame = engine.onFrame(onFrame);
  tick();
}

function onFrame(t, f) {
  if (!round || round.ended) return;
  const scoreT = t - round.latencyS;
  round.scorer.addFrame(scoreT, { voiced: f.voiced, hz: f.hz });
  round.pitchLine.push(scoreT, f.hz, cfg.pitchFullSemitones);

  const mel = round.song.melody;
  const ref = mel.hz[Math.round(scoreT / mel.hopS)];
  if (f.hz && ref > 0) {
    const d = signedSemitones(f.hz, ref);
    $("pitch-arrow").textContent = d < -cfg.pitchFullSemitones ? "▲" : d > cfg.pitchFullSemitones ? "▼" : "●";
  } else {
    $("pitch-arrow").textContent = "";
  }
}

function sendFinishedLines(force = false) {
  const now = engine.currentTime();
  round.song.lines.forEach((line, i) => {
    if (round.sent.has(i) || !line.words.length) return;
    const t0 = line.start + round.latencyS - 0.3;
    const t1 = line.end + round.latencyS + 0.5;
    if (!force && now < t1 + 0.1) return;
    if (now < t0) return;
    round.sent.add(i);
    const samples = engine.takeSegment(t0, Math.min(t1, now));
    if (samples.length < engine.sampleRate * 0.3) return;
    api.verifyLine(round.sessionId, i, encodeWav(samples, engine.sampleRate)).catch(() => {});
  });
}

function tick() {
  if (!round || round.ended) return;
  const t = engine.currentTime();
  const lines = round.song.lines;
  round.renderer.update(lines, t - round.displayDelayS);
  if (showPitchLine) round.pitchLine.draw(t - round.latencyS);

  const snap = round.scorer.snapshot();
  $("score").textContent = Math.round(snap.total * round.factor);
  const entered = round.scorer.lines.filter((l) => l.entered).length;
  if (entered > round.enteredCount) {
    round.enteredCount = entered;
    $("feedback").textContent = "No tempo!";
    clearTimeout(round.feedbackTimer);
    round.feedbackTimer = setTimeout(() => ($("feedback").textContent = ""), 1200);
  }

  const gap = nextEntryIn(lines, t - round.displayDelayS);
  $("next-entry").classList.toggle("hidden", gap === null);
  if (gap !== null) $("next-entry").textContent = `Prepare-se… ${Math.ceil(gap)}`;

  $("progress").style.width = `${Math.min(100, (t / (round.endS || round.buffer.duration)) * 100)}%`;
  sendFinishedLines();
  round.raf = requestAnimationFrame(tick);
}

async function endRound({ abort = false } = {}) {
  if (!round || round.ended) return;
  round.ended = true;
  cancelAnimationFrame(round.raf);
  round.offFrame?.();
  engine.enableMonitor(false);
  if (round.paused) await engine.resume();
  engine.stop();

  if (abort) {
    api.verifyFinish(round.sessionId).catch(() => {});
    round = null;
    openLibrary();
    return;
  }

  // Avança o placar até o fim, para encerrar todas as linhas cantadas.
  round.scorer.addFrame(1e9, { voiced: false, hz: null });
  const live = round.scorer.snapshot();
  sendFinishedLines(true);

  show("screen-result");
  $("verifying").classList.remove("hidden");
  $("result").classList.add("hidden");

  let words = { ratio: 0, bonus: 0 };
  let verified = false;
  try {
    words = await api.verifyFinish(round.sessionId);
    verified = true;
  } catch {
    /* verificação indisponível: segue sem bônus */
  }
  const r = round;
  round = null;
  // Medalhas e comentário olham a qualidade do canto; os pontos são proporcionais ao trecho cantado.
  const quality = { timing: live.timing, pitch: live.pitch, ratio: words.ratio, total: live.total + words.bonus, verified };
  const f = r.factor;
  const pts = { timing: Math.round(live.timing * f), pitch: Math.round(live.pitch * f), bonus: Math.round(words.bonus * f) };
  const total = pts.timing + pts.pitch + pts.bonus;
  lastResult = { singer: r.singer, title: r.song.title, total, practice: r.practice };

  $("result-singer").textContent = `${r.singer} · ${r.song.title}${r.short ? " · versão curta" : ""}${r.practice ? " · treino" : ""}`;
  $("result-cheer").textContent = cheerFor(quality.total, cfg);
  $("result-live").textContent = pts.timing + pts.pitch;
  $("result-timing").textContent = pts.timing;
  $("result-pitch").textContent = pts.pitch;
  $("result-bonus").textContent = `+${pts.bonus}`;
  $("result-ratio").textContent = `${Math.round(words.ratio * 100)}%`;
  $("result-medals").innerHTML = medalsFor(quality, cfg)
    .map((m) => `<div class="medal"><div class="icon">${m.icon}</div><b>${esc(m.title)}</b><span class="muted">${esc(m.text)}</span></div>`)
    .join("");
  $("result-rank").textContent = r.practice
    ? "Treino: esta nota não entra no ranking."
    : r.short
      ? `Versão curta: vale até ${Math.round(maxScore(cfg) * f)} pts (${Math.round(f * 100)}% da música).`
      : "";
  $("result-total").textContent = "0";
  $("verifying").classList.add("hidden");
  $("result").classList.remove("hidden");
  if (quality.total / maxScore(cfg) >= 0.65) confetti($("confetti"));
  countUp($("result-total"), total);

  if (r.practice) return;
  const saved = await saveResultSafe({
    name: r.singer,
    songId: r.song.id,
    title: r.song.title,
    artist: r.song.artist,
    scenario: session.scenario,
    timing: pts.timing,
    pitch: pts.pitch,
    liveScore: pts.timing + pts.pitch,
    wordsRatio: words.ratio,
    wordsBonus: pts.bonus,
    total,
    short: r.short,
  });
  $("result-rank").textContent = saved?.player
    ? `${saved.player.name}: ${saved.player.position}º lugar no ranking, com ${saved.player.total} pts no total.`
    : "Placar guardado; vai para o ranking quando o servidor voltar.";
}

$("btn-next").onclick = () => openLibrary();

async function togglePause() {
  if (!round || round.ended) return;
  round.paused = !round.paused;
  if (round.paused) await engine.pause();
  else await engine.resume();
  $("feedback").textContent = round.paused ? "Pausado" : "";
}

document.addEventListener("keydown", async (e) => {
  if (!round || round.ended) return;
  if (e.code === "Space") {
    e.preventDefault();
    togglePause();
  } else if (e.key === "n" || e.key === "N") {
    endRound();
  } else if (e.key === "Escape") {
    endRound({ abort: true });
  } else if (e.key === "l" || e.key === "L") {
    showPitchLine = !showPitchLine;
    localStorage.setItem("cantae.pitchLine", showPitchLine ? "on" : "off");
    $("pitch-line").classList.toggle("hidden", !showPitchLine);
  } else if (round.practice && (e.key === "ArrowUp" || e.key === "ArrowDown")) {
    e.preventDefault();
    round.guideVolume = Math.min(1, Math.max(0, round.guideVolume + (e.key === "ArrowUp" ? 0.1 : -0.1)));
    engine.setGuideVolume(round.guideVolume);
    $("feedback").textContent = `Voz guia ${Math.round(round.guideVolume * 100)}%`;
  }
});

// ---------------- Celular (controle remoto) ----------------
async function remotePost(url) {
  const res = await fetch(url, { method: "POST" });
  return res.json();
}

async function showRemote(newPhone = false) {
  $("remote-box").classList.remove("hidden");
  const info = await fetch("/api/remote/info").then((r) => r.json());
  if (!info.lan) {
    $("remote-qr").innerHTML = "";
    $("remote-url").textContent = "";
    $("remote-text").textContent =
      "Para usar o celular, feche o Cantaê! e abra pelo atalho “Iniciar Cantae (com celular)”. O celular precisa estar no mesmo Wi-Fi.";
    $("btn-remote-switch").classList.add("hidden");
    return;
  }
  $("btn-remote-switch").classList.remove("hidden");
  if (!info.paired || newPhone || !$("remote-qr").innerHTML) {
    const p = await remotePost("/api/remote/pair");
    $("remote-qr").innerHTML = p.qrSvg;
    $("remote-url").textContent = p.url;
  }
  $("remote-text").textContent =
    "Aponte a câmera do celular para o QR code (mesmo Wi-Fi). Para passar o controle para outro celular, clique em Trocar celular: o anterior deixa de funcionar.";
}
$("btn-remote").onclick = () => showRemote().catch((e) => alert(e.message));
$("btn-remote-switch").onclick = () => showRemote(true).catch((e) => alert(e.message));
$("btn-remote-close").onclick = () => $("remote-box").classList.add("hidden");

function remoteStatus() {
  if (currentScreen === "screen-stage" && round) {
    return {
      screen: "stage",
      singer: round.singer,
      title: round.song.title,
      practice: round.practice,
      paused: round.paused,
      score: Number($("score").textContent) || 0,
    };
  }
  if (currentScreen === "screen-result") return { screen: "result", ...lastResult };
  return { screen: "library" };
}

async function runRemoteCommand(cmd) {
  if (cmd.type === "pause") return togglePause();
  if (cmd.type === "end") return round && endRound();
  if (cmd.type === "next") return currentScreen === "screen-result" && openLibrary();
  if (cmd.type === "start" && !round && cmd.singer && cmd.songId) {
    if (currentScreen !== "screen-library") await openLibrary();
    $("singer").value = cmd.singer;
    document.querySelector(`input[name="mode"][value="${cmd.practice ? "practice" : "score"}"]`).click();
    document.querySelector(`input[name="length"][value="${cmd.short ? "short" : "full"}"]`).checked = true;
    selectedSong = cmd.songId;
    renderGrid();
    updateLengthSwitch();
    await startRound(cmd.songId, cmd.singer, {
      practice: !!cmd.practice,
      short: !!cmd.short,
      guideVolume: Number($("guide").value) / 100,
    }).catch((err) => {
      round = null;
      openLibrary().catch(() => {});
      console.warn(err);
    });
  }
}

async function remoteLoop() {
  try {
    await fetch("/api/remote/status", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(remoteStatus()),
    });
    const cmds = await fetch("/api/remote/commands").then((r) => r.json());
    for (const c of cmds) runRemoteCommand(c);
  } catch {
    /* servidor fora: a faixa vermelha já avisa */
  }
}

async function startRemote() {
  try {
    const info = await fetch("/api/remote/info").then((r) => r.json());
    if (!info.lan) return;
    setInterval(remoteLoop, 1000);
    // O navegador só libera o som depois de um clique na página do computador.
    if (!navigator.userActivation?.hasBeenActive) {
      const bar = document.createElement("div");
      bar.className = "offline-bar unlock-bar";
      bar.textContent = "📱 Modo celular ligado: clique uma vez nesta tela para liberar o som.";
      document.body.prepend(bar);
      document.addEventListener("pointerdown", () => {
        bar.remove();
        engine.ctx.resume();
      }, { once: true });
    }
  } catch {
    /* sem servidor */
  }
}

// ---------------- Início ----------------
async function init() {
  cfg = await loadScoringConfig();
  engine = new AudioEngine({ frameMs: cfg.frameMs });
  if (session.voiceThreshold) engine.voiceThreshold = session.voiceThreshold;
  if (session.configured) openLibrary();
  else openSetup();
  startRemote();
}

init();
