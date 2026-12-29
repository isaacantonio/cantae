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
