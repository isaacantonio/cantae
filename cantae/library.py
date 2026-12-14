"""Biblioteca de músicas: modelo do song.json e persistência em pastas."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

SONG_FILE = "song.json"
INSTRUMENTAL_FILE = "instrumental.wav"
VOCALS_FILE = "voz.wav"
COVER_FILE = "capa.jpg"


class _Model(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Word(_Model):
    text: str
    start: float
    end: float


class Line(_Model):
    start: float
    end: float
    text: str
    words: list[Word]


class Melody(_Model):
    hop_s: float
    hz: list[float]


class Song(_Model):
    id: str
    title: str
    artist: str | None = None
    language: str
    duration_s: float
    sync_offset_ms: int = 0
    short_end_line: int | None = None  # versão curta escolhida à mão (None = automática)
    source: str
    lines: list[Line]
    melody: Melody


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def slugify(artist: str | None, title: str) -> str:
    raw = f"{artist or ''} {title}".lower()
    return re.sub(r"[^a-z0-9]+", "-", _ascii(raw)).strip("-") or "musica"


def song_dir(library_dir: Path, song_id: str) -> Path:
    return library_dir / song_id


def save_song(song: Song, library_dir: Path) -> Path:
    d = song_dir(library_dir, song.id)
    d.mkdir(parents=True, exist_ok=True)
    (d / SONG_FILE).write_text(song.model_dump_json(by_alias=True, indent=1), encoding="utf-8")
    return d


def load_song(library_dir: Path, song_id: str) -> Song:
    path = song_dir(library_dir, song_id) / SONG_FILE
    return Song.model_validate_json(path.read_text(encoding="utf-8"))


def list_songs(library_dir: Path) -> list[dict]:
    songs = []
    if not library_dir.exists():
        return songs
    for d in sorted(library_dir.iterdir()):
        if not (d / SONG_FILE).is_file():
            continue
        from cantae.short import short_version

        s = load_song(library_dir, d.name)
        short = short_version(s.lines, s.short_end_line)
        songs.append(
            {
                "id": s.id,
                "title": s.title,
                "artist": s.artist,
                "durationS": s.duration_s,
                "hasCover": (d / COVER_FILE).is_file(),
                "shortS": short["endS"] if short else None,
            }
        )
    return songs
