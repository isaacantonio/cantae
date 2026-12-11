import { AudioEngine, listInputs } from "./audio-engine.js";
import { noteName } from "./pitch.js";
import { loadSession, saveSession } from "./config.js";

const $ = (id) => document.getElementById(id);
const engine = new AudioEngine();
const session = loadSession();

const HELP = {
  A: "A voz vai do microfone direto para a caixa; o computador ouve o ambiente com cancelamento de eco.",
  B: "O microfone está ligado no computador; a captura é limpa e a voz pode ser devolvida para a caixa.",
};

function scenario() {
  return document.querySelector('input[name="scenario"]:checked').value;
}

async function fillDevices() {
  const inputs = await listInputs();
  $("device").innerHTML = inputs
    .map((d, i) => `<option value="${d.deviceId}">${d.label || `Microfone ${i + 1}`}</option>`)
    .join("");
  if (session.deviceId) $("device").value = session.deviceId;
}

function showThreshold() {
  $("threshold").textContent = engine.voiceThreshold.toFixed(3);
  $("threshold-mark").style.left = `${Math.min(100, engine.voiceThreshold * 400)}%`;
}

document.querySelectorAll('input[name="scenario"]').forEach((r) => {
  if (session.scenario && r.value === session.scenario) r.checked = true;
  r.addEventListener("change", () => ($("scenario-help").textContent = HELP[scenario()]));
});
$("scenario-help").textContent = HELP[scenario()];

$("open").onclick = async () => {
  await engine.openMic({ deviceId: $("device").value, scenario: scenario() });
  saveSession({ deviceId: $("device").value, scenario: scenario() });
  if (session.voiceThreshold) engine.voiceThreshold = session.voiceThreshold;
  showThreshold();
  $("open").textContent = "Reabrir microfone";
};

engine.onFrame((_t, f) => {
  $("level").style.width = `${Math.min(100, f.rms * 400)}%`;
  $("level-num").textContent = f.rms.toFixed(3);
  $("voiced").textContent = f.voiced ? "sim" : "não";
  $("voiced").className = `pill ${f.voiced ? "ok" : ""}`;
  $("note").textContent = f.hz ? noteName(f.hz) : "—";
});

$("monitor").onchange = (e) => engine.enableMonitor(e.target.checked);

$("latency").onclick = async () => {
  $("latency-out").textContent = "medindo…";
  try {
    const ms = await engine.measureLatency();
    saveSession({ latencyMs: ms });
    $("latency-out").textContent = `${ms} ms`;
  } catch (err) {
    $("latency-out").textContent = err.message;
  }
};

let testBuffer = null;
$("testfile").onchange = async (e) => {
  const file = e.target.files[0];
  if (file) testBuffer = await engine.ctx.decodeAudioData(await file.arrayBuffer());
};
$("play").onclick = () => testBuffer && engine.play(testBuffer);
$("stop").onclick = () => engine.stop();

$("noise").onclick = async () => {
  $("noise-out").textContent = "medindo…";
  const avg = await engine.measureNoise(4);
  saveSession({ voiceThreshold: engine.voiceThreshold });
  $("noise-out").textContent = avg.toFixed(3);
  showThreshold();
};

fillDevices();
