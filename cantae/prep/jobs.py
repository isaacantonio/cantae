"""Fila de preparação de músicas e máquina de estados dos jobs."""

from __future__ import annotations

import json
import shutil
import threading
import time
import traceback
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol

from cantae.library import (
    COVER_FILE,
    INSTRUMENTAL_FILE,
    VOCALS_FILE,
    Line,
    load_song,
    Melody,
    Song,
    save_song,
    slugify,
    song_dir,
)
from cantae.prep.download import Fetched

SAVE_TRIES = 10
SAVE_RETRY_S = 0.1
STATES = ("queued", "downloading", "separating", "awaiting_lyrics", "aligning", "done", "error")
RUNNING = ("downloading", "separating", "aligning")
CHECK_TIMING = "Pronta, mas a letra pode estar fora do tempo: confira em “Prévia e ajustes”"
KEEP_FINISHED = 30  # jobs concluídos que continuam na lista
AWAITING_MAX_AGE_S = 30 * 24 * 3600  # letra não revisada em 30 dias: descarta (cada um guarda ~50 MB)


LYRICS_MESSAGE = {
    "online": "Letra encontrada na internet: dê uma olhada e confirme",
    "ai": "Letra escrita de ouvido pela IA: confira com atenção",
}


@dataclass(frozen=True)
class Suggestion:
    """Letra sugerida para a revisão e de onde ela veio."""

    text: str
    source: str  # "online" (site de letras) ou "ai" (transcrição)
    artist: str | None = None  # nomes certos, quando o título do vídeo enganava
    title: str | None = None
    note: str = ""

    @property
    def message(self) -> str:
        return self.note or LYRICS_MESSAGE[self.source]


class PrepSteps(Protocol):
    def fetch(self, source: str, workdir: Path) -> Fetched: ...
    def separate(self, wav: Path, outdir: Path) -> tuple[Path, Path]: ...
    def find_lyrics(self, fetched: Fetched, vocals: Path) -> Suggestion | None: ...
    def search_online(self, artist: str, title: str, duration_s: float) -> Suggestion | None: ...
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
    lyrics_source: str | None = None  # "online" ou "ai"
    song_id: str | None = None
    lyrics: str | None = None
    fetched: Fetched | None = field(default=None, repr=False)
    instrumental: Path | None = field(default=None, repr=False)
    vocals: Path | None = field(default=None, repr=False)
    target_song_id: str | None = None  # reprocessamento: sobrescreve esta música
    created: float = field(default_factory=time.time)

    def to_store(self) -> dict:
        f = self.fetched
        return {
            **self.to_dict(),
            "lyrics": self.lyrics,
            "targetSongId": self.target_song_id,
            "created": self.created,
            "instrumental": str(self.instrumental) if self.instrumental else None,
            "vocals": str(self.vocals) if self.vocals else None,
            "fetched": None
            if f is None
            else {
                "wav": str(f.wav),
                "title": f.title,
                "artist": f.artist,
                "thumbnail": str(f.thumbnail) if f.thumbnail else None,
                "durationS": f.duration_s,
            },
        }

    @classmethod
    def from_store(cls, d: dict) -> "Job":
        f = d.get("fetched")
        return cls(
            id=d["id"],
            source=d["source"],
            state=d["state"],
            message=d.get("message", ""),
            title=d.get("title"),
            artist=d.get("artist"),
            suggestion=d.get("suggestion"),
            lyrics_source=d.get("lyricsSource"),
            song_id=d.get("songId"),
            lyrics=d.get("lyrics"),
            target_song_id=d.get("targetSongId"),
            created=d.get("created") or time.time(),
            instrumental=Path(d["instrumental"]) if d.get("instrumental") else None,
            vocals=Path(d["vocals"]) if d.get("vocals") else None,
            fetched=None
            if not f
            else Fetched(
                wav=Path(f["wav"]),
                title=f["title"],
                artist=f.get("artist"),
                thumbnail=Path(f["thumbnail"]) if f.get("thumbnail") else None,
                duration_s=f["durationS"],
            ),
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source,
            "state": self.state,
            "message": self.message,
            "title": self.title,
            "artist": self.artist,
            "suggestion": self.suggestion,
            "lyricsSource": self.lyrics_source,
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
        self._save_lock = threading.Lock()
        self._wake = threading.Event()
        self._store = work_dir / "jobs.json"
        # Quando devolve True (alguém cantando), a preparação espera antes das etapas pesadas,
        # para o computador não engasgar no meio da música.
        self.busy: Callable[[], bool] | None = None
        self.busy_poll_s = 2.0
        self._load()
        if self._pending:
            self._wake.set()  # retoma sozinha o que ficou na fila ao fechar
        if autostart:
            threading.Thread(target=self._loop, daemon=True, name="cantae-prep").start()

    # ---------- API pública ----------
    def submit(self, source: str) -> Job:
        job = Job(id=uuid.uuid4().hex[:10], source=source.strip())
        with self._lock:
            self._jobs[job.id] = job
            self._pending.append(job.id)
        self._save()
        self._wake.set()
        return job

    def reprocess(self, song_id: str) -> Job:
        """Abre uma música pronta para revisar a letra e alinhar de novo (mesma música)."""
        folder = song_dir(self.library_dir, song_id)
        if not (folder / "song.json").is_file():
            raise KeyError(song_id)
        song = load_song(self.library_dir, song_id)
        vocals, inst = folder / VOCALS_FILE, folder / INSTRUMENTAL_FILE
        job = Job(
            id=uuid.uuid4().hex[:10],
            source=song.source,
            state="awaiting_lyrics",
            message="Revise a letra e confirme para alinhar de novo",
            title=song.title,
            artist=song.artist,
            suggestion="\n".join(l.text for l in song.lines),
            target_song_id=song_id,
            instrumental=inst,
            vocals=vocals,
            fetched=Fetched(wav=vocals, title=song.title, artist=song.artist, thumbnail=None, duration_s=song.duration_s),
        )
        with self._lock:
            self._jobs[job.id] = job
        self._save()
        return job

    def discard(self, job_id: str) -> None:
        """Tira um job da lista e apaga os arquivos temporários dele."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            if job.state in RUNNING:
                raise ValueError("Esta música está sendo processada agora; espere terminar.")
            del self._jobs[job_id]
            if job_id in self._pending:
                self._pending.remove(job_id)
        self._cleanup(job)
        self._save()

    def _cleanup(self, job: Job) -> None:
        shutil.rmtree(self.work_dir / job.id, ignore_errors=True)
        self._drop_upload(job.source)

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
        self._save()
        self._wake.set()
        return job

    def search_lyrics(self, job_id: str, artist: str | None, title: str) -> Suggestion | None:
        """Procura a letra de novo com os nomes corrigidos na revisão. Se não achar, a sugestão atual fica."""
        job = self.get(job_id)
        if job is None:
            raise KeyError(job_id)
        if job.state != "awaiting_lyrics":
            raise ValueError("Este job não está aguardando letra.")
        artist, title = (artist or "").strip(), title.strip()
        if not artist or not title:
            raise ValueError("Preencha o artista e o título para buscar.")
        found = self.steps.search_online(artist, title, job.fetched.duration_s if job.fetched else 0)
        if found:
            self._suggest(job, found)
            self._save()
        return found

    def run_pending(self) -> None:
        """Processa tudo o que está na fila (usado pelo worker e pelos testes)."""
        while True:
            with self._lock:
                if not self._pending:
                    return
                job = self._jobs[self._pending.popleft()]
            self._process(job)

    # ---------- persistência ----------
    def _save(self) -> None:
        """Guarda a fila no disco. Uma falha aqui nunca derruba a preparação: a próxima gravação põe em dia."""
        with self._save_lock:  # a página e a preparação gravam o mesmo arquivo
            with self._lock:
                data = {"jobs": [j.to_store() for j in self._jobs.values()], "pending": list(self._pending)}
            text = json.dumps(data, ensure_ascii=False, indent=1)
            tmp = self._store.with_suffix(".tmp")
            for attempt in range(SAVE_TRIES):
                try:
                    self._store.parent.mkdir(parents=True, exist_ok=True)
                    tmp.write_text(text, encoding="utf-8")
                    tmp.replace(self._store)
                    return
                except OSError:  # no Windows, antivírus ou outro programa lendo recusa a troca por um instante
                    if attempt == SAVE_TRIES - 1:
                        traceback.print_exc()
                    else:
                        time.sleep(SAVE_RETRY_S)

    def _load(self) -> None:
        """Retoma a fila depois de o servidor fechar: nada se perde."""
        try:
            data = json.loads(self._store.read_text(encoding="utf-8")) if self._store.is_file() else {}
        except (OSError, json.JSONDecodeError):
            data = {}
        for d in data.get("jobs", []):
            job = Job.from_store(d)
            files_ok = bool(job.vocals and job.vocals.is_file() and job.instrumental and job.instrumental.is_file())
            if job.state in ("done", "error"):
                pass
            elif job.state == "awaiting_lyrics" or (job.lyrics is not None and job.state in ("queued", "aligning")):
                if not files_ok:
                    job.state, job.message = "error", "Arquivos temporários perdidos: adicione a música de novo"
                elif job.state != "awaiting_lyrics":
                    job.state, job.message = "queued", "Na fila para alinhar a letra"
                    self._pending.append(job.id)
            else:  # parou no meio do download/separação: recomeça do zero
                job.state, job.message, job.lyrics = "queued", "Na fila (retomada)", None
                self._pending.append(job.id)
            self._jobs[job.id] = job
        self._prune()
        self._sweep_orphans()
        self._save()

    def _prune(self) -> None:
        """Lista não cresce para sempre: só os últimos concluídos e letras pendentes recentes."""
        now = time.time()
        with self._lock:
            finished = [j.id for j in self._jobs.values() if j.state in ("done", "error")]
            drop = finished[:-KEEP_FINISHED] if len(finished) > KEEP_FINISHED else []
            drop += [
                j.id
                for j in self._jobs.values()
                if j.state == "awaiting_lyrics" and now - j.created > AWAITING_MAX_AGE_S
            ]
            gone = [self._jobs.pop(i) for i in drop]
        for job in gone:
            self._cleanup(job)

    def _sweep_orphans(self) -> None:
        """Apaga pastas temporárias que nenhum job usa mais (ex.: computador desligou no meio)."""
        live = set(self._jobs)
        if self.work_dir.is_dir():
            for d in self.work_dir.iterdir():
                if d.is_dir() and d.name not in live:
                    shutil.rmtree(d, ignore_errors=True)
        uploads = self.work_dir.parent / "uploads"
        if uploads.is_dir():
            used = {Path(j.source).resolve().parent for j in self._jobs.values() if not j.source.startswith(("http://", "https://"))}
            for d in uploads.iterdir():
                if d.is_dir() and d.resolve() not in used:
                    shutil.rmtree(d, ignore_errors=True)

    # ---------- interno ----------
    def _loop(self) -> None:
        while True:
            self._wake.wait()
            self._wake.clear()
            self.run_pending()

    def _wait_idle(self, job: Job) -> None:
        if not self.busy or not self.busy():
            return
        before = job.message
        job.message = "Aguardando o fim da música para continuar"
        self._save()
        while self.busy():
            time.sleep(self.busy_poll_s)
        job.message = before
        self._save()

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
            self._cleanup(job)
        self._prune()
        self._save()

    def _acquire(self, job: Job) -> None:
        work = self._workdir(job)
        job.state, job.message = "downloading", "Baixando e convertendo o áudio"
        self._save()
        job.fetched = self.steps.fetch(job.source, work)
        job.title, job.artist = job.fetched.title, job.fetched.artist
        job.state, job.message = "separating", "Separando voz e instrumental"
        self._save()
        self._wait_idle(job)
        job.instrumental, job.vocals = self.steps.separate(job.fetched.wav, work)
        self._drop_upload(job.source)  # daqui em diante a retomada não precisa mais do original
        job.message = "Buscando a letra"
        self._wait_idle(job)
        found = self.steps.find_lyrics(job.fetched, job.vocals)
        if found:
            job.artist, job.title = found.artist or job.artist, found.title or job.title
            self._suggest(job, found)
        else:
            job.message = "Letra não encontrada: cole a letra"
        job.state = "awaiting_lyrics"

    @staticmethod
    def _suggest(job: Job, found: Suggestion) -> None:
        job.suggestion, job.lyrics_source, job.message = found.text, found.source, found.message

    def _drop_upload(self, source: str) -> None:
        """Arquivo enviado pela página já foi convertido: a cópia enviada não é mais necessária."""
        uploads = (self.work_dir.parent / "uploads").resolve()
        try:
            src = Path(source).resolve()
        except (OSError, ValueError):
            return
        if src.parent.parent == uploads:
            shutil.rmtree(src.parent, ignore_errors=True)

    def _unique_id(self, base: str) -> str:
        candidate, n = base, 2
        while song_dir(self.library_dir, candidate).exists():
            candidate = f"{base}-{n}"
            n += 1
        return candidate

    def _finish(self, job: Job) -> None:
        job.state, job.message = "aligning", "Alinhando a letra palavra a palavra"
        self._save()
        self._wait_idle(job)
        lines = [l.strip() for l in job.lyrics.splitlines() if l.strip()]
        language = self.steps.language(job.vocals)
        aligned = self.steps.align(job.vocals, lines, language)
        doubtful = False
        if fix_lost := getattr(self.steps, "fix_lost", None):
            job.message = "Conferindo o tempo das linhas"
            aligned, doubtful = fix_lost(job.vocals, aligned, language, job.artist, job.title)
        job.message = "Extraindo a melodia"
        melody = self.steps.melody(job.vocals)
        refine = getattr(self.steps, "refine", None)
        if refine:
            job.message = "Acertando o início das linhas pela voz"
            aligned = refine(job.vocals, aligned, melody)

        sync_offset = 0
        if job.target_song_id:  # reprocessamento: mesma pasta, mesmos áudios
            song_id = job.target_song_id
            dest = song_dir(self.library_dir, song_id)
            if (dest / "song.json").is_file():
                sync_offset = load_song(self.library_dir, song_id).sync_offset_ms
        else:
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
                sync_offset_ms=sync_offset,
                source=job.source,
                lines=aligned,
                melody=melody,
            ),
            self.library_dir,
        )
        job.song_id = song_id
        job.state, job.message = "done", CHECK_TIMING if doubtful else "Pronta"
        shutil.rmtree(self.work_dir / job.id, ignore_errors=True)
