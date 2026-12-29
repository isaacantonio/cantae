"""Usa os tempos de linha do site de letras para conferir o alinhamento.

O alinhador às vezes se perde (murmúrio na introdução, solo longo, trecho repetido) e joga várias
linhas para longe. O site traz, para a mesma letra, o tempo de cada linha em alguma gravação, muitas
vezes com outra introdução. Aqui escolhemos o cadastro e o deslocamento que melhor combinam com a voz
desta gravação e refazemos só as linhas que estão claramente fora do lugar.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from rapidfuzz import fuzz, process

from cantae.library import Line, Word
from cantae.prep.onsets import HOP_S, QUIET_S, STRONG_BELOW_PEAK_DB
from cantae.textmatch import normalize_words

Timed = list[tuple[float, str]]  # (segundos, linha) de um cadastro do site
Realign = Callable[[float, float, list[str]], "list[Line] | None"]  # alinha linhas dentro de um trecho

SAME_LINE = 75  # semelhança mínima (0 a 100) para ser a mesma linha
MIN_MAPPED = 0.6  # parte da letra que o cadastro precisa cobrir
MIN_LINES = 5
MAX_SHIFT_S = 90  # introdução a mais ou a menos em relação ao cadastro
STEP_S = 0.05
ONSET_S = 0.4  # distância em que o começo da voz ainda conta a favor
AGREE_S = 0.5  # alinhador e site concordam
MIN_VOICED = 0.85  # parte das linhas que precisa cair onde alguém canta
MIN_ONSET = 0.45  # quanto os inícios de linha precisam casar com inícios de voz
MIN_AGREE = 0.35  # ou, no lugar disso, parte das linhas em que o alinhador concorda
OFF_S = 2.0  # linha mais longe que isso do tempo do site está fora do lugar
LEAD_S = 0.6  # começa a procurar a linha um pouco antes do tempo esperado
MAX_WINDOW_S = 15.0
TAIL_S = 1.0  # quanto da frase anterior ainda pode estar soando depois do fim marcado
NEAR_S = 1.6  # refeita, a linha ainda precisa cair perto do tempo esperado
SQUASHED_WORD_S = 0.2  # menos que isso por palavra: linha espremida
SILENT = 0.15  # canto em menos que essa parte da linha: ninguém está cantando ali
MANY_LOST = 0.25  # com tantas linhas estranhas no fim, avisa para conferir
MANY_LOST_UNCONFIRMED = 0.15  # avisa mais cedo quando o site não confirmou os tempos
MIN_BROKEN = 0.2  # parte do trecho com cara de perdida para refazer o trecho todo
GOOD_ONSET, BETTER_ONSET = 0.6, 0.25  # ou: o site casa bem com a voz, e melhor que o alinhador
WORD_S = 0.45  # ritmo usado quando nem o trecho isolado dá para alinhar


@dataclass(frozen=True)
class Fit:
    starts: list[float | None]  # tempo esperado de cada linha, já nesta gravação
    voiced: float
    onset: float
    agree: float

    @property
    def score(self) -> float:
        return self.voiced + self.onset + 2 * self.agree

    @property
    def trusted(self) -> bool:
        return self.voiced >= MIN_VOICED and (self.onset >= MIN_ONSET or self.agree >= MIN_AGREE)


def match_lines(texts: list[str], timed: Timed) -> list[float | None]:
    """Tempo do cadastro para cada linha da letra, respeitando a ordem (None: a linha não está lá)."""
    import numpy as np

    ours, theirs = [" ".join(normalize_words(t)) for t in texts], [" ".join(normalize_words(t)) for _, t in timed]
    if not ours or not theirs:
        return [None] * len(texts)
    sim = np.asarray(process.cdist(ours, theirs, scorer=fuzz.ratio), dtype=float)
    gain = np.where(sim >= SAME_LINE, sim, -1e9)
    n, m = gain.shape
    best = np.zeros((n + 1, m + 1))
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            best[i, j] = max(best[i - 1, j], best[i, j - 1], best[i - 1, j - 1] + gain[i - 1, j - 1])
    out: list[float | None] = [None] * n
    i, j = n, m
    while i and j:
        if best[i, j] == best[i - 1, j - 1] + gain[i - 1, j - 1]:
            out[i - 1] = timed[j - 1][0]
            i, j = i - 1, j - 1
        elif best[i, j] == best[i - 1, j]:
            i -= 1
        else:
            j -= 1
    return out


class Voice:
    """Onde há canto forte e onde ele começa, em quadros de HOP_S."""

    def __init__(self, level):
        import numpy as np

        level = np.asarray(level, dtype=float)
        strong = level >= np.percentile(level, 95) - STRONG_BELOW_PEAK_DB if len(level) else np.zeros(0, dtype=bool)
        self.n = len(strong)
        ahead = np.concatenate([[0], np.cumsum(strong)])
        idx = np.arange(self.n)
        a, b = np.minimum(idx + 10, self.n), np.minimum(idx + 80, self.n)
        self._ahead = ahead
        self.sings = (ahead[b] - ahead[a]) >= 0.3 * 70  # canta em boa parte dos 0,8 s seguintes
        quiet = int(QUIET_S / HOP_S)
        before = ahead[idx] - ahead[np.maximum(idx - quiet, 0)]
        starts = np.flatnonzero(strong & (before == 0))
        self.near = np.zeros(self.n)
        reach = int(ONSET_S / HOP_S)
        for s in starts:
            lo, hi = max(0, s - reach), min(self.n, s + reach + 1)
            self.near[lo:hi] = np.maximum(self.near[lo:hi], 1 - np.abs(np.arange(lo, hi) - s) / reach)

    def _frame(self, t: float) -> int:
        return min(max(int(t / HOP_S), 0), self.n - 1)

    def sings_at(self, t: float) -> bool:
        return bool(self.sings[self._frame(t)])

    def near_at(self, t: float) -> float:
        return float(self.near[self._frame(t)])

    def sung_point(self, start: float, end: float, part: float) -> float:
        """Instante em que já passou essa parte do canto do trecho."""
        import numpy as np

        a, b = self._frame(start), self._frame(end) + 1
        sung = self._ahead[a : b + 1] - self._ahead[a]
        if not sung[-1]:
            return start + (end - start) * part
        return (a + int(np.searchsorted(sung, part * sung[-1], side="right")) - 1) * HOP_S

    def after_tail(self, start: float, end: float) -> float:
        """Pula o resto da frase anterior: se a voz para logo depois e volta antes do fim, começa na pausa."""
        a, b = self._frame(start), self._frame(end)
        quiet = int(QUIET_S / HOP_S)
        for i in range(a, min(a + int(TAIL_S / HOP_S), b - quiet)):
            if self._ahead[i + quiet] == self._ahead[i]:
                return i * HOP_S if self._ahead[b] > self._ahead[i] else start
        return start

    def share(self, start: float, end: float) -> float:
        """Parte do trecho com canto forte."""
        a, b = self._frame(start), self._frame(end) + 1
        return float(self._ahead[b] - self._ahead[a]) / (b - a)


def best_fit(lines: list[Line], candidates: list[Timed], voice: Voice) -> Fit | None:
    """O cadastro e o deslocamento que mais combinam com a voz e com o que o alinhador já acertou."""
    import numpy as np

    if not voice.n:
        return None
    texts = [l.text for l in lines]
    placed = np.array([l.start for l in lines])
    shifts = np.arange(-MAX_SHIFT_S, MAX_SHIFT_S + STEP_S, STEP_S)
    best: Fit | None = None
    for timed in candidates:
        times = match_lines(texts, timed)
        idx = [i for i, t in enumerate(times) if t is not None]
        if len(idx) < max(MIN_LINES, MIN_MAPPED * len(lines)):
            continue
        t = np.array([times[i] for i in idx])
        if t.max() - t.min() < 1:
            continue
        at = np.round((t[None, :] + shifts[:, None]) / HOP_S).astype(int)
        inside = (at >= 0) & (at < voice.n)
        at = np.clip(at, 0, voice.n - 1)
        voiced = (voice.sings[at] & inside).mean(axis=1)
        onset = (voice.near[at] * inside).mean(axis=1)
        agree = (np.abs(placed[idx][None, :] - (t[None, :] + shifts[:, None])) < AGREE_S).mean(axis=1)
        # Onde ninguém canta não pode ser: sem isso, um alinhamento ruim puxaria a escolha para ele.
        k = int(np.argmax(voiced + onset + 2 * agree - 10 * (voiced < MIN_VOICED)))
        fit = Fit(
            [None if x is None else round(float(x + shifts[k]), 3) for x in times], float(voiced[k]), float(onset[k]), float(agree[k])
        )
        if best is None or (fit.trusted, fit.score) > (best.trusted, best.score):
            best = fit
    return best


def _spread(text: str, start: float, end: float) -> Line:
    """Sem alinhamento possível: reparte as palavras no ritmo comum, sem passar da próxima linha."""
    parts = text.split()
    step = max(0.05, min(WORD_S, (end - start) / len(parts)))
    words = [Word(text=w, start=round(start + i * step, 3), end=round(start + (i + 1) * step, 3)) for i, w in enumerate(parts)]
    return Line(start=words[0].start, end=words[-1].end, text=text, words=words)


def lost_lines(lines: list[Line], fit: Fit, voice: Voice) -> list[bool]:
    """Quais linhas refazer. Discordar do site não basta, porque o tempo dele pode ser de outra gravação:
    o trecho também precisa ter cara de perdido (linhas espremidas ou sem voz), ou os inícios do site
    precisam casar com a voz bem melhor que os do alinhador."""
    n = len(lines)
    starts = known_starts(fit, voice)
    far = [e is not None and abs(l.start - e) > OFF_S for l, e in zip(lines, starts)]
    out = [False] * n
    i = 0
    while i < n:
        if not far[i]:
            i += 1
            continue
        run, j = [i], i + 1
        while j < n and (far[j] or starts[j] is None):
            if far[j]:
                run.append(j)
            j += 1
        broken = sum(_looks_lost(lines[k], voice) for k in run) / len(run)
        ours = sum(voice.near_at(lines[k].start) for k in run) / len(run)
        theirs = sum(voice.near_at(starts[k]) for k in run) / len(run)
        if broken >= MIN_BROKEN or (fit.onset >= GOOD_ONSET and theirs - ours >= BETTER_ONSET):
            for k in run:
                out[k] = True
        i = j
    # quem ficou para trás (ou à frente) de uma linha que mudou de lugar também estava perdida
    latest = 0.0
    for i in range(n):
        if far[i] and lines[i].start < latest:
            out[i] = True
        if out[i]:
            latest = max(latest, starts[i])
    earliest = float("inf")
    for i in range(n - 1, -1, -1):
        if far[i] and lines[i].start > earliest:
            out[i] = True
        if out[i]:
            earliest = min(earliest, starts[i])
    return out


def known_starts(fit: Fit, voice: Voice) -> list[float | None]:
    """Tempos do site que caem dentro da música, em ponto cantado."""
    return [e if e is not None and 0 <= e < voice.n * HOP_S and voice.sings_at(e) else None for e in fit.starts]


def lost_share(lines: list[Line], voice: Voice) -> float:
    """Parte das linhas com cara de fora do lugar (para avisar quem está preparando a música)."""
    return sum(_looks_lost(l, voice) for l in lines) / len(lines) if lines and voice.n else 0.0


def needs_check(lines: list[Line], voice: Voice, confirmed: bool) -> bool:
    return lost_share(lines, voice) >= (MANY_LOST if confirmed else MANY_LOST_UNCONFIRMED)


def _looks_lost(line: Line, voice: Voice) -> bool:
    squashed = (line.end - line.start) / len(line.words) < SQUASHED_WORD_S
    return squashed or voice.share(line.start, line.end) < SILENT


def correct(lines: list[Line], fit: Fit, voice: Voice, realign: Realign) -> tuple[list[Line], int]:
    """Refaz as linhas perdidas. Retorna (linhas, quantas foram refeitas)."""
    n = len(lines)
    lost = lost_lines(lines, fit, voice)
    if not any(lost):
        return list(lines), 0
    starts = known_starts(fit, voice)
    at = [e if bad else l.start for l, e, bad in zip(lines, starts, lost)]
    out = list(lines)
    for i in range(n):
        if not lost[i]:
            continue
        # até a próxima linha conhecida (as que o site não tem ainda não têm lugar)
        k = next((j for j in range(i + 1, n) if starts[j] is not None and at[j] > at[i]), None)
        nxt = at[k] if k is not None else at[i] + MAX_WINDOW_S
        found = realign(max(0.0, at[i] - LEAD_S), min(nxt + 0.3, at[i] + MAX_WINDOW_S), [lines[i].text])
        if not found or abs(found[0].start - at[i]) > NEAR_S:
            found = [_spread(lines[i].text, at[i], max(at[i] + 0.3, nxt - 0.05))]
        out[i] = found[0]
    done = list(lost)
    # as que o site não tem: em grupo, no espaço entre as vizinhas, se este ficou fora de ordem ou perdido
    i = 0
    while i < n:
        if starts[i] is not None:
            i += 1
            continue
        j = i
        while j < n and starts[j] is None:
            j += 1
        if (i and lost[i - 1]) or (j < n and lost[j]):
            lo = out[i - 1].end if i else max(0.0, out[j].start - MAX_WINDOW_S)
            hi = out[j].start if j < n else min(voice.n * HOP_S, lo + MAX_WINDOW_S * (j - i))
            if any(l.start < lo - 0.3 or l.end > hi + 0.3 or _looks_lost(l, voice) for l in lines[i:j]):
                texts = [l.text for l in lines[i:j]]
                lo = voice.after_tail(lo, hi)
                hi = max(hi, lo + 0.3 * (j - i))
                found = realign(lo, hi, texts)
                if not found or any(_looks_lost(l, voice) for l in found):
                    found = _share_out(texts, lo, hi, voice)
                out[i:j] = found
                done[i:j] = [True] * (j - i)
        i = j
    # nenhuma linha refeita termina depois do começo da próxima
    for i in range(n - 1):
        if (done[i] or done[i + 1]) and out[i].end > out[i + 1].start > out[i].start:
            out[i] = _squeeze(out[i], out[i + 1].start)
    return out, sum(done)


def _share_out(texts: list[str], lo: float, hi: float, voice: Voice) -> list[Line]:
    """Reparte as linhas pelo tempo cantado do trecho, na proporção das palavras."""
    counts = [len(t.split()) for t in texts]
    at = [voice.sung_point(lo, hi, sum(counts[:i]) / sum(counts)) for i in range(len(texts))] + [hi]
    return [_spread(text, at[i], max(at[i] + 0.3, at[i + 1])) for i, text in enumerate(texts)]


def _squeeze(line: Line, end: float) -> Line:
    k = (end - line.start) / max(line.end - line.start, 1e-6)
    words = [
        w.model_copy(update={"start": round(line.start + (w.start - line.start) * k, 3), "end": round(line.start + (w.end - line.start) * k, 3)})
        for w in line.words
    ]
    return line.model_copy(update={"words": words, "end": words[-1].end})
