"""Jogadores e ranking geral (soma da melhor nota de cada música)."""

from __future__ import annotations

import json
import re
import shutil
import threading
import unicodedata
from datetime import datetime
from pathlib import Path

_lock = threading.Lock()


def player_id(name: str) -> str:
    """Identidade do jogador: o mesmo nome com ou sem acento/maiúscula é a mesma pessoa."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", ascii_name).strip().lower()


class PlayerBook:
    """Biblioteca de jogadores conhecidos (para reconhecer e autocompletar nomes)."""

    def __init__(self, path: Path):
        self.path = path

    def _read(self) -> dict[str, str]:
        if not self.path.is_file():
            return {}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}  # arquivo estragado não pode impedir de salvar placares
        return data if isinstance(data, dict) else {}

    def upsert(self, name: str) -> dict:
        display = re.sub(r"\s+", " ", name).strip()
        pid = player_id(display)
        with _lock:
            data = self._read()
            data[pid] = display
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")  # grava inteiro e troca: nunca fica pela metade
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.path)
        return {"id": pid, "name": display}

    def list(self) -> list[dict]:
        return [{"id": k, "name": v} for k, v in sorted(self._read().items())]


def read_results(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def compute_ranking(rows: list[dict]) -> dict:
    players: dict[str, dict] = {}
    songs: dict[str, dict] = {}
    for r in rows:
        name, song_id, total = r.get("name"), r.get("songId"), r.get("total")
        if not name or not song_id or not isinstance(total, (int, float)):
            continue
        # Rodadas antigas tinham até 300 pts de bônus pela letra; sem ele, todas ficam na mesma escala.
        bonus = r.get("wordsBonus")
        total -= bonus if isinstance(bonus, (int, float)) else 0
        pid = r.get("playerId") or player_id(name)
        p = players.setdefault(pid, {"id": pid, "name": name, "best_by_song": {}, "rounds": 0})
        p["name"] = name  # nome exibido mais recente
        p["rounds"] += 1
        prev = p["best_by_song"].get(song_id)
        if prev is None or total > prev["total"]:
            p["best_by_song"][song_id] = {"songId": song_id, "title": r.get("title") or song_id, "total": total}

        s = songs.setdefault(song_id, {"songId": song_id, "title": r.get("title") or song_id, "artist": r.get("artist"), "best": None})
        if s["best"] is None or total > s["best"]["total"]:
            s["best"] = {"name": name, "total": total}

    out_players = []
    for p in players.values():
        bests = list(p["best_by_song"].values())
        top = max(bests, key=lambda b: b["total"])
        out_players.append(
            {
                "id": p["id"],
                "name": p["name"],
                "total": round(sum(b["total"] for b in bests)),
                "songs": len(bests),
                "rounds": p["rounds"],
                "best": top,
            }
        )
    out_players.sort(key=lambda p: (-p["total"], p["name"].lower()))
    out_songs = sorted(songs.values(), key=lambda s: s["title"].lower())
    return {"players": out_players, "songs": out_songs}


def archive_results(results_file: Path, archive_dir: Path) -> str | None:
    """Limpa o ranking movendo os resultados para o arquivo morto (dá para recuperar)."""
    with _lock:
        if not results_file.is_file():
            return None
        archive_dir.mkdir(parents=True, exist_ok=True)
        name = f"results-{datetime.now():%Y%m%d-%H%M%S}.jsonl"
        shutil.move(str(results_file), str(archive_dir / name))
        return name
