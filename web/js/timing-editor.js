// Lógica pura do editor de tempos (testável sem navegador).

/** Inícios das linhas, arredondados a 0,01 s. */
export const startsOf = (lines) => lines.map((l) => Math.round(l.start * 100) / 100);

/** Move uma linha `delta` segundos, sem passar da anterior nem da seguinte. */
export function nudge(starts, i, delta) {
  const out = starts.slice();
  const min = i > 0 ? out[i - 1] + 0.05 : 0;
  const max = i < out.length - 1 ? out[i + 1] - 0.05 : Infinity;
  out[i] = Math.round(Math.min(max, Math.max(min, out[i] + delta)) * 100) / 100;
  return out;
}

/**
 * Marca no ritmo: define o início da linha i. As linhas seguintes que ficariam
 * antes dela são empurradas junto, mantendo a distância original entre elas.
 */
export function mark(starts, i, t) {
  const out = starts.slice();
  const delta = Math.max(0, t) - out[i];
  out[i] = Math.round(Math.max(0, t) * 100) / 100;
  for (let j = i + 1; j < out.length && out[j] <= out[j - 1]; j++) {
    out[j] = Math.round((out[j] + delta) * 100) / 100;
  }
  return out;
}

export const changed = (a, b) => a.some((v, i) => Math.abs(v - b[i]) > 0.001);

export const fmt = (s) => `${Math.floor(s / 60)}:${(s % 60).toFixed(1).padStart(4, "0")}`;
