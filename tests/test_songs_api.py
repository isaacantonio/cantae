from fastapi.testclient import TestClient

from cantae.library import Line, Melody, Song, Word, load_song, save_song
from tests.test_app import create_test_app


def add_song(settings, song_id="a-b"):
    lines = [
        Line(start=1.0, end=2.0, text="um dois", words=[Word(text="um", start=1.0, end=1.5), Word(text="dois", start=1.5, end=2.0)]),
        Line(start=3.0, end=4.0, text="tres", words=[Word(text="tres", start=3.0, end=4.0)]),
    ]
    save_song(
        Song(id=song_id, title="B", artist="A", language="pt", duration_s=10, source="x", lines=lines, melody=Melody(hop_s=0.01, hz=[0.0])),
        settings.library_dir,
    )
    for f in ("instrumental.wav", "voz.wav"):
        (settings.library_dir / song_id / f).write_bytes(b"x")


def test_delete_song(settings):
    add_song(settings)
    client = TestClient(create_test_app(settings))
    assert client.delete("/api/songs/a-b").json() == {"ok": True}
    assert not (settings.library_dir / "a-b").exists()
    assert client.delete("/api/songs/a-b").status_code == 404
    assert client.delete("/api/songs/..").status_code in (404, 405)


def test_reprocess_song_creates_job(settings):
    add_song(settings)
    client = TestClient(create_test_app(settings))
    job = client.post("/api/songs/a-b/reprocess").json()
    assert job["state"] == "awaiting_lyrics"
    assert job["suggestion"] == "um dois\ntres"
    assert client.post("/api/songs/zz/reprocess").status_code == 404


def test_set_line_starts(settings):
    add_song(settings)
    client = TestClient(create_test_app(settings))
    assert client.put("/api/songs/a-b/timing", json={"starts": [1.5, 3.0]}).json() == {"ok": True}
    song = load_song(settings.library_dir, "a-b")
    assert [w.start for w in song.lines[0].words] == [1.5, 2.0]
    assert client.put("/api/songs/a-b/timing", json={"starts": [1.0]}).status_code == 400
