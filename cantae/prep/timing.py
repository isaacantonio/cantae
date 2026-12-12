"""Correções nos tempos vindos do alinhamento automático."""

from cantae.library import Line, Word

MAX_GAP_S = 2.5  # pausa maior que isso dentro de uma linha é erro do alinhador
PULLED_MAX_S = 0.8  # duração máxima de uma palavra trazida de volta
MIN_WORD_S = 0.15  # duração mínima de uma palavra


def shift_lines(lines: list[Line], starts: list[float]) -> list[Line]:
    """Move cada linha para o novo início (palavras vão junto) sem invadir a linha seguinte."""
    if len(starts) != len(lines):
        raise ValueError("Uma posição por linha.")
    moved = []
    for ln, start in zip(lines, starts):
        delta = max(0.0, float(start)) - ln.start
        words = [w.model_copy(update={"start": round(w.start + delta, 3), "end": round(w.end + delta, 3)}) for w in ln.words]
        moved.append(ln.model_copy(update={"words": words, "start": words[0].start, "end": words[-1].end}))
    for i in range(len(moved) - 1):
        limit = moved[i + 1].start
        words = moved[i].words
        if words[-1].end <= limit:
            continue
        # comprime a linha para caber antes da próxima, mantendo a proporção
        span = max(limit - words[0].start, MIN_WORD_S * len(words))
        old = max(words[-1].end - words[0].start, 1e-6)
        k, t0 = span / old, words[0].start
        words = [w.model_copy(update={"start": round(t0 + (w.start - t0) * k, 3), "end": round(t0 + (w.end - t0) * k, 3)}) for w in words]
        moved[i] = moved[i].model_copy(update={"words": words, "start": words[0].start, "end": words[-1].end})
    return moved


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
