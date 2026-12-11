"""Letras sincronizadas: parser LRC e cliente da API pública do LRCLIB."""

from __future__ import annotations

import re
from dataclasses import dataclass

import httpx
from rapidfuzz import fuzz

from cantae.textmatch import normalize_words

LRCLIB_URL = "https://lrclib.net/api/search"
USER_AGENT = "Cantae/0.1 (karaoke local)"
_TIME = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


@dataclass(frozen=True)
class LrcResult:
    plain: str | None
    synced: str | None


def parse_lrc(text: str) -> list[tuple[float, str]]:
    """Converte LRC em pares (segundos, texto), ordenados. Ignora tags de metadados."""
    out: list[tuple[float, str]] = []
    for raw in text.splitlines():
        stamps = _TIME.findall(raw)
        if not stamps:
            continue
        lyric = _TIME.sub("", raw).strip()
        for mm, ss in stamps:
            out.append((round(int(mm) * 60 + float(ss), 3), lyric))
    out.sort(key=lambda p: p[0])
    return out


def lrc_to_text(text: str) -> str:
    return "\n".join(line for _, line in parse_lrc(text) if line)


def _similar(a: str, b: str | None, minimum: int) -> bool:
    if not b:
        return False
    na, nb = " ".join(normalize_words(a)), " ".join(normalize_words(b))
    return fuzz.token_set_ratio(na, nb) >= minimum and fuzz.ratio(na, nb) >= minimum - 30


def search_lrclib(artist: str | None, title: str, client: httpx.Client | None = None) -> LrcResult | None:
    """Busca a letra no LRCLIB, aceitando só resultados com título e artista compatíveis.

    Sem artista a busca é ambígua demais e não é feita. Qualquer falha retorna None.
    """
    if not artist:
        return None
    params = {"track_name": title, "artist_name": artist}
    own = client is None
    client = client or httpx.Client(timeout=10, headers={"User-Agent": USER_AGENT})
    try:
        r = client.get(LRCLIB_URL, params=params)
        r.raise_for_status()
        for item in r.json():
            if not (_similar(title, item.get("trackName"), 80) and _similar(artist, item.get("artistName"), 70)):
                continue
            plain, synced = item.get("plainLyrics"), item.get("syncedLyrics")
            if plain or synced:
                return LrcResult(plain=plain, synced=synced)
        return None
    except (httpx.HTTPError, ValueError, AttributeError):
        return None
    finally:
        if own:
            client.close()
