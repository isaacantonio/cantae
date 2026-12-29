"""Aquisição de áudio: link do YouTube (yt-dlp) ou arquivo local, convertido para WAV."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

_NOISE = re.compile(
    r"\s*[\(\[][^\)\]]*(official|oficial|video|vídeo|clipe|lyric|letra|audio|áudio|hd|4k|visualizer|karaok)[^\)\]]*[\)\]]",
    re.IGNORECASE,
)
_UPLOADER_SUFFIX = re.compile(r"\s*(- Topic|VEVO|Oficial|Official)$", re.IGNORECASE)


@dataclass
class Fetched:
    wav: Path
    title: str
    artist: str | None
    thumbnail: Path | None
    duration_s: float
    video_title: str | None = None  # como está no YouTube, para procurar a letra
    uploader: str | None = None


def guess_artist_title(video_title: str, uploader: str | None) -> tuple[str | None, str]:
    title = _NOISE.sub("", video_title).strip()
    if " - " in title:
        artist, song = title.split(" - ", 1)
        return artist.strip(), song.strip()
    artist = _UPLOADER_SUFFIX.sub("", uploader).strip() if uploader else None
    return artist or None, title


def ffmpeg_exe() -> str:
    env = os.environ.get("CANTAE_FFMPEG")
    if env:
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    winget = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet"
    if (winget / "Links" / "ffmpeg.exe").is_file():
        return str(winget / "Links" / "ffmpeg.exe")
    for exe in sorted((winget / "Packages").glob("*FFmpeg*/*/bin/ffmpeg.exe"), reverse=True):
        return str(exe)
    raise RuntimeError("ffmpeg não encontrado. Instale o ffmpeg e coloque-o no PATH.")


def ensure_ffmpeg_on_path() -> None:
    """Garante que bibliotecas que chamam `ffmpeg`/`ffprobe` pelo nome o encontrem."""
    folder = str(Path(ffmpeg_exe()).parent)
    paths = os.environ.get("PATH", "").split(os.pathsep)
    if folder not in paths:
        os.environ["PATH"] = os.pathsep.join([folder, *paths])


def to_wav(src: Path, dst: Path) -> Path:
    subprocess.run(
        [ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(src), "-ac", "2", "-ar", "44100", "-sample_fmt", "s16", str(dst)],
        check=True,
        capture_output=True,
    )
    return dst


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / w.getframerate()


def is_url(source: str) -> bool:
    return source.startswith(("http://", "https://"))


def fetch_audio(source: str, workdir: Path) -> Fetched:
    workdir.mkdir(parents=True, exist_ok=True)
    thumbnail = video_title = uploader = None
    if is_url(source):
        from yt_dlp import YoutubeDL

        opts = {
            "format": "bestaudio/best",
            "outtmpl": str(workdir / "orig.%(ext)s"),
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "writethumbnail": True,
            "ffmpeg_location": ffmpeg_exe(),
        }
        try:
            with YoutubeDL(opts) as ydl:
                info = ydl.extract_info(source, download=True)
                original = Path(ydl.prepare_filename(info))
        except Exception as exc:  # yt-dlp lança vários tipos
            raise RuntimeError(f"Não foi possível baixar o link: {exc}") from exc
        video_title, uploader = info.get("title"), info.get("uploader")
        artist = info.get("artist") or info.get("creator")
        title = info.get("track")
        if not title:
            artist, title = guess_artist_title(info.get("title") or "Sem título", info.get("uploader"))
        for img in workdir.glob("orig.*"):
            if img.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}:
                thumbnail = workdir / "capa.jpg"
                subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(img), str(thumbnail)], check=False, capture_output=True)
                if not thumbnail.is_file():
                    thumbnail = None
                break
    else:
        original = Path(source)
        if not original.is_file():
            raise RuntimeError(f"Arquivo não encontrado: {source}")
        artist, title = guess_artist_title(original.stem, None)
        video_title = original.stem

    wav = to_wav(original, workdir / "audio.wav")
    duration = wav_duration(wav)
    check_duration(duration)
    return Fetched(
        wav=wav, title=title, artist=artist, thumbnail=thumbnail, duration_s=duration, video_title=video_title, uploader=uploader
    )


MAX_DURATION_S = 15 * 60


def check_duration(seconds: float) -> None:
    """Evita horas de processamento com um link errado (show inteiro, coletânea, live)."""
    if seconds > MAX_DURATION_S:
        minutes = round(seconds / 60)
        raise RuntimeError(f"Áudio com {minutes} min: o limite é 15 min por música. Use o link de uma música só.")
