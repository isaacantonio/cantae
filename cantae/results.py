"""Registro de resultados das rodadas (JSON Lines)."""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path

_lock = threading.Lock()


def append_result(path: Path, record: dict) -> dict:
    row = {"timestamp": datetime.now().isoformat(timespec="seconds"), **record}
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock, path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row
