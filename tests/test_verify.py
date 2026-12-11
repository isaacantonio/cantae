from cantae.library import Line, Melody, Song, Word
from cantae.verify import VerifySessions


def song():
    def line(i, text):
        words = text.split()
        return Line(start=i, end=i + 1, text=text, words=[Word(text=w, start=i, end=i + 1) for w in words])

    return Song(
        id="s", title="t", language="pt", duration_s=10, source="x",
        lines=[line(0, "noite feliz"), line(2, "todo mundo canta"), Line(start=4, end=5, text="", words=[])],
        melody=Melody(hop_s=0.01, hz=[]),
    )


def fake_transcriber(answers):
    def transcribe(path, language):
        assert language == "pt"
        return answers[path.read_bytes().decode()]

    return transcribe


def make(settings, answers, isolate=None):
    return VerifySessions(settings.temp_dir, fake_transcriber(answers), isolate=isolate, bonus_points=300)


def test_ratio_is_weighted_by_words(settings):
    v = make(settings, {"l0": "Noite feliz!", "l1": "batata frita"})
    sid = v.start(song(), "B")
    v.add_line(sid, 0, b"l0")
    v.add_line(sid, 1, b"l1")
    r = v.finish(sid)
    assert r == {"ratio": 0.4, "bonus": 120, "heard": 2, "expected": 5}


def test_duplicate_and_late_lines_are_ignored(settings):
    v = make(settings, {"l0": "noite feliz", "zz": "todo mundo canta"})
    sid = v.start(song(), "B")
    assert v.add_line(sid, 0, b"l0") is True
    assert v.add_line(sid, 0, b"zz") is False
    assert v.add_line(sid, 9, b"zz") is False
    r = v.finish(sid)
    assert r["heard"] == 2
    assert v.add_line(sid, 1, b"zz") is False


def test_finish_removes_recordings(settings):
    v = make(settings, {"l0": "noite feliz"})
    sid = v.start(song(), "B")
    v.add_line(sid, 0, b"l0")
    v.finish(sid)
    assert not any((settings.temp_dir / "verify").glob("*/*"))


def test_no_lines_gives_zero(settings):
    v = make(settings, {})
    sid = v.start(song(), "A")
    assert v.finish(sid) == {"ratio": 0.0, "bonus": 0, "heard": 0, "expected": 5}


def test_isolate_used_only_in_scenario_a(settings):
    calls = []

    def isolate(src, dst):
        calls.append(src)
        dst.write_bytes(src.read_bytes())
        return dst

    v = make(settings, {"l0": "noite feliz"}, isolate=isolate)
    sid = v.start(song(), "B")
    v.add_line(sid, 0, b"l0")
    v.finish(sid)
    assert calls == []
    sid = v.start(song(), "A")
    v.add_line(sid, 0, b"l0")
    assert v.finish(sid)["heard"] == 2
    assert len(calls) == 1


def test_transcriber_error_counts_as_zero(settings):
    def broken(path, language):
        raise RuntimeError("falhou")

    v = VerifySessions(settings.temp_dir, broken, isolate=None, bonus_points=300)
    sid = v.start(song(), "B")
    v.add_line(sid, 0, b"l0")
    assert v.finish(sid)["bonus"] == 0
