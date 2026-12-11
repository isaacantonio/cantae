// Cálculos e renderização da letra sincronizada.

const LEAD_S = 0.5;
const MIN_GAP_S = 3;

/** Índice da linha a exibir no tempo t (-1 antes da primeira). */
export function lineAt(lines, t) {
  let idx = -1;
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].start - LEAD_S <= t) idx = i;
    else break;
  }
  return idx;
}

/** Progresso (0–1) de cada palavra da linha no tempo t. */
export function wordProgress(line, t) {
  return line.words.map((w) => {
    if (t <= w.start) return 0;
    if (t >= w.end) return 1;
    return (t - w.start) / (w.end - w.start);
  });
}

/** Segundos até a próxima entrada, apenas em intervalos instrumentais longos. */
export function nextEntryIn(lines, t) {
  if (lines.some((l) => t >= l.start && t <= l.end)) return null;
  const next = lines.find((l) => l.start > t);
  if (!next) return null;
  const gap = next.start - t;
  return gap > MIN_GAP_S ? gap : null;
}

function escapeHtml(s) {
  return s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
}

/** Renderizador para dois elementos: linha atual (palavra a palavra) e próxima linha. */
export class LyricsRenderer {
  constructor(currentEl, nextEl) {
    this.currentEl = currentEl;
    this.nextEl = nextEl;
    this.shown = null;
    this.spans = [];
  }

  update(lines, t) {
    const idx = lineAt(lines, t);
    if (idx !== this.shown) {
      this.shown = idx;
      const line = lines[idx];
      if (line) {
        this.currentEl.innerHTML = line.words
          .map((w) => `<span class="word">${escapeHtml(w.text)}<span class="sung">${escapeHtml(w.text)}</span></span>`)
          .join(" ");
        this.spans = [...this.currentEl.querySelectorAll(".sung")];
      } else {
        this.currentEl.innerHTML = "";
        this.spans = [];
      }
      const next = lines[idx + 1];
      this.nextEl.textContent = next ? next.text : "";
    }
    const line = lines[idx];
    if (line) wordProgress(line, t).forEach((p, i) => (this.spans[i].style.width = `${p * 100}%`));
  }
}
