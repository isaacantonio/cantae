from cantae.library import Line, Word
from cantae.short import chorus_ends, short_version


def L(start, end, text):
    return Line(start=start, end=end, text=text, words=[Word(text=w, start=start, end=end) for w in text.split()])


VERSO = ["percebo o tempo", "voce diz que nao", "foi tudo bonito"]
REFRAO = ["nao sei dizer", "mas nada esta igual", "borboletas sempre voltam"]


def song(blocks, gap=2.0, line_s=9.0, start=25.0):
    """Monta uma letra com blocos de linhas, uma linha a cada line_s segundos."""
    out, t = [], start
    for block in blocks:
        for text in block:
            out.append(L(t, t + line_s - 1, text))
            t += line_s
        t += gap
    return out


def test_chorus_is_the_most_repeated_block():
    lines = song([VERSO, REFRAO, VERSO, REFRAO, REFRAO])
    # fecha o refrão: "borboletas sempre voltam", nas três vezes
    assert chorus_ends(lines) == [5, 11, 14]


def test_short_version_ends_at_chorus_closest_to_two_minutes():
    lines = song([VERSO, REFRAO, VERSO, REFRAO, REFRAO, VERSO])
    s = short_version(lines)
    # canto até o fim de cada refrão: ~53 s, ~109 s, ~136 s; o mais perto de 120 s é o 2º
    assert s["endLine"] == 11
    assert s["endS"] == lines[11].end + 2.0
    assert abs(s["factor"] - 12 / 18) < 0.01  # todas as linhas têm a mesma duração


def test_chorus_a_bit_after_two_minutes_is_accepted():
    longo = [f"estrofe longa {i}" for i in range(12)]
    lines = song([longo, REFRAO, [f"outra {i}" for i in range(6)], REFRAO])  # 1º refrão fecha com ~2:16
    s = short_version(lines)
    assert lines[s["endLine"]].text == "borboletas sempre voltam" and s["singingS"] <= 150


def test_never_passes_the_limit():
    longo = [f"estrofe longa {i}" for i in range(18)]
    lines = song([longo, REFRAO, [f"outra {i}" for i in range(6)], REFRAO])  # 1º refrão só depois de 2:40
    s = short_version(lines)
    assert s["singingS"] <= 120  # sem refrão que caiba: para na última linha que cabe nos 2 min


def test_without_chorus_stops_at_two_minutes_of_singing():
    lines = [L(10 + i * 6, 15 + i * 6, f"linha unica {i}") for i in range(40)]
    s = short_version(lines)
    assert s["singingS"] <= 120 and s["singingS"] > 110


def test_short_songs_have_no_short_version():
    lines = song([VERSO, REFRAO, REFRAO])
    assert short_version(lines) is None


def test_manual_end_line():
    lines = song([VERSO, REFRAO, VERSO, REFRAO, REFRAO, VERSO])
    assert short_version(lines, end_line=5)["endLine"] == 5
