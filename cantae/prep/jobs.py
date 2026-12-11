"""Fila de preparação de músicas e máquina de estados dos jobs."""

from __future__ import annotations

import shutil
import threading
import traceback
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from cantae.library import (
    COVER_FILE,
    INSTRUMENTAL_FILE,
    VOCALS_FILE,
    Line,
    Melody,
    Song,
    save_song,
    slugify,
    song_dir,
)
from cantae.prep.download import Fetched

STATES = ("queued", "downloading", "separating", "awaiting_lyrics", "aligning", "done", "error")


class PrepSteps(Protocol):
    def fetch(self, source: str, workdir: Path) -> Fetched: ...
    def separate(self, wav: Path, outdir: Path) -> tuple[Path, Path]: ...
    def find_lyrics(self, artist: str | None, title: str, vocals: Path) -> str | None: ...
    def language(self, vocals: Path) -> str: ...
    def align(self, vocals: Path, lines: list[str], language: str) -> list[Line]: ...
    def melody(self, vocals: Path) -> Melody: ...


@dataclass
class Job:
    id: str
    source: str
    state: str = "queued"
    message: str = ""
    title: str | None = None
    artist: str | None = None
    suggestion: str | None = None
    song_id: str | None = None
    lyrics: str | None = None
    fetched: Fetched | None = field(default=None, repr=False)
    instrumental: Path | None = field(default=None, repr=False)
    vocals: Path | None = field(default=None, repr=False)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source,
            "state": self.state,
            "message": self.message,
            "title": self.title,
            "artist": self.artist,
            "suggestion": self.suggestion,
            "songId": self.song_id,
        }


class JobQueue:
    def __init__(self, library_dir: Path, work_dir: Path, steps: PrepSteps, autostart: bool = True):
        self.library_dir = library_dir
        self.work_dir = work_dir
        self.steps = steps
        self._jobs: dict[str, Job] = {}
        self._pending: deque[str] = deque()
        self._lock = threading.Lock()
        self._wake = threading.Event()
        if autostart:
            threading.Thread(target=self._loop, daemon=True, name="cantae-prep").start()

    # ---------- API pública ----------
    def submit(self, source: str) -> Job:
        job = Job(id=uuid.uuid4().hex[:10], source=source.strip())
        with self._lock:
            self._jobs[job.id] = job
            self._pending.append(job.id)
        self._wake.set()
        return job

    def list(self) -> list[Job]:
        with self._lock:
            return list(self._jobs.values())

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def confirm_lyrics(self, job_id: str, artist: str | None, title: str, text: str) -> Job:
        job = self.get(job_id)
        if job is None:
            raise KeyError(job_id)
        if job.state != "awaiting_lyrics":
            raise ValueError("Este job não está aguardando letra.")
        if not [l for l in text.splitlines() if l.strip()]:
            raise ValueError("A letra está vazia.")
        if not title.strip():
            raise ValueError("Informe o título.")
        job.artist = (artist or "").strip() or None
        job.title = title.strip()
        job.lyrics = text
        job.state = "queued"
        job.message = "Na fila para alinhar a letra"
        with self._lock:
            self._pending.append(job.id)
        self._wake.set()
        return job

    def run_pending(self) -> None:
        """Processa tudo o que está na fila (usado pelo worker e pelos testes)."""
        while True:
            with self._lock:
                if not self._pending:
                    return
                job = self._jobs[self._pending.popleft()]
            self._process(job)

    # ---------- interno ----------
    def _loop(self) -> None:
        while True:
            self._wake.wait()
            self._wake.clear()
            self.run_pending()

    def _workdir(self, job: Job) -> Path:
        d = self.work_dir / job.id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _process(self, job: Job) -> None:
        try:
            if job.lyrics is None:
                self._acquire(job)
            else:
                self._finish(job)
        except Exception as exc:  # erro de qualquer etapa vira estado do job
            traceback.print_exc()
            job.state = "error"
            job.message = str(exc) or exc.__class__.__name__
            shutil.rmtree(self.work_dir / job.id, ignore_errors=True)

    def _acquire(self, job: Job) -> None:
        work = self._workdir(job)
        job.state, job.message = "downloading", "Baixando e convertendo o áudio"
        job.fetched = self.steps.fetch(job.source, work)
        job.title, job.artist = job.fetched.title, job.fetched.artist
        job.state, job.message = "separating", "Separando voz e instrumental"
        job.instrumental, job.vocals = self.steps.separate(job.fetched.wav, work)
        job.message = "Buscando a letra"
        job.suggestion = self.steps.find_lyrics(job.artist, job.title, job.vocals)
        job.state = "awaiting_lyrics"
        job.message = "Revise a letra e confirme" if job.suggestion else "Letra não encontrada: cole a letra"

    def _unique_id(self, base: str) -> str:
        candidate, n = base, 2
        while song_dir(self.library_dir, candidate).exists():
            candidate = f"{base}-{n}"
            n += 1
        return candidate

    def _finish(self, job: Job) -> None:
        job.state, job.message = "aligning", "Alinhando a letra palavra a palavra"
        lines = [l.strip() for l in job.lyrics.splitlines() if l.strip()]
        language = self.steps.language(job.vocals)
        aligned = self.steps.align(job.vocals, lines, language)
        job.message = "Extraindo a melodia"
        melody = self.steps.melody(job.vocals)

        song_id = self._unique_id(slugify(job.artist, job.title))
        dest = song_dir(self.library_dir, song_id)
        dest.mkdir(parents=True)
        shutil.copyfile(job.instrumental, dest / INSTRUMENTAL_FILE)
        shutil.copyfile(job.vocals, dest / VOCALS_FILE)
        if job.fetched.thumbnail and job.fetched.thumbnail.is_file():
            shutil.copyfile(job.fetched.thumbnail, dest / COVER_FILE)
        save_song(
            Song(
                id=song_id,
                title=job.title,
                artist=job.artist,
                language=language,
                duration_s=job.fetched.duration_s,
                source=job.source,
                lines=aligned,
                melody=melody,
            ),
            self.library_dir,
        )
        job.song_id = song_id
        job.state, job.message = "done", "Pronta"
        shutil.rmtree(self.work_dir / job.id, ignore_errors=True)
