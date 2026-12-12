"""Verificação de palavras: transcreve, linha a linha e em segundo plano, o que o participante cantou."""

from __future__ import annotations

import shutil
import threading
import time
import traceback
import uuid
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from cantae.library import Song
from cantae.textmatch import match_ratio, normalize_words

STALE_GRACE_S = 10 * 60  # pausas longas: a rodada só é dada como abandonada 10 min após o fim da música

Transcriber = Callable[[Path, str], str]
Isolator = Callable[[Path, Path], Path]


@dataclass
class _Session:
    song: Song
    scenario: str
    folder: Path
    futures: dict[int, Future] = field(default_factory=dict)
    finished: bool = False
    started: float = field(default_factory=time.monotonic)


class VerifySessions:
    def __init__(self, temp_dir: Path, transcriber: Transcriber, isolate: Isolator | None, bonus_points: int):
        self.root = temp_dir / "verify"
        self.transcriber = transcriber
        self.isolate = isolate
        self.bonus_points = bonus_points
        self._sessions: dict[str, _Session] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cantae-verify")
        shutil.rmtree(self.root, ignore_errors=True)  # gravações antigas nunca ficam no disco

    def start(self, song: Song, scenario: str) -> str:
        self._drop_stale()
        sid = uuid.uuid4().hex[:12]
        folder = self.root / sid
        folder.mkdir(parents=True)
        with self._lock:
            self._sessions[sid] = _Session(song=song, scenario=scenario, folder=folder)
        return sid

    def active(self) -> bool:
        """Alguém está cantando agora (ou a verificação ainda está terminando)."""
        self._drop_stale()
        with self._lock:
            return bool(self._sessions)

    def _drop_stale(self) -> None:
        """Rodadas abandonadas (navegador fechado no meio) não ficam gravadas nem travam a fila."""
        now = time.monotonic()
        with self._lock:
            stale = [k for k, s in self._sessions.items() if now - s.started > s.song.duration_s + STALE_GRACE_S]
            gone = [self._sessions.pop(k) for k in stale]
        for s in gone:
            shutil.rmtree(s.folder, ignore_errors=True)

    def add_line(self, sid: str, index: int, wav_bytes: bytes) -> bool:
        with self._lock:
            s = self._sessions.get(sid)
            if s is None or s.finished or index in s.futures:
                return False
            if not (0 <= index < len(s.song.lines)) or not s.song.lines[index].words:
                return False
            path = s.folder / f"{index:04d}.wav"
            path.write_bytes(wav_bytes)
            s.futures[index] = self._pool.submit(self._score_line, s, index, path)
        return True

    def _score_line(self, s: _Session, index: int, path: Path) -> float:
        try:
            audio = path
            if s.scenario == "A" and self.isolate is not None:
                audio = self.isolate(path, path.with_suffix(".voz.wav"))
            heard = normalize_words(self.transcriber(audio, s.song.language))
            expected = normalize_words(" ".join(w.text for w in s.song.lines[index].words))
            return match_ratio(expected, heard)
        except Exception:
            traceback.print_exc()
            return 0.0

    def finish(self, sid: str, timeout_s: float = 30) -> dict:
        with self._lock:
            s = self._sessions.pop(sid, None)
            if s is None:
                raise KeyError(sid)
            s.finished = True
        try:
            wait(list(s.futures.values()), timeout=timeout_s)
            expected_total = sum(len(l.words) for l in s.song.lines)
            hits = 0.0
            for index, fut in s.futures.items():
                if fut.done():
                    hits += fut.result() * len(s.song.lines[index].words)
            ratio = round(hits / expected_total, 4) if expected_total else 0.0
            return {
                "ratio": ratio,
                "bonus": round(ratio * self.bonus_points),
                "heard": round(hits),
                "expected": expected_total,
            }
        finally:
            shutil.rmtree(s.folder, ignore_errors=True)
