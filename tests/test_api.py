import json

from fastapi.testclient import TestClient

from cantae.app import create_app
from cantae.library import Line, Melody, Song, Word, save_song
from cantae.prep.jobs import JobQueue
from tests.test_jobs import FakeSteps


class FakeVerifier:
    def __init__(self):
        self.lines = []

    def start(self, song, scenario):
        self.song = song
        return "sid1"

    def add_line(self, sid, idx, data):
        self.lines.append((idx, data))
        return True

    def finish(self, sid):
        return {"ratio": 0.5, "bonus": 150, "heard": 1, "expected": 2}


def client(settings, verifier=None):
    jobs = JobQueue(settings.library_dir, settings.temp_dir / "prep", FakeSteps(), autostart=False)
    app = create_app(settings, jobs=jobs, verifier=verifier or FakeVerifier())
    return TestClient(app), jobs


def add_song(settings):
    save_song(
        Song(id="a-b", title="B", artist="A", language="pt", duration_s=5, source="x",
             lines=[Line(start=0, end=1, text="oi", words=[Word(text="oi", start=0, end=1)])],
             melody=Melody(hop_s=0.01, hz=[])),
        settings.library_dir,
    )


def test_songs_list_and_detail(settings):
    add_song(settings)
    c, _ = client(settings)
    assert [s["id"] for s in c.get("/api/songs").json()] == ["a-b"]
    assert c.get("/api/songs/a-b").json()["lines"][0]["text"] == "oi"
    assert c.get("/api/songs/nao-existe").status_code == 404


def test_patch_sync_offset(settings):
    add_song(settings)
    c, _ = client(settings)
    assert c.patch("/api/songs/a-b", json={"syncOffsetMs": -120}).status_code == 200
    assert c.get("/api/songs/a-b").json()["syncOffsetMs"] == -120


def test_prep_job_flow(settings):
    c, jobs = client(settings)
    job = c.post("/api/prep/jobs", json={"source": "https://youtu.be/x"}).json()
    jobs.run_pending()
    listed = c.get("/api/prep/jobs").json()
    assert listed[0]["state"] == "awaiting_lyrics"
    r = c.post(f"/api/prep/jobs/{job['id']}/lyrics", json={"artist": "A", "title": "T", "text": "uma linha"})
    assert r.status_code == 200
    jobs.run_pending()
    assert c.get("/api/prep/jobs").json()[0]["state"] == "done"


def test_lyrics_errors(settings):
    c, jobs = client(settings)
    assert c.post("/api/prep/jobs/nope/lyrics", json={"artist": "", "title": "T", "text": "x"}).status_code == 404
    job = c.post("/api/prep/jobs", json={"source": "x"}).json()
    jobs.run_pending()
    r = c.post(f"/api/prep/jobs/{job['id']}/lyrics", json={"artist": "", "title": "T", "text": "  "})
    assert r.status_code == 400


def test_empty_source_rejected(settings):
    c, _ = client(settings)
    assert c.post("/api/prep/jobs", json={"source": "  "}).status_code == 400


def test_verify_flow_and_results(settings):
    add_song(settings)
    v = FakeVerifier()
    c, _ = client(settings, v)
    sid = c.post("/api/verify", json={"songId": "a-b", "scenario": "A"}).json()["sessionId"]
    r = c.post(f"/api/verify/{sid}/lines/0", content=b"RIFF", headers={"Content-Type": "audio/wav"})
    assert r.status_code == 200 and v.lines == [(0, b"RIFF")]
    assert c.post(f"/api/verify/{sid}/finish").json()["bonus"] == 150
    c.post("/api/results", json={"name": "Ana", "songId": "a-b", "total": 900})
    row = json.loads(settings.results_file.read_text(encoding="utf-8").strip())
    assert row["name"] == "Ana"


def test_disk_endpoint(settings):
    c, _ = client(settings)
    assert c.get("/api/system/disk").json()["freeGb"] > 0
