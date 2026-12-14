// Motor de áudio: reprodução do instrumental, captura do microfone, análise por quadro,
// gravação em buffer circular e calibração.
import { detectPitch, rms } from "./pitch.js";
import { findOnset } from "./calibration.js";

const RING_SECONDS = 60;
const ANALYSIS_DELAY_S = 0.023; // metade da janela de análise (2048 amostras)

export async function listInputs() {
  // Pede permissão uma vez para que os rótulos dos dispositivos apareçam.
  try {
    const s = await navigator.mediaDevices.getUserMedia({ audio: true });
    s.getTracks().forEach((t) => t.stop());
  } catch {
    /* sem permissão: lista sem rótulos */
  }
  const devices = await navigator.mediaDevices.enumerateDevices();
  return devices.filter((d) => d.kind === "audioinput");
}

function micConstraints(deviceId, scenario) {
  const clean = scenario === "B";
  return {
    audio: {
      deviceId: deviceId ? { exact: deviceId } : undefined,
      echoCancellation: !clean,
      noiseSuppression: false,
      autoGainControl: false,
      channelCount: 1,
    },
  };
}

class Ring {
  constructor(size) {
    this.data = new Float32Array(size);
    this.size = size;
    this.end = 0; // quadro (do AudioContext) logo após a última amostra escrita
  }
  write(frame, chunk) {
    for (let i = 0; i < chunk.length; i++) this.data[(frame + i) % this.size] = chunk[i];
    this.end = Math.max(this.end, frame + chunk.length);
  }
  read(a, b) {
    a = Math.max(a, this.end - this.size, 0);
    b = Math.min(b, this.end);
    const out = new Float32Array(Math.max(0, b - a));
    for (let i = 0; i < out.length; i++) out[i] = this.data[(a + i) % this.size];
    return out;
  }
}

export class AudioEngine {
  constructor({ frameMs = 20 } = {}) {
    this.ctx = new AudioContext({ latencyHint: "interactive" });
    this.frameMs = frameMs;
    this.voiceThreshold = 0.02;
    this.songStart = null; // tempo do AudioContext em que a música começou
    this.player = null;
    this.ring = new Ring(Math.round(this.ctx.sampleRate * RING_SECONDS));
    this._frameCbs = [];
    this._timer = null;
    this._workletReady = null;
  }

  get sampleRate() {
    return this.ctx.sampleRate;
  }

  _loadWorklet() {
    if (!this._workletReady) {
      this._workletReady = this.ctx.audioWorklet.addModule(new URL("./recorder-worklet.js", import.meta.url));
    }
    return this._workletReady;
  }

  async _recorderFor(source, onChunk) {
    await this._loadWorklet();
    const node = new AudioWorkletNode(this.ctx, "cantae-recorder");
    const sink = this.ctx.createGain();
    sink.gain.value = 0;
    node.port.onmessage = (e) => onChunk(e.data.frame, e.data.data);
    source.connect(node);
    node.connect(sink).connect(this.ctx.destination);
    return node;
  }

  async openMic({ deviceId, scenario }) {
    await this.ctx.resume();
    this.closeMic();
    this.deviceId = deviceId;
    this.scenario = scenario;
    this.stream = await navigator.mediaDevices.getUserMedia(micConstraints(deviceId, scenario));
    this.micSource = this.ctx.createMediaStreamSource(this.stream);
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 2048;
    this.micSource.connect(this.analyser);
    this.recorder = await this._recorderFor(this.micSource, (f, d) => this.ring.write(f, d));
    this.monitorGain = this.ctx.createGain();
    this.monitorGain.gain.value = 0;
    this.micSource.connect(this.monitorGain).connect(this.ctx.destination);
    this._startAnalysis();
  }

  closeMic() {
    if (this._timer) clearInterval(this._timer);
    this._timer = null;
    if (this.stream) this.stream.getTracks().forEach((t) => t.stop());
    this.stream = null;
    // Desliga os nós do microfone anterior: sem isso, cada troca de microfone deixa
    // um gravador antigo processando áudio (memória e processador) até fechar a página.
    for (const node of [this.micSource, this.analyser, this.recorder, this.monitorGain]) {
      try {
        node?.disconnect();
      } catch {
        /* já desligado */
      }
    }
    if (this.recorder) this.recorder.port.onmessage = null;
    this.micSource = this.analyser = this.recorder = this.monitorGain = null;
  }

  /** Cenário B: devolve a voz do microfone para a saída (caixa de som). */
  enableMonitor(on) {
    if (this.monitorGain) this.monitorGain.gain.value = on ? 1 : 0;
  }

  onFrame(cb) {
    this._frameCbs.push(cb);
    return () => (this._frameCbs = this._frameCbs.filter((f) => f !== cb));
  }

  _startAnalysis() {
    const buf = new Float32Array(this.analyser.fftSize);
    this._timer = setInterval(() => {
      if (this.ctx.state !== "running") return;
      this.analyser.getFloatTimeDomainData(buf);
      const level = rms(buf);
      const voiced = level >= this.voiceThreshold;
      const hz = voiced ? detectPitch(buf, this.ctx.sampleRate) : null;
      const t = this.currentTime() - ANALYSIS_DELAY_S;
      for (const cb of this._frameCbs) cb(t, { rms: level, hz, voiced });
    }, this.frameMs);
  }

  async loadBuffer(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`Falha ao carregar áudio: ${res.status}`);
    return this.ctx.decodeAudioData(await res.arrayBuffer());
  }

  /** Toca o buffer a partir de agora (+ pequena folga). Retorna o tempo de início no AudioContext. */
  async play(buffer, { offset = 0, guide = null, guideVolume = 0, endAt = null, fadeS = 2 } = {}) {
    this.stop();
    this.songStart = null;
    await this.ctx.resume();
    const startAt = this.ctx.currentTime + 0.1;
    // Tudo passa por um volume geral, para a versão curta terminar sumindo aos poucos.
    this.master = this.ctx.createGain();
    this.master.connect(this.ctx.destination);
    const duration = endAt ? Math.max(0.1, Math.min(endAt, buffer.duration) - offset) : undefined;
    if (duration !== undefined) {
      const end = startAt + duration;
      this.master.gain.setValueAtTime(1, Math.max(startAt, end - fadeS));
      this.master.gain.linearRampToValueAtTime(0, end);
    }
    this.player = this.ctx.createBufferSource();
    this.player.buffer = buffer;
    this.player.connect(this.master);
    if (guide) {
      // Voz original (modo treino): mesmo arquivo de origem, começa no mesmo instante.
      this.guidePlayer = this.ctx.createBufferSource();
      this.guidePlayer.buffer = guide;
      this.guideGain = this.ctx.createGain();
      this.guideGain.gain.value = guideVolume;
      this.guidePlayer.connect(this.guideGain).connect(this.master);
      this.guidePlayer.start(startAt, offset, duration);
    }
    this.player.start(startAt, offset, duration);
    this.songStart = startAt - offset;
    return new Promise((resolve) => {
      this.player.onended = () => resolve();
    });
  }

  stop() {
    if (this.player) {
      this.player.onended = null;
      try {
        this.player.stop();
      } catch {
        /* já parado */
      }
    }
    if (this.guidePlayer) {
      try {
        this.guidePlayer.stop();
      } catch {
        /* já parado */
      }
    }
    this.master?.disconnect();
    this.player = null;
    this.guidePlayer = null;
    this.guideGain = null;
    this.master = null;
  }

  /** Volume da voz guia (0 a 1) durante a música. */
  setGuideVolume(v) {
    if (this.guideGain) this.guideGain.gain.value = v;
  }

  pause() {
    return this.ctx.suspend();
  }

  resume() {
    return this.ctx.resume();
  }

  /** Tempo atual da música em segundos (negativo antes de começar). */
  currentTime() {
    return this.songStart === null ? 0 : this.ctx.currentTime - this.songStart;
  }

  /** Trecho gravado do microfone entre dois tempos da música. */
  takeSegment(t0, t1) {
    const sr = this.ctx.sampleRate;
    const a = Math.round((this.songStart + t0) * sr);
    const b = Math.round((this.songStart + t1) * sr);
    return this.ring.read(a, b);
  }

  /**
   * Mede o atraso de ida e volta (saída → caixa → microfone), em ms.
   * Usa captura sem cancelamento de eco, para que o bipe não seja removido.
   */
  async measureLatency() {
    await this.ctx.resume();
    const sr = this.ctx.sampleRate;
    const raw = await navigator.mediaDevices.getUserMedia(micConstraints(this.deviceId, "B"));
    const src = this.ctx.createMediaStreamSource(raw);
    const ring = new Ring(Math.round(sr * 4));
    const node = await this._recorderFor(src, (f, d) => ring.write(f, d));
    try {
      await new Promise((r) => setTimeout(r, 300));
      const beepAt = this.ctx.currentTime + 0.2;
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.frequency.value = 1000;
      g.gain.value = 0.8;
      osc.connect(g).connect(this.ctx.destination);
      osc.start(beepAt);
      osc.stop(beepAt + 0.05);
      await new Promise((r) => setTimeout(r, 1700));
      const beepFrame = Math.round(beepAt * sr);
      const samples = ring.read(beepFrame - Math.round(sr * 0.1), beepFrame + Math.round(sr * 1.2));
      const onset = findOnset(samples, sr);
      if (onset === null) throw new Error("Bipe não detectado. Aumente o volume ou aproxime o microfone da caixa.");
      return Math.round(((onset - Math.round(sr * 0.1)) / sr) * 1000);
    } finally {
      node.disconnect();
      src.disconnect();
      raw.getTracks().forEach((t) => t.stop());
    }
  }

  /** Mede o nível médio do microfone por alguns segundos e ajusta o limiar de voz. */
  async measureNoise(seconds = 4) {
    const levels = [];
    const off = this.onFrame((_t, f) => levels.push(f.rms));
    await new Promise((r) => setTimeout(r, seconds * 1000));
    off();
    const avg = levels.length ? levels.reduce((a, b) => a + b, 0) / levels.length : 0;
    this.voiceThreshold = Math.max(0.01, avg * 2);
    return avg;
  }
}
