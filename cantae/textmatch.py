"""Comparação entre a letra esperada e o que foi transcrito."""

from __future__ import annotations

import re
import unicodedata

from rapidfuzz import fuzz

MIN_SIMILARITY = 80
LOOKAHEAD = 3
_WORD = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)*")


def normalize_words(text: str) -> list[str]:
    ascii_text = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode("ascii")
    return _WORD.findall(ascii_text)


def match_ratio(expected: list[str], heard: list[str]) -> float:
    """Fração das palavras esperadas encontradas, em ordem, no que foi ouvido."""
    if not expected or not heard:
        return 0.0
    hits, j = 0, 0
    for word in expected:
        for k in range(j, min(j + LOOKAHEAD, len(heard))):
            if fuzz.ratio(word, heard[k]) >= MIN_SIMILARITY:
                hits += 1
                j = k + 1
                break
    return hits / len(expected)
