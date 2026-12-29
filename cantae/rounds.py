"""Rodadas em andamento: enquanto alguém canta, a preparação de músicas espera."""

from __future__ import annotations

import threading
import time
import uuid

STALE_GRACE_S = 10 * 60  # pausas longas: a rodada só é dada como abandonada 10 min após o fim da música


class Rounds:
    def __init__(self) -> None:
        self._ends: dict[str, float] = {}  # rodada -> instante em que passa a valer como abandonada
        self._lock = threading.Lock()

    def start(self, duration_s: float) -> str:
        rid = uuid.uuid4().hex[:12]
        with self._lock:
            self._ends[rid] = time.monotonic() + duration_s + STALE_GRACE_S
        return rid

    def finish(self, rid: str) -> None:
        with self._lock:
            self._ends.pop(rid, None)

    def active(self) -> bool:
        """Alguém está cantando agora. Rodadas abandonadas (navegador fechado no meio) não contam."""
        now = time.monotonic()
        with self._lock:
            self._ends = {k: end for k, end in self._ends.items() if end > now}
            return bool(self._ends)
