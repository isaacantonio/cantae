import numpy as np
import pytest

from cantae.library import Line, Word
from cantae.prep import guide
from cantae.prep.guide import Voice, best_fit, correct, lost_lines, lost_share, match_lines, needs_check

TEXTS = ["sol nasce agora", "chuva cai forte", "vento leva embora", "noite chega calma", "estrela brilha longe", "mar canta sempre"]
SUNG = [20.0, 26.0, 33.0, 41.0, 46.0, 54.0]  # onde cada linha é cantada (2 s cada)


def line(text, start, length=2.0):
    parts = text.split()
    step = length / len(parts)
    words = [Word(text=w, start=start + i * step, end=start + (i + 1) * step) for i, w in enumerate(parts)]
    return Line(start=start, end=start + length, text=text, words=words)


def voice(seconds=70, murmur=()):
    db = np.full(seconds * 100, -80.0)
    for t in SUNG:
        db[int(t * 100) : int(t * 100) + 200] = -10.0
    for a, b in murmur:
        db[int(a * 100) : int(b * 100)] = -20.0
    return Voice(db)


def aligned(starts, lengths=None):
    return [line(t, s, (lengths or [2.0] * 6)[i]) for i, (t, s) in enumerate(zip(TEXTS, starts))]


def site(shift=0.0, starts=SUNG, texts=TEXTS):
    return [(s + shift, t) for s, t in zip(starts, texts)]


def no_realign(lo, hi, texts):
    return None


def test_match_lines_keeps_order_and_leaves_out_what_the_site_does_not_have():
    timed = [(1.0, "Sol nasce agora!"), (5.0, "outra coisa qualquer"), (9.0, "vento leva embora")]
    assert match_lines(TEXTS[:3], timed) == [1.0, None, 9.0]


def test_best_fit_finds_the_shift_of_another_recording():
    fit = best_fit(aligned(SUNG), [site(shift=-12.0)], voice())
    assert fit.trusted
    assert fit.starts == pytest.approx(SUNG, abs=0.1)


def test_best_fit_ignores_entries_that_cover_too_little():
    assert best_fit(aligned(SUNG), [site()[:2]], voice()) is None
    assert best_fit(aligned(SUNG), [], voice()) is None


def test_lines_stuck_in_the_intro_go_to_where_the_voice_is():
    v = voice(murmur=[(5, 9)])
    lines = aligned([5.0, 5.2, 5.4, 41.0, 46.0, 54.0], [0.2, 0.2, 0.2, 2.0, 2.0, 2.0])
    out, n = correct(lines, best_fit(lines, [site(shift=-12.0)], v), v, no_realign)
    assert n == 3
    assert [l.start for l in out] == pytest.approx(SUNG, abs=0.1)
    assert out[3:] == lines[3:]
    assert [w.text for w in out[0].words] == TEXTS[0].split()


def test_good_lines_stay_when_only_the_site_disagrees():
    starts = [*SUNG[:4], 49.0, 57.0]  # outra gravação: o fim entra 3 s depois
    lines = aligned(SUNG)
    v = voice()
    assert correct(lines, best_fit(lines, [site(starts=starts)], v), v, no_realign) == (lines, 0)


def test_line_is_never_sent_to_where_nobody_sings():
    lines = aligned(SUNG, [2.0, 2.0, 0.2, 2.0, 2.0, 2.0])
    fit = guide.Fit([20.0, 26.0, 37.5, 41.0, 46.0, 54.0], 1.0, 1.0, 1.0)
    assert not any(lost_lines(lines, fit, voice()))


def test_line_missing_from_the_site_is_placed_between_its_neighbours():
    lines = aligned([5.0, 5.2, 5.4, 41.0, 46.0, 54.0], [0.2, 0.2, 0.2, 2.0, 2.0, 2.0])
    fit = guide.Fit([20.0, None, 33.0, 41.0, 46.0, 54.0], 1.0, 1.0, 1.0)
    out, _ = correct(lines, fit, voice(), no_realign)
    assert out[0].end <= out[1].start < out[2].start
    assert abs(out[1].start - 26.0) < 0.6


def test_realigned_line_is_used_only_when_it_lands_near_the_expected_time():
    lines = aligned([5.0, *SUNG[1:]], [0.2, 2.0, 2.0, 2.0, 2.0, 2.0])
    fit = guide.Fit(list(SUNG), 1.0, 1.0, 1.0)
    near, _ = correct(lines, fit, voice(), lambda lo, hi, texts: [line(texts[0], 20.3)])
    far, _ = correct(lines, fit, voice(), lambda lo, hi, texts: [line(texts[0], 24.0, 1.0)])
    assert near[0].start == 20.3
    assert far[0].start == 20.0


def test_lost_share_counts_squashed_and_silent_lines():
    good = aligned(SUNG)
    assert lost_share(good, voice()) == 0
    bad = [line(TEXTS[0], 10.0), line(TEXTS[1], 26.0, 0.1), *good[2:]]  # uma no silêncio, uma espremida
    assert lost_share(bad, voice()) == pytest.approx(2 / 6)
    assert lost_share([], voice()) == 0


def test_warns_earlier_when_the_site_did_not_confirm_the_times():
    lines = [line(TEXTS[0], 10.0), *aligned(SUNG)[1:]]  # uma de seis no silêncio
    assert needs_check(lines, voice(), confirmed=False)
    assert not needs_check(lines, voice(), confirmed=True)


def test_silent_recording_does_not_break():
    v = Voice([])
    assert best_fit(aligned(SUNG), [site()], v) is None
    assert lost_share(aligned(SUNG), v) == 0
