import numpy as np

from cantae.library import Line, Melody, Word
from cantae.prep import onsets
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


# ---------- primeira palavra "espremida" (duração zero): a linha entra depois da voz ----------
LOUD, BREATH, SILENCE = -20.0, -42.0, -70.0


def level(n_s: float, *spans):
    """Volume da voz em dB: silêncio, com trechos (início, fim, dB)."""
    db = np.full(int(n_s / HOP), SILENCE)
    for a, b, v in spans:
        db[round(a / HOP) : round(b / HOP)] = v
    return db


def squashed(start=2.0):
    """'Você está saindo': as duas primeiras palavras sem duração, a terceira normal até +0,6 s."""
    return line(start, (("Você", 0.0), ("está", 0.0), ("saindo", 0.6)))


def test_squashed_first_word_goes_back_to_where_the_voice_starts():
    out, n = onsets.open_squashed_starts([squashed(2.0)], level(5, (1.7, 3.0, LOUD)))
    assert n == 1
    assert out[0].start == out[0].words[0].start == 1.7
    assert [(w.start, w.end) for w in out[0].words] == [(1.7, 2.0), (2.0, 2.3), (2.3, 2.6)]
    assert out[0].end == 2.6


def test_squashed_start_stops_at_the_breath_before_the_phrase():
    out, _ = onsets.open_squashed_starts([squashed(2.0)], level(5, (1.4, 1.8, BREATH), (1.8, 3.0, LOUD)))
    assert out[0].start == 1.8


def test_line_with_normal_first_word_is_left_alone():
    ln = line(2.0)
    out, n = onsets.open_squashed_starts([ln], level(5, (1.7, 3.0, LOUD)))
    assert n == 0 and out == [ln]


def test_squashed_start_does_not_move_when_voice_never_stops_since_previous_line():
    prev = line(1.0, (("Antes", 0.9),))  # termina em 1,9 e a voz emenda na linha seguinte
    ln = squashed(2.0)
    out, n = onsets.open_squashed_starts([prev, ln], level(5, (1.0, 3.0, LOUD)))
    assert n == 0 and out == [prev, ln]


def test_squashed_start_does_not_search_too_far_back():
    ln = squashed(4.0)
    out, n = onsets.open_squashed_starts([ln], level(6, (1.0, 5.0, LOUD)))
    assert n == 0 and out == [ln]


def test_line_with_every_word_squashed_or_past_the_audio_is_left_alone():
    empty = line(2.0, (("Oh", 0.0), ("oh", 0.0)))
    late = squashed(9.0)
    out, n = onsets.open_squashed_starts([empty, late], level(5, (1.7, 3.0, LOUD)))
    assert n == 0 and out == [empty, late]


def test_refine_from_files_fixes_squashed_start(tmp_path):
    import soundfile as sf

    sr = 16000
    t = np.arange(sr * 5) / sr
    voice = np.where((t >= 1.7) & (t < 3.0), 0.3 * np.sin(2 * np.pi * 220 * t), 0.0001)
    sf.write(tmp_path / "voz.wav", voice.astype(np.float32), sr)
    # sem melodia o ajuste antigo (energia + afinação) não age: só o novo pode corrigir
    out, n = onsets.refine_from_files([squashed(2.0)], tmp_path / "voz.wav", Melody(hop_s=0.02, hz=[]))
    assert n == 1 and abs(out[0].start - 1.7) <= 0.03


def test_refine_from_files_accepts_empty_audio(tmp_path):
    import soundfile as sf

    sf.write(tmp_path / "voz.wav", np.zeros(0, dtype=np.float32), 16000)
    ln = squashed(2.0)
    assert onsets.refine_from_files([ln], tmp_path / "voz.wav", Melody(hop_s=0.02, hz=[])) == ([ln], 0)
