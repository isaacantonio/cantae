// Detecção de nota (algoritmo YIN) e utilitários de afinação.

const MIN_HZ = 70;
const MAX_HZ = 1000;
const MIN_RMS = 0.005;

export function rms(buf) {
  let sum = 0;
  for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
  return Math.sqrt(sum / buf.length);
}

/**
 * Retorna a frequência fundamental em Hz, ou null se não houver nota clara.
 * @param {Float32Array} buf
 * @param {number} sampleRate
 * @param {number} threshold limiar do YIN (menor = mais exigente)
 */
export function detectPitch(buf, sampleRate, threshold = 0.15) {
  if (rms(buf) < MIN_RMS) return null;
  const maxTau = Math.min(Math.floor(sampleRate / MIN_HZ), Math.floor(buf.length / 2));
  const minTau = Math.max(2, Math.floor(sampleRate / MAX_HZ));
  const n = buf.length - maxTau;

  // Função diferença
  const d = new Float32Array(maxTau + 1);
  for (let tau = 1; tau <= maxTau; tau++) {
    let sum = 0;
    for (let i = 0; i < n; i++) {
      const delta = buf[i] - buf[i + tau];
      sum += delta * delta;
    }
    d[tau] = sum;
  }

  // Diferença média normalizada cumulativa
  const cmnd = new Float32Array(maxTau + 1);
  cmnd[0] = 1;
  let running = 0;
  for (let tau = 1; tau <= maxTau; tau++) {
    running += d[tau];
    cmnd[tau] = running === 0 ? 1 : (d[tau] * tau) / running;
  }

  let tau = -1;
  for (let t = minTau; t <= maxTau; t++) {
    if (cmnd[t] < threshold) {
      while (t + 1 <= maxTau && cmnd[t + 1] < cmnd[t]) t++;
      tau = t;
      break;
    }
  }
  if (tau < 0) return null;

  // Interpolação parabólica
  let better = tau;
  if (tau > 1 && tau < maxTau) {
    const a = cmnd[tau - 1];
    const b = cmnd[tau];
    const c = cmnd[tau + 1];
    const denom = a + c - 2 * b;
    if (denom !== 0) better = tau + (a - c) / (2 * denom);
  }
  return sampleRate / better;
}

const NOTE_NAMES = ["Dó", "Dó#", "Ré", "Ré#", "Mi", "Fá", "Fá#", "Sol", "Sol#", "Lá", "Lá#", "Si"];

/** Nome da nota mais próxima (ex.: "Lá4"). */
export function noteName(hz) {
  const midi = Math.round(69 + 12 * Math.log2(hz / 440));
  return `${NOTE_NAMES[((midi % 12) + 12) % 12]}${Math.floor(midi / 12) - 1}`;
}

/** Diferença com sinal em semitons de `hz` para `ref`, ignorando a oitava (-6 a +6). */
export function signedSemitones(hz, ref) {
  const d = 12 * Math.log2(hz / ref);
  return d - 12 * Math.round(d / 12);
}

/** Distância em semitons entre duas frequências, ignorando a oitava (0 a 6). */
export function semitoneDistance(fA, fB) {
  const d = 12 * Math.log2(fB / fA);
  const m = ((d % 12) + 12) % 12;
  return Math.min(m, 12 - m);
}
