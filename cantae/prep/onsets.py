"""Ajuste fino do início das linhas pela voz isolada.

O alinhador às vezes põe a primeira palavra de uma linha alguns décimos antes ou
depois de onde a voz realmente começa. Aqui procuramos, perto do início alinhado,
o ponto em que a voz volta depois de um silêncio, por dois caminhos independentes:
energia (pega consoantes) e afinação (pega vogais). Só mexemos quando os dois
concordam, e só na primeira palavra: é ela que decide se a pessoa "entrou no tempo".
"""

from __future__ import annotations

from pathlib import Path

from cantae.library import Line, Melody

HOP_S = 0.01
KEEP_WORD_S = 0.1  # a primeira palavra continua com pelo menos isso de duração
SEARCH_S = 0.6  # procura até 0,6 s antes/depois do início alinhado
QUIET_S = 0.15  # a voz precisa vir depois de pelo menos 0,15 s de silêncio
AGREE_S = 0.12  # energia e afinação precisam concordar dentro disso
MIN_SHIFT_S = 0.1  # diferenças menores que isso ficam como estão
LEVEL_BELOW_PEAK_DB = 28  # "tem voz" = até 28 dB abaixo do volume típico da voz


def energy_mask(samples, sample_rate: int, hop_s: float = HOP_S):
    """Quadros (de hop_s) em que a voz isolada tem som."""
    import numpy as np

    hop = max(1, int(sample_rate * hop_s))
    n = len(samples) // hop
    if n == 0:
        return np.zeros(0, dtype=bool)
    frames = np.asarray(samples[: n * hop], dtype=np.float32).reshape(n, hop)
    db = 20 * np.log10(np.sqrt((frames**2).mean(axis=1)) + 1e-9)
    return db > np.percentile(db, 95) - LEVEL_BELOW_PEAK_DB


def pitch_mask(melody: Melody, hop_s: float = HOP_S):
    """Quadros em que a melodia de referência tem nota, reamostrados para hop_s."""
    import numpy as np

    hz = np.asarray(melody.hz)
    if not len(hz):
        return np.zeros(0, dtype=bool)
    n = int(len(hz) * melody.hop_s / hop_s)
    idx = np.minimum((np.arange(n) * hop_s / melody.hop_s).astype(int), len(hz) - 1)
    return hz[idx] > 0


def onset_near(mask, t: float, hop_s: float = HOP_S) -> float | None:
    """Ponto mais próximo de t em que o som começa depois de um silêncio."""
    i0, i1 = max(1, int((t - SEARCH_S) / hop_s)), min(len(mask), int((t + SEARCH_S) / hop_s) + 1)
    quiet = int(QUIET_S / hop_s)
    best = None
    for i in range(i0, i1):
        if mask[i] and not mask[max(0, i - quiet) : i].any():
            if best is None or abs(i * hop_s - t) < abs(best - t):
                best = i * hop_s
    return best


def refine_line_starts(lines: list[Line], energy, pitch, hop_s: float = HOP_S) -> tuple[list[Line], int]:
    """Corrige o início da primeira palavra de cada linha. Retorna (linhas, quantas mudaram)."""
    out: list[Line] = []
    changed = 0
    for i, ln in enumerate(lines):
        e, p = onset_near(energy, ln.start, hop_s), onset_near(pitch, ln.start, hop_s)
        if e is None or p is None or abs(e - p) > AGREE_S:
            out.append(ln)
            continue
        target = round(min(e, p), 3)  # a energia costuma pegar a consoante antes da vogal
        first = ln.words[0]
        prev_end = out[-1].end if out else 0.0
        too_small = abs(target - ln.start) < MIN_SHIFT_S
        # não invade a linha anterior nem engole a primeira palavra
        if too_small or target < prev_end or target > first.end - KEEP_WORD_S:
            out.append(ln)
            continue
        words = [first.model_copy(update={"start": target}), *ln.words[1:]]
        out.append(ln.model_copy(update={"words": words, "start": target}))
        changed += 1
    return out, changed


def refine_from_files(lines: list[Line], vocals: Path, melody: Melody) -> tuple[list[Line], int]:
    import soundfile as sf

    audio, sr = sf.read(str(vocals), dtype="float32", always_2d=True)
    return refine_line_starts(lines, energy_mask(audio.mean(axis=1), sr), pitch_mask(melody))
