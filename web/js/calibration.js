// Medição de latência: encontra o início de um bipe numa gravação.

const MIN_ONSET_RMS = 0.01;

/**
 * Índice da amostra onde a energia (janelas de 5 ms) passa de `factor` × ruído de fundo.
 * @returns {number|null}
 */
export function findOnset(samples, sampleRate, startIndex = 0, factor = 8) {
  const win = Math.max(1, Math.round(sampleRate * 0.005));
  const energies = [];
  for (let i = startIndex; i + win <= samples.length; i += win) {
    let sum = 0;
    for (let j = i; j < i + win; j++) sum += samples[j] * samples[j];
    energies.push(Math.sqrt(sum / win));
  }
  if (!energies.length) return null;
  const sorted = [...energies].sort((a, b) => a - b);
  const floor = sorted[Math.floor(sorted.length * 0.2)];
  const threshold = Math.max(MIN_ONSET_RMS, floor * factor);
  const k = energies.findIndex((e) => e > threshold);
  return k < 0 ? null : startIndex + k * win;
}

export function latencyMs(playedAtSample, onsetSample, sampleRate) {
  return Math.round(((onsetSample - playedAtSample) / sampleRate) * 1000);
}
