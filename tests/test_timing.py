from cantae.library import Line, Word
from cantae.prep.timing import tidy_lines


def line(*words):
    ws = [Word(text=t, start=a, end=b) for t, a, b in words]
    return Line(start=ws[0].start, end=ws[-1].end, text=" ".join(w.text for w in ws), words=ws)


def test_word_stranded_after_long_gap_is_pulled_back():
    out = tidy_lines([line(("jardim", 77.52, 78.38), ("sou", 78.38, 78.88), ("eu", 98.02, 98.26))])
    eu = out[0].words[-1]
    assert eu.start == 78.88
    assert abs(eu.end - 79.12) < 1e-6
    assert out[0].end == eu.end


def test_long_word_is_capped_at_pull_back():
    out = tidy_lines([line(("sou", 10.0, 10.5), ("eu", 20.0, 22.0))])
    assert out[0].words[-1].start == 10.5
    assert out[0].words[-1].end <= 10.5 + 0.8 + 1e-6


def test_zero_length_word_gets_minimum_without_overlapping_next():
    out = tidy_lines([line(("Mas", 128.0, 128.0), ("nada", 129.52, 129.88))])
    mas = out[0].words[0]
    assert abs(mas.end - 128.15) < 1e-6
    out = tidy_lines([line(("a", 5.0, 5.0), ("b", 5.05, 5.4))])
    assert out[0].words[0].end == 5.05


def test_normal_line_unchanged():
    src = [line(("Agora", 40.12, 40.5), ("você", 40.5, 40.8), ("volta", 40.8, 41.18))]
    assert tidy_lines(src)[0].model_dump() == src[0].model_dump()
