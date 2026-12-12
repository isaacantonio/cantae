import numpy as np

from cantae.library import Line, Melody, Word
from cantae.prep.onsets import energy_mask, onset_near, pitch_mask, refine_line_starts

HOP = 0.01


def mask(n_s: float, *spans):
    m = np.zeros(int(n_s / HOP), dtype=bool)
    for a, b in spans:
        m[int(a / HOP) : int(b / HOP)] = True
    return m


def line(start, words=(("Foi", 0.5), ("tudo", 0.5))):
    out, t = [], start
    for text, dur in words:
        out.append(Word(text=text, start=round(t, 3), end=round(t + dur, 3)))
        t += dur
    return Line(start=out[0].start, end=out[-1].end, text=" ".join(w.text for w in out), words=out)


def test_onset_near_finds_voice_after_silence():
    m = mask(5, (1.0, 2.0), (2.5, 3.0))
    assert onset_near(m, 2.3) == 2.5
    assert onset_near(m, 1.2) == 1.0
    assert onset_near(m, 4.5) is None  # nada perto


def test_line_moves_when_energy_and_pitch_agree():
    # alinhador pôs a linha em 1,0 s, mas a voz começa em 1,35 s (consoante em 1,33)
    energy, pitch = mask(5, (1.33, 2.2)), mask(5, (1.38, 2.2))
    out, n = refine_line_starts([line(1.0)], energy, pitch)
    assert n == 1
    assert out[0].start == 1.33 and out[0].words[0].start == 1.33
    assert out[0].words[0].end == 1.5 and out[0].words[1].start == 1.5  # o resto fica


def test_line_stays_when_detectors_disagree():
    energy, pitch = mask(5, (1.0, 2.2)), mask(5, (1.4, 2.2))
    out, n = refine_line_starts([line(1.2)], energy, pitch)
    assert n == 0 and out[0].start == 1.2


def test_small_difference_is_ignored():
    energy, pitch = mask(5, (1.05, 2.2)), mask(5, (1.06, 2.2))
    out, n = refine_line_starts([line(1.0)], energy, pitch)
    assert n == 0


def test_never_overlaps_previous_line_or_swallows_first_word():
    first = line(0.2, (("Antes", 1.0),))  # termina em 1,2
    energy = pitch = mask(5, (1.1, 3.0))
    out, n = refine_line_starts([first, line(1.3)], energy, pitch)
    assert out[1].start == 1.3  # 1,1 cairia dentro da linha anterior

    energy = pitch = mask(5, (1.48, 3.0))  # voz começa quando a 1ª palavra já acabou
    out, n = refine_line_starts([line(1.0)], energy, pitch)
    assert n == 0


def test_masks_from_audio_and_melody():
    sr = 16000
    t = np.arange(sr * 2) / sr
    audio = np.where((t >= 0.5) & (t < 1.5), 0.3 * np.sin(2 * np.pi * 220 * t), 0.0005).astype(np.float32)
    e = energy_mask(audio, sr)
    assert not e[int(0.3 / HOP)] and e[int(1.0 / HOP)] and not e[int(1.8 / HOP)]
    p = pitch_mask(Melody(hop_s=0.02, hz=[0.0] * 10 + [220.0] * 10))
    assert len(p) == 40 and not p[19] and p[20]
