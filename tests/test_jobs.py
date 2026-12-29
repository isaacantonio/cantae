import json
import time
from pathlib import Path

import pytest

from cantae.library import Line, Melody, Word, load_song
from cantae.prep.download import Fetched, guess_artist_title
from cantae.prep.jobs import JobQueue, Suggestion


class FakeSteps:
    def __init__(self, lyrics="Primeira linha\nSegunda linha", fail_on=None):
        self.lyrics = lyrics
        self.fail_on = fail_on

    def fetch(self, source, workdir: Path) -> Fetched:
        if source == self.fail_on:
            raise RuntimeError("Vídeo indisponível")
        wav = workdir / "audio.wav"
        wav.write_bytes(b"orig")
        return Fetched(wav=wav, title="Música", artist="Artista", thumbnail=None, duration_s=30.0)

    def separate(self, wav, outdir):
        inst, voc = outdir / "no_vocals.wav", outdir / "vocals.wav"
        inst.write_bytes(b"inst")
        voc.write_bytes(b"voc")
        return inst, voc

    def find_lyrics(self, fetched, vocals):
        return Suggestion(self.lyrics, "ai") if self.lyrics else None

    def search_online(self, artist, title, duration_s):
        return Suggestion(f"letra de {title}", "online") if artist == "Artista" else None

    def language(self, vocals):
        return "pt"

    def align(self, vocals, lines, language):
        return [Line(start=i, end=i + 1, text=t, words=[Word(text=t, start=i, end=i + 1)]) for i, t in enumerate(lines)]

    def melody(self, vocals):
        return Melody(hop_s=0.01, hz=[0.0, 220.0])


def make_queue(settings, steps):
    return JobQueue(settings.library_dir, settings.temp_dir / "prep", steps, autostart=False)


def test_happy_path(settings):
    q = make_queue(settings, FakeSteps())
    job = q.submit("https://youtu.be/x")
    q.run_pending()
    job = q.get(job.id)
    assert job.state == "awaiting_lyrics"
    assert job.suggestion == "Primeira linha\nSegunda linha"
    assert (job.artist, job.title) == ("Artista", "Música")

    q.confirm_lyrics(job.id, "Artista", "Música", "Primeira linha\n\nSegunda linha\n")
    q.run_pending()
    job = q.get(job.id)
    assert job.state == "done", job.message
    song = load_song(settings.library_dir, job.song_id)
    assert [l.text for l in song.lines] == ["Primeira linha", "Segunda linha"]
    assert song.language == "pt"
    assert (settings.library_dir / job.song_id / "instrumental.wav").read_bytes() == b"inst"
    assert not (settings.temp_dir / "prep" / job.id).exists()


def test_error_does_not_block_queue(settings):
    q = make_queue(settings, FakeSteps(fail_on="ruim"))
    bad = q.submit("ruim")
    good = q.submit("bom")
    q.run_pending()
    assert q.get(bad.id).state == "error"
    assert "indisponível" in q.get(bad.id).message
    assert q.get(good.id).state == "awaiting_lyrics"


def test_no_lyrics_found(settings):
    q = make_queue(settings, FakeSteps(lyrics=None))
    job = q.submit("x")
    q.run_pending()
    assert q.get(job.id).state == "awaiting_lyrics"
    assert q.get(job.id).suggestion is None


def test_duplicate_song_id_gets_suffix(settings):
    q = make_queue(settings, FakeSteps())
    ids = []
    for _ in range(2):
        job = q.submit("x")
        q.run_pending()
        q.confirm_lyrics(job.id, "Artista", "Música", "a")
        q.run_pending()
        ids.append(q.get(job.id).song_id)
    assert ids == ["artista-musica", "artista-musica-2"]


def test_confirm_with_empty_lyrics_is_rejected(settings):
    q = make_queue(settings, FakeSteps())
    job = q.submit("x")
    q.run_pending()
    try:
        q.confirm_lyrics(job.id, "A", "B", "  \n ")
    except ValueError:
        pass
    else:
        raise AssertionError("esperava ValueError")


def _make_song(settings, q):
    job = q.submit("x")
    q.run_pending()
    q.confirm_lyrics(job.id, "Artista", "Música", "Primeira linha\nSegunda linha")
    q.run_pending()
    return q.get(job.id).song_id


def test_reprocess_realigns_same_song(settings):
    q = make_queue(settings, FakeSteps())
    song_id = _make_song(settings, q)
    job = q.reprocess(song_id)
    assert job.state == "awaiting_lyrics"
    assert job.suggestion == "Primeira linha\nSegunda linha"
    q.confirm_lyrics(job.id, "Artista", "Música", "Linha nova\nOutra\nTerceira")
    q.run_pending()
    assert q.get(job.id).state == "done", q.get(job.id).message
    assert q.get(job.id).song_id == song_id
    song = load_song(settings.library_dir, song_id)
    assert [l.text for l in song.lines] == ["Linha nova", "Outra", "Terceira"]
    assert (settings.library_dir / song_id / "instrumental.wav").read_bytes() == b"inst"
    assert not (settings.library_dir / "artista-musica-2").exists()


def test_reprocess_unknown_song(settings):
    q = make_queue(settings, FakeSteps())
    try:
        q.reprocess("nao-existe")
    except KeyError:
        pass
    else:
        raise AssertionError("esperava KeyError")


def test_queue_survives_restart(settings):
    q = make_queue(settings, FakeSteps())
    waiting = q.submit("a")
    q.run_pending()  # fica aguardando letra
    queued = q.submit("b")  # não chegou a rodar

    q2 = make_queue(settings, FakeSteps())
    assert q2.get(waiting.id).state == "awaiting_lyrics"
    assert q2.get(waiting.id).suggestion == "Primeira linha\nSegunda linha"
    assert q2.get(queued.id).state == "queued"
    q2.run_pending()
    assert q2.get(queued.id).state == "awaiting_lyrics"
    q2.confirm_lyrics(waiting.id, "Artista", "Música", "a")
    q2.run_pending()
    assert q2.get(waiting.id).state == "done", q2.get(waiting.id).message


def test_interrupted_step_restarts(settings):
    q = make_queue(settings, FakeSteps())
    job = q.submit("a")
    job.state = "separating"  # simula queda no meio da separação
    q._save()
    q2 = make_queue(settings, FakeSteps())
    assert q2.get(job.id).state == "queued"
    q2.run_pending()
    assert q2.get(job.id).state == "awaiting_lyrics"


def test_guess_artist_title():
    assert guess_artist_title("Artista - Música (Official Video)", "x") == ("Artista", "Música")
    assert guess_artist_title("Música [Lyrics]", "Artista - Topic") == ("Artista", "Música")
    assert guess_artist_title("Música (Clipe Oficial)", None) == (None, "Música")


def _deny_replace(monkeypatch, times):
    """Simula o Windows recusando a troca do arquivo (antivírus ou outro programa lendo)."""
    real, left = Path.replace, [times]

    def replace(self, target):
        if self.name == "jobs.tmp" and left[0] > 0:
            left[0] -= 1
            raise PermissionError(5, "Acesso negado")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", replace)


def test_store_survives_a_brief_denied_write(tmp_path, monkeypatch):
    q = JobQueue(tmp_path / "library", tmp_path / "tmp", FakeSteps(), autostart=False)
    _deny_replace(monkeypatch, 2)
    job = q.submit("https://youtu.be/x")
    saved = json.loads((tmp_path / "tmp" / "jobs.json").read_text(encoding="utf-8"))
    assert [j["id"] for j in saved["jobs"]] == [job.id]


def test_queue_keeps_running_when_the_store_cannot_be_written(tmp_path, monkeypatch):
    monkeypatch.setattr("cantae.prep.jobs.SAVE_RETRY_S", 0, raising=False)
    q = JobQueue(tmp_path / "library", tmp_path / "tmp", FakeSteps(), autostart=False)
    _deny_replace(monkeypatch, 10**6)
    a, b = q.submit("https://youtu.be/a"), q.submit("https://youtu.be/b")
    q.run_pending()
    assert (a.state, b.state) == ("awaiting_lyrics", "awaiting_lyrics")


def test_restored_queue_starts_by_itself(settings):
    job = make_queue(settings, FakeSteps()).submit("https://youtu.be/x")  # fechado antes de processar
    q = JobQueue(settings.library_dir, settings.temp_dir / "prep", FakeSteps())
    deadline = time.monotonic() + 3
    while q.get(job.id).state != "awaiting_lyrics" and time.monotonic() < deadline:
        time.sleep(0.02)
    assert q.get(job.id).state == "awaiting_lyrics"


def test_suggestion_tells_where_the_lyrics_came_from(settings):
    q = make_queue(settings, FakeSteps())
    job = q.submit("x")
    q.run_pending()
    assert job.to_dict()["lyricsSource"] == "ai" and "IA" in job.message
    assert make_queue(settings, FakeSteps()).get(job.id).lyrics_source == "ai"  # sobrevive a fechar o programa


def test_names_are_fixed_when_the_video_title_was_misleading(settings):
    class Online(FakeSteps):
        def find_lyrics(self, fetched, vocals):
            return Suggestion("letra", "online", artist="Tribalistas", title="Velha Infância")

    q = make_queue(settings, Online())
    job = q.submit("x")
    q.run_pending()
    assert (job.artist, job.title, job.lyrics_source) == ("Tribalistas", "Velha Infância", "online")


def test_search_lyrics_again_with_the_names_typed_in_the_review(settings):
    q = make_queue(settings, FakeSteps(lyrics=None))
    job = q.submit("x")
    q.run_pending()
    assert q.search_lyrics(job.id, "Artista", "Certa").text == "letra de Certa"
    assert (job.suggestion, job.lyrics_source) == ("letra de Certa", "online")
    assert q.search_lyrics(job.id, "Ninguém", "Nada") is None
    assert job.suggestion == "letra de Certa"  # não achar não apaga o que já havia
    with pytest.raises(ValueError):
        q.search_lyrics(job.id, " ", "Certa")


@pytest.mark.parametrize("doubtful", [True, False])
def test_lost_lines_are_fixed_and_doubt_is_told(settings, doubtful):
    class Fixing(FakeSteps):
        def fix_lost(self, vocals, lines, language, artist, title):
            assert (language, artist, title) == ("pt", "Artista", "Música")
            return [l.model_copy(update={"start": l.start + 0.5}) for l in lines], doubtful

    q = make_queue(settings, Fixing())
    job = q.submit("https://youtu.be/x")
    q.run_pending()
    q.confirm_lyrics(job.id, "Artista", "Música", "A\nB")
    q.run_pending()
    job = q.get(job.id)
    assert job.state == "done"
    assert ("confira" in job.message) == doubtful
    assert load_song(settings.library_dir, job.song_id).lines[0].start == 0.5
