"""Implementação real das etapas de preparação (usa os modelos de IA)."""

from __future__ import annotations

from pathlib import Path

from cantae.library import Line, Melody
from cantae.lrc import LyricsSiteDown, OnlineLyrics, find_online, same_names, timed_versions
from cantae.prep.download import Fetched, fetch_audio
from cantae.prep.jobs import Suggestion

OTHER_LENGTH = "A letra é de uma gravação com outra duração: confira se há partes a mais ou a menos"


class RealSteps:
    def fetch(self, source: str, workdir: Path) -> Fetched:
        return fetch_audio(source, workdir)

    def separate(self, wav: Path, outdir: Path) -> tuple[Path, Path]:
        from cantae.prep.separate import separate

        return separate(wav, outdir)

    def find_lyrics(self, fetched: Fetched, vocals: Path) -> Suggestion | None:
        note = ""
        try:
            found = find_online(
                fetched.artist, fetched.title, video_title=fetched.video_title, uploader=fetched.uploader, duration_s=fetched.duration_s
            )
            if found:
                keep = same_names(fetched.artist, fetched.title, found)  # o nome do vídeo já estava certo
                return self._online(found, artist=None if keep else found.artist, title=None if keep else found.title)
        except LyricsSiteDown:
            note = "O site de letras não respondeu, então a IA escreveu de ouvido: use “Buscar letra de novo”"
        from cantae.prep.lyrics_ai import transcribe_text

        _lang, text = transcribe_text(vocals)
        return Suggestion(text, "ai", note=note) if text else None

    def search_online(self, artist: str, title: str, duration_s: float) -> Suggestion | None:
        found = find_online(artist, title, duration_s=duration_s)
        return self._online(found) if found else None

    @staticmethod
    def _online(found: OnlineLyrics, artist: str | None = None, title: str | None = None) -> Suggestion:
        return Suggestion(found.text, "online", artist=artist, title=title, note="" if found.same_length else OTHER_LENGTH)

    def language(self, vocals: Path) -> str:
        from cantae.prep.lyrics_ai import detect_language

        return detect_language(vocals)

    def align(self, vocals: Path, lines: list[str], language: str) -> list[Line]:
        from cantae.prep.lyrics_ai import align

        return align(vocals, lines, language)

    def fix_lost(self, vocals: Path, lines: list[Line], language: str, artist: str | None, title: str) -> tuple[list[Line], bool]:
        """Refaz linhas que o alinhador perdeu, com a ajuda dos tempos do site. O segundo valor diz se
        ainda sobraram tantas linhas estranhas que vale a pessoa conferir."""
        from cantae.prep.guide import Voice, best_fit, correct, needs_check
        from cantae.prep.lyrics_ai import line_aligner
        from cantae.prep.onsets import voice_level

        voice = Voice(voice_level(vocals))
        fit = best_fit(lines, timed_versions(artist, title), voice)
        confirmed = fit is not None and fit.trusted
        if confirmed:
            lines, _ = correct(lines, fit, voice, line_aligner(vocals, language))
        return lines, needs_check(lines, voice, confirmed)

    def melody(self, vocals: Path) -> Melody:
        from cantae.prep.melody import extract_melody

        return extract_melody(vocals)

    def refine(self, vocals: Path, lines: list[Line], melody: Melody) -> list[Line]:
        from cantae.prep.onsets import refine_from_files

        return refine_from_files(lines, vocals, melody)[0]
