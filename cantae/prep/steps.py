"""Implementação real das etapas de preparação (usa os modelos de IA)."""

from __future__ import annotations

from pathlib import Path

from cantae.library import Line, Melody
from cantae.lrc import lrc_to_text, search_lrclib
from cantae.prep.download import Fetched, fetch_audio


class RealSteps:
    def fetch(self, source: str, workdir: Path) -> Fetched:
        return fetch_audio(source, workdir)

    def separate(self, wav: Path, outdir: Path) -> tuple[Path, Path]:
        from cantae.prep.separate import separate

        return separate(wav, outdir)

    def find_lyrics(self, artist: str | None, title: str, vocals: Path) -> str | None:
        found = search_lrclib(artist, title)
        if found:
            if found.synced:
                return lrc_to_text(found.synced)
            return found.plain
        from cantae.prep.lyrics_ai import transcribe_text

        _lang, text = transcribe_text(vocals)
        return text or None

    def language(self, vocals: Path) -> str:
        from cantae.prep.lyrics_ai import detect_language

        return detect_language(vocals)

    def align(self, vocals: Path, lines: list[str], language: str) -> list[Line]:
        from cantae.prep.lyrics_ai import align

        return align(vocals, lines, language)

    def melody(self, vocals: Path) -> Melody:
        from cantae.prep.melody import extract_melody

        return extract_melody(vocals)

    def refine(self, vocals: Path, lines: list[Line], melody: Melody) -> list[Line]:
        from cantae.prep.onsets import refine_from_files

        return refine_from_files(lines, vocals, melody)[0]
