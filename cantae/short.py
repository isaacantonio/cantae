"""Versão curta: a música começa normalmente e termina no fim de um refrão,
deixando cerca de 2 minutos de canto."""

from __future__ import annotations

from collections import Counter

from cantae.library import Line
from cantae.textmatch import normalize_words

TARGET_SINGING_S = 120  # alvo de canto da versão curta
MAX_SINGING_S = 150  # nunca passa disso
MIN_SAVING_S = 20  # se cortaria menos que isso, a música já é curta: não oferece versão curta
TAIL_S = 2.0  # depois da última linha, a música continua e vai sumindo por esse tempo


def _key(text: str) -> str:
    return " ".join(normalize_words(text))


def chorus_ends(lines: list[Line]) -> list[int]:
    """Índices das linhas que fecham cada vez que o refrão aparece.

    O refrão é o conjunto de linhas que mais se repete na letra. A linha que fecha o
    refrão é a que vem logo antes de uma linha que não é do refrão (na primeira vez em que ele aparece).
    """
    keys = [_key(l.text) for l in lines]
    counts = Counter(k for k in keys if k)
    if not counts:
        return []
    top = max(counts.values())
    if top < 2:
        return []
    # Linhas que mais se repetem, na ordem em que aparecem pela primeira vez, agrupadas em blocos
    # seguidos. Se estrofe e refrão empatam, o refrão é o bloco que aparece depois.
    first = {}
    for i, k in enumerate(keys):
        if counts.get(k) == top:
            first.setdefault(k, i)
    ordered = sorted(first.items(), key=lambda kv: kv[1])
    block = [ordered[0]]
    for k, i in ordered[1:]:
        block = block + [(k, i)] if i == block[-1][1] + 1 else [(k, i)]
    last_key = block[-1][0]  # última linha do refrão
    return [i for i, k in enumerate(keys) if k == last_key]


def short_version(lines: list[Line], end_line: int | None = None) -> dict | None:
    """Trecho da versão curta: {"endLine", "endS", "singingS", "factor"} ou None se não fizer sentido."""
    sung = [i for i, l in enumerate(lines) if l.words]
    if not sung:
        return None
    first = lines[sung[0]].start
    full_singing = lines[sung[-1]].end - first

    def singing(i: int) -> float:
        return lines[i].end - first

    if end_line is None:
        candidates = [i for i in chorus_ends(lines) if singing(i) <= MAX_SINGING_S]
        if candidates:
            end_line = min(candidates, key=lambda i: abs(singing(i) - TARGET_SINGING_S))
        else:  # sem refrão reconhecível: para no fim da última linha que cabe nos 2 minutos
            fit = [i for i in sung if singing(i) <= TARGET_SINGING_S]
            end_line = fit[-1] if fit else sung[0]
    end_line = max(0, min(end_line, len(lines) - 1))
    if full_singing - singing(end_line) < MIN_SAVING_S:
        return None

    def sung_time(ls: list[Line]) -> float:
        return sum(l.end - l.start for l in ls if l.words)

    factor = sung_time(lines[: end_line + 1]) / max(sung_time(lines), 1e-6)
    return {
        "endLine": end_line,
        "endS": round(lines[end_line].end + TAIL_S, 2),
        "singingS": round(singing(end_line), 1),
        "factor": round(factor, 4),
    }
