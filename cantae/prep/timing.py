"""Correções nos tempos vindos do alinhamento automático."""

from cantae.library import Line, Word

MAX_GAP_S = 2.5  # pausa maior que isso dentro de uma linha é erro do alinhador
PULLED_MAX_S = 0.8  # duração máxima de uma palavra trazida de volta
MIN_WORD_S = 0.15  # duração mínima de uma palavra


def tidy_lines(lines: list[Line]) -> list[Line]:
    """Traz de volta palavras que o alinhador jogou para longe (ex.: depois de um solo)
    e dá duração mínima a palavras de duração zero."""
    out = []
    for ln in lines:
        words = [w.model_copy() for w in ln.words]
        for i in range(1, len(words)):
            prev, w = words[i - 1], words[i]
            if w.start - prev.end > MAX_GAP_S:
                dur = min(w.end - w.start, PULLED_MAX_S)
                w.start = prev.end
                w.end = round(prev.end + dur, 3)
        for i, w in enumerate(words):
            if w.end - w.start < MIN_WORD_S:
                end = w.start + MIN_WORD_S
                if i + 1 < len(words):
                    end = min(end, words[i + 1].start)
                w.end = round(max(end, w.end), 3)
        out.append(ln.model_copy(update={"words": words, "start": words[0].start, "end": words[-1].end}))
    return out
