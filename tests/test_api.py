import json

from fastapi.testclient import TestClient

from cantae.app import create_app
from cantae.library import Line, Melody, Song, Word, save_song
from cantae.prep.jobs import JobQueue
from tests.test_jobs import FakeSteps


def client(settings):
    jobs = JobQueue(settings.library_dir, settings.temp_dir / "prep", FakeSteps(), autostart=False)
    app = create_app(settings, jobs=jobs)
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


def test_round_holds_the_prep_queue_until_it_ends(settings):
    add_song(settings)
    c, jobs = client(settings)
    rid = c.post("/api/rounds", json={"songId": "a-b"}).json()["roundId"]
    assert jobs.busy()
    assert c.post(f"/api/rounds/{rid}/finish").status_code == 200
    assert not jobs.busy()
    assert c.post(f"/api/rounds/{rid}/finish").status_code == 200  # repetir não é erro
    assert c.post("/api/rounds", json={"songId": "nao-existe"}).status_code == 404


def test_search_lyrics_endpoint(settings):
    c, jobs = client(settings)
    jid = c.post("/api/prep/jobs", json={"source": "x"}).json()["id"]
    jobs.run_pending()
    url = f"/api/prep/jobs/{jid}/search-lyrics"
    assert c.post(url, json={"artist": "Artista", "title": "Certa"}).json()["suggestion"] == "letra de Certa"
    assert c.post(url, json={"artist": "Ninguém", "title": "Nada"}).status_code == 404
    assert c.post(url, json={"artist": "", "title": "Certa"}).status_code == 400
    assert c.post("/api/prep/jobs/nada/search-lyrics", json={"artist": "A", "title": "B"}).status_code == 404


def test_results_are_saved(settings):
    c, _ = client(settings)
    c.post("/api/results", json={"name": "Ana", "songId": "a-b", "total": 900})
    row = json.loads(settings.results_file.read_text(encoding="utf-8").strip())
    assert row["name"] == "Ana"


def test_disk_endpoint(settings):
    c, _ = client(settings)
    assert c.get("/api/system/disk").json()["freeGb"] > 0
