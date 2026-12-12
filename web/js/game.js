import { api, coverUrl, instrumentalUrl, saveResultSafe } from "./api.js";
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

function show(screen) {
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
async function openLibrary() {
  show("screen-library");
  const songs = await api.songs();
  $("empty-library").style.display = songs.length ? "none" : "block";
  $("song-grid").innerHTML = songs
    .map(
      (s) => `<div class="song-card" data-id="${s.id}">
        ${s.hasCover ? `<img src="${coverUrl(s.id)}" alt="">` : `<div class="cover">♫</div>`}
        <div class="meta"><div class="title">${esc(s.title)}</div><div class="muted">${esc(s.artist || "")}</div></div>
      </div>`,
    )
    .join("");
  selectedSong = null;
  updateStartButton();
  $("singer").focus();
}

$("song-grid").addEventListener("click", (e) => {
  const card = e.target.closest(".song-card");
  if (!card) return;
  document.querySelectorAll(".song-card").forEach((c) => c.classList.toggle("selected", c === card));
  selectedSong = card.dataset.id;
  updateStartButton();
});

function updateStartButton() {
  $("btn-start").disabled = !(selectedSong && $("singer").value.trim());
}
$("singer").addEventListener("input", updateStartButton);
$("btn-start").onclick = () =>
  startRound(selectedSong, $("singer").value.trim()).catch((err) => {
    round = null;
    alert(err.message);
    openLibrary().catch(() => {});
  });

// ---------------- Rodada ----------------
async function startRound(songId, singer) {
  if (!engine.stream) await applyMic();
  const song = await api.song(songId);
  const buffer = await engine.loadBuffer(instrumentalUrl(songId));
  const latencyS = (session.latencyMs || 0) / 1000;
  round = {
    song,
    singer,
    buffer,
    scorer: new LiveScorer(song, cfg),
    renderer: new LyricsRenderer($("line-current"), $("line-next")),
    latencyS,
    displayDelayS: latencyS / 2 + (song.syncOffsetMs || 0) / 1000,
    sent: new Set(),
    sessionId: (await api.verifyStart(songId, session.scenario || "A")).sessionId,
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

  for (const n of ["3", "2", "1"]) {
    $("countdown").textContent = n;
    $("countdown").classList.remove("hidden");
    await new Promise((r) => setTimeout(r, 800));
  }
  $("countdown").classList.add("hidden");

  engine.enableMonitor((session.scenario || "A") === "B");
  engine.play(buffer).then(() => endRound());
  round.offFrame = engine.onFrame(onFrame);
  tick();
}

function onFrame(t, f) {
  if (!round || round.ended) return;
  const scoreT = t - round.latencyS;
  round.scorer.addFrame(scoreT, { voiced: f.voiced, hz: f.hz });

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

  const snap = round.scorer.snapshot();
  $("score").textContent = Math.round(snap.total);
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

  $("progress").style.width = `${Math.min(100, (t / round.buffer.duration) * 100)}%`;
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
  try {
    words = await api.verifyFinish(round.sessionId);
  } catch {
    /* verificação indisponível: segue sem bônus */
  }
  const total = Math.round(live.total) + words.bonus;
  $("result-singer").textContent = `${round.singer} · ${round.song.title}`;
  $("result-total").textContent = total;
  $("result-live").textContent = Math.round(live.total);
  $("result-timing").textContent = Math.round(live.timing);
  $("result-pitch").textContent = Math.round(live.pitch);
  $("result-bonus").textContent = `+${words.bonus}`;
  $("result-ratio").textContent = `${Math.round(words.ratio * 100)}%`;
  $("verifying").classList.add("hidden");
  $("result").classList.remove("hidden");

  saveResultSafe({
      name: round.singer,
      songId: round.song.id,
      title: round.song.title,
      artist: round.song.artist,
      scenario: session.scenario,
      timing: Math.round(live.timing),
      pitch: Math.round(live.pitch),
      liveScore: Math.round(live.total),
      wordsRatio: words.ratio,
      wordsBonus: words.bonus,
    total,
  });
  round = null;
}

$("btn-next").onclick = () => openLibrary();

document.addEventListener("keydown", async (e) => {
  if (!round || round.ended) return;
  if (e.code === "Space") {
    e.preventDefault();
    round.paused = !round.paused;
    if (round.paused) await engine.pause();
    else await engine.resume();
    $("feedback").textContent = round.paused ? "Pausado" : "";
  } else if (e.key === "n" || e.key === "N") {
    endRound();
  } else if (e.key === "Escape") {
    endRound({ abort: true });
  }
});

// ---------------- Início ----------------
async function init() {
  cfg = await loadScoringConfig();
  engine = new AudioEngine({ frameMs: cfg.frameMs });
  if (session.voiceThreshold) engine.voiceThreshold = session.voiceThreshold;
  if (session.configured) openLibrary();
  else openSetup();
}

init();
