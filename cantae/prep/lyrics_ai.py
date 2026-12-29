"""Transcrição (faster-whisper) e alinhamento palavra a palavra (stable-ts)."""

from __future__ import annotations

import functools
import threading
from pathlib import Path

from cantae.library import Line, Word
from cantae.prep.ai import torch_device, whisper_model_name
from cantae.prep.timing import tidy_lines

_lock = threading.Lock()


@functools.cache
def _faster_whisper():
    device = torch_device()
    from faster_whisper import WhisperModel

    return WhisperModel(whisper_model_name(), device=device, compute_type="float16" if device == "cuda" else "int8")


@functools.cache
def _stable_ts():
    device = torch_device()
    import stable_whisper

    return stable_whisper.load_model(whisper_model_name(), device=device)


# Canto engana a detecção de idioma num trecho só: decide pela maioria de vários trechos.
LANGUAGE_VOTE = {"language_detection_segments": 6, "language_detection_threshold": 0.9}


def transcribe_text(audio: Path, language: str | None = None) -> tuple[str, str]:
    """Transcreve sem dicas de letra. Retorna (idioma, texto com uma linha por segmento)."""
    with _lock:
        segments, info = _faster_whisper().transcribe(
            str(audio), language=language, beam_size=5, condition_on_previous_text=False, **LANGUAGE_VOTE
        )
        text = "\n".join(s.text.strip() for s in segments if s.text.strip())
    return info.language, text


def detect_language(audio: Path) -> str:
    with _lock:
        _segments, info = _faster_whisper().transcribe(str(audio), **LANGUAGE_VOTE)
    return info.language


def align(vocals: Path, lines: list[str], language: str) -> list[Line]:
    """Alinha a letra confirmada à voz isolada, mantendo uma linha por linha de texto."""
    with _lock:
        result = _stable_ts().align(str(vocals), "\n".join(lines), language=language, original_split=True)
    segments = [s for s in result.segments if s.words]
    out: list[Line] = []
    for i, seg in enumerate(segments):
        words = [Word(text=w.word.strip(), start=round(w.start, 3), end=round(w.end, 3)) for w in seg.words if w.word.strip()]
        if not words:
            continue
        text = lines[i] if len(segments) == len(lines) else seg.text.strip()
        out.append(Line(start=words[0].start, end=words[-1].end, text=text, words=words))
    return tidy_lines(out)


def line_aligner(vocals: Path, language: str):
    """Devolve uma função que alinha só algumas linhas, dentro de um trecho da voz (para refazer linhas perdidas)."""
    import whisper

    rate = whisper.audio.SAMPLE_RATE
    audio = whisper.load_audio(str(vocals), rate)

    def realign(lo: float, hi: float, texts: list[str]) -> list[Line] | None:
        piece = audio[int(lo * rate) : int(hi * rate)]
        if len(piece) < rate * 0.3:
            return None
        try:
            with _lock:
                result = _stable_ts().align(piece, "\n".join(texts), language=language, original_split=True, verbose=None)
        except Exception:  # trecho sem fala reconhecível: quem chamou usa o tempo esperado
            return None
        out = []
        for segment in result.segments if result else []:
            words = [Word(text=w.word.strip(), start=round(lo + w.start, 3), end=round(lo + w.end, 3)) for w in segment.words if w.word.strip()]
            if words:
                out.append(Line(start=words[0].start, end=words[-1].end, text=" ".join(w.text for w in words), words=words))
        if len(out) != len(texts):
            return None
        return tidy_lines([l.model_copy(update={"text": t}) for l, t in zip(out, texts)])

    return realign
