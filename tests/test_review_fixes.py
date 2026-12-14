"""Correções da revisão: fila espera a música, uploads, limite de duração, sessões abandonadas,
arquivo de jogadores, pedidos de outros sites e acerto automático do início das linhas."""

import time

import numpy as np
import pytest
import soundfile as sf

from cantae.library import Line, Melody, Song, Word, load_song, save_song
from cantae.prep.download import check_duration
from cantae.ranking import PlayerBook
from cantae.verify import VerifySessions
from tests.test_api import client
from tests.test_jobs import FakeSteps, make_queue
from tests.test_verify import song as verify_song


def test_prep_waits_while_someone_sings(settings):
    q = make_queue(settings, FakeSteps())
    singing = {"left": 2}
    messages = []

    def busy():
        messages.append(q.list()[0].message)
        singing["left"] -= 1
        return singing["left"] >= 0

    q.busy, q.busy_poll_s = busy, 0
    q.submit("https://youtu.be/x")
    q.run_pending()
    assert "Aguardando o fim da música para continuar" in messages
    assert q.list()[0].state == "awaiting_lyrics"


def test_uploaded_file_is_removed_after_separation(settings):
    folder = settings.temp_dir / "uploads" / "abc123"
    folder.mkdir(parents=True)
    up = folder / "musica.mp3"
    up.write_bytes(b"mp3")
    q = make_queue(settings, FakeSteps())
    q.submit(str(up))
    q.run_pending()
    assert not folder.exists()


def test_long_audio_is_refused():
    check_duration(14 * 60)
    with pytest.raises(RuntimeError, match="15 min"):
        check_duration(62 * 60)


def test_abandoned_verify_session_is_dropped(settings, monkeypatch):
    v = VerifySessions(settings.temp_dir, lambda p, l: "", isolate=None, bonus_points=300)
    sid = v.start(verify_song(), "B")
    assert v.active()
    real = time.monotonic
    monkeypatch.setattr("cantae.verify.time.monotonic", lambda: real() + 3600)
    assert not v.active()
    assert not (settings.temp_dir / "verify" / sid).exists()


def test_broken_players_file_does_not_block_saving(settings):
    settings.players_file.write_text("{ quebrado", encoding="utf-8")
    book = PlayerBook(settings.players_file)
    assert book.list() == []
    book.upsert("Ana")
    assert book.list() == [{"id": "ana", "name": "Ana"}]


def test_other_sites_cannot_change_data(settings):
    c, _ = client(settings)
    r = c.post("/api/ranking/clear", headers={"Origin": "https://site-qualquer.com"})
    assert r.status_code == 403
    r = c.post("/api/ranking/clear", headers={"Origin": "http://testserver"})
    assert r.status_code == 200
    assert c.post("/api/ranking/clear").status_code == 200  # sem Origin (ferramentas locais)


def _song_with_voice(settings):
    sr = 16000
    t = np.arange(sr * 4) / sr
    # voz começa em 1,35 s; o alinhador disse 1,0 s
    audio = np.where((t >= 1.35) & (t < 2.5), 0.3 * np.sin(2 * np.pi * 220 * t), 0.0003).astype(np.float32)
    hz = [220.0 if 1.37 <= i * 0.01 < 2.5 else 0.0 for i in range(400)]
    words = [Word(text="Foi", start=1.0, end=1.6), Word(text="tudo", start=1.6, end=2.2)]
    s = Song(id="s1", title="T", language="pt", duration_s=4, source="x",
             lines=[Line(start=1.0, end=2.2, text="Foi tudo", words=words)], melody=Melody(hop_s=0.01, hz=hz))
    save_song(s, settings.library_dir)
    sf.write(str(settings.library_dir / "s1" / "voz.wav"), audio, sr)


def test_auto_timing_suggests_then_applies(settings):
    _song_with_voice(settings)
    c, _ = client(settings)
    r = c.post("/api/songs/s1/timing/auto").json()
    assert r["applied"] is False and len(r["changes"]) == 1
    assert r["changes"][0]["before"] == 1.0 and abs(r["changes"][0]["after"] - 1.35) < 0.03
    assert load_song(settings.library_dir, "s1").lines[0].start == 1.0  # só sugeriu

    r = c.post("/api/songs/s1/timing/auto?apply=true").json()
    assert r["applied"] is True
    line = load_song(settings.library_dir, "s1").lines[0]
    assert abs(line.start - 1.35) < 0.03 and line.words[1].start == 1.6


def test_new_songs_get_refined_starts(settings):
    class RefiningSteps(FakeSteps):
        def refine(self, vocals, lines, melody):
            return [l.model_copy(update={"start": l.start + 0.25}) for l in lines]

    q = make_queue(settings, RefiningSteps())
    job = q.submit("https://youtu.be/x")
    q.run_pending()
    q.confirm_lyrics(job.id, "A", "M", "Uma linha")
    q.run_pending()
    assert load_song(settings.library_dir, q.get(job.id).song_id).lines[0].start == 0.25


# ---------- lixo e acúmulo ----------
def test_discard_removes_job_and_temp_files(settings):
    q = make_queue(settings, FakeSteps())
    job = q.submit("https://youtu.be/x")
    q.run_pending()
    work = settings.temp_dir / "prep" / job.id
    assert work.is_dir() and q.get(job.id).state == "awaiting_lyrics"
    q.discard(job.id)
    assert q.get(job.id) is None and not work.exists()
    assert make_queue(settings, FakeSteps()).get(job.id) is None  # não volta ao reiniciar


def test_cannot_discard_while_processing(settings):
    q = make_queue(settings, FakeSteps())
    job = q.submit("https://youtu.be/x")
    q.get(job.id).state = "separating"
    with pytest.raises(ValueError):
        q.discard(job.id)


def test_old_unreviewed_lyrics_expire(settings):
    q = make_queue(settings, FakeSteps())
    job = q.submit("https://youtu.be/x")
    q.run_pending()
    q.get(job.id).created -= 31 * 24 * 3600
    q._save()
    q2 = make_queue(settings, FakeSteps())
    assert q2.get(job.id) is None
    assert not (settings.temp_dir / "prep" / job.id).exists()


def test_finished_jobs_are_capped_while_running(settings):
    q = make_queue(settings, FakeSteps(fail_on="ruim"))
    for _ in range(35):
        q.submit("ruim")
    q.run_pending()
    assert len(q.list()) == 30


def test_orphan_temp_folders_are_swept_on_start(settings):
    orphan = settings.temp_dir / "prep" / "sobrou"
    orphan.mkdir(parents=True)
    (orphan / "audio.wav").write_bytes(b"x")
    up = settings.temp_dir / "uploads" / "velho"
    up.mkdir(parents=True)
    (up / "a.mp3").write_bytes(b"x")
    make_queue(settings, FakeSteps())
    assert not orphan.exists() and not up.exists()


def test_discard_api(settings):
    c, q = client(settings)
    job = q.submit("https://youtu.be/x")
    assert c.delete(f"/api/prep/jobs/{job.id}").status_code == 200
    assert c.delete(f"/api/prep/jobs/{job.id}").status_code == 404

# ---------- versão curta (API) ----------
def _chorus_song(settings):
    def L(i, text):
        return Line(start=20 + i * 9, end=28 + i * 9, text=text, words=[Word(text=w, start=20 + i * 9, end=28 + i * 9) for w in text.split()])

    verso, refrao = ["a b", "c d", "e f"], ["x y", "z w", "fim do refrao"]
    texts = verso + refrao + ["g h", "i j", "k l"] + refrao + refrao + ["m n", "o p"]
    s = Song(id="r1", title="R", language="pt", duration_s=200, source="x",
             lines=[L(i, t) for i, t in enumerate(texts)], melody=Melody(hop_s=0.01, hz=[]))
    save_song(s, settings.library_dir)
    return s


def test_song_api_reports_short_version_and_accepts_manual_end(settings):
    s = _chorus_song(settings)
    c, _ = client(settings)
    short = c.get("/api/songs/r1").json()["short"]
    assert s.lines[short["endLine"]].text == "fim do refrao"
    assert c.get("/api/songs").json()[0]["shortS"] == short["endS"]

    r = c.put("/api/songs/r1/short", json={"endLine": 5}).json()
    assert r["short"]["endLine"] == 5
    assert c.get("/api/songs/r1").json()["short"]["endLine"] == 5
    assert c.put("/api/songs/r1/short", json={"endLine": 99}).status_code == 400
    c.put("/api/songs/r1/short", json={"endLine": None})
    assert c.get("/api/songs/r1").json()["short"]["endLine"] == short["endLine"]


def test_verify_counts_only_sung_lines_in_short_version(settings):
    _chorus_song(settings)

    class Spy:
        def start(self, song, scenario):
            self.n = len(song.lines)
            return "sid"

    spy = Spy()
    c, _ = client(settings, verifier=spy)
    c.post("/api/verify", json={"songId": "r1", "scenario": "A", "lineCount": 6})
    assert spy.n == 6
    c.post("/api/verify", json={"songId": "r1", "scenario": "A"})
    assert spy.n == 17