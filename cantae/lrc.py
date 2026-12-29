"""Letras sincronizadas: parser LRC e cliente da API pública do LRCLIB."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

import httpx
from rapidfuzz import fuzz

from cantae.textmatch import normalize_words

LRCLIB_URL = "https://lrclib.net/api/search"
USER_AGENT = "Cantae/0.1 (karaoke local)"
_TIME = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")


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


class LyricsSiteDown(Exception):
    """O site de letras não respondeu (sem internet ou fora do ar)."""


@dataclass(frozen=True)
class OnlineLyrics:
    text: str
    artist: str
    title: str
    same_length: bool = True  # False: a letra é de uma gravação com outra duração (pode ter partes a mais ou a menos)


def _query(client: httpx.Client, params: dict) -> list[dict]:
    """Consulta o LRCLIB, tentando de novo uma vez: ele às vezes demora ou recusa por um instante."""
    for attempt in range(2):
        try:
            r = client.get(LRCLIB_URL, params=params)
            r.raise_for_status()
            data = r.json()
            return [i for i in data if isinstance(i, dict)] if isinstance(data, list) else []
        except (httpx.HTTPError, ValueError) as exc:
            if attempt:
                raise LyricsSiteDown(str(exc)) from exc
    return []


def _new_client() -> httpx.Client:
    return httpx.Client(timeout=10, headers={"User-Agent": USER_AGENT})


def _exact(item: dict, artist: str, title: str) -> bool:
    return _similar(title, item.get("trackName"), 80) and _similar(artist, item.get("artistName"), 70)


def timed_versions(artist: str | None, title: str, client: httpx.Client | None = None) -> list[list[tuple[float, str]]]:
    """Os cadastros desta música que trazem o tempo de cada linha (vazio se não há ou se o site não respondeu)."""
    if not artist or not title:
        return []
    own = client is None
    client = client or _new_client()
    try:
        found = [i for i in _query(client, {"track_name": title, "artist_name": artist}) if _exact(i, artist, title)]
    except LyricsSiteDown:
        return []
    finally:
        if own:
            client.close()
    versions = [[p for p in parse_lrc(i.get("syncedLyrics") or "") if p[1]] for i in found]
    return [v for v in versions if v]


# ---------- busca a partir do nome do vídeo ----------
_BRACKETS = re.compile(r"[\(\[][^\)\]]*[\)\]]")
_FEAT = re.compile(r"\b(ft|feat|part)\b\.?.*$", re.IGNORECASE)
_JUNK = re.compile(
    r"\b(v[ií]deo ?clipe|clipe|v[ií]deo|[aá]udio|official|oficial|original|lyrics?|letras?|completa|legendado|"
    r"remaster(?:ed|izado)?|ao vivo|live|hd|hq|4k|karaok[eê]|playback|(?:19|20)\d\d)\b",
    re.IGNORECASE,
)
_SEPARATOR = re.compile(r"\s+[-–—|•]+\s+")
_LINKING = {"e", "and", "the", "feat", "ft", "part"}  # palavras que somem ou mudam entre um cadastro e outro
_LENGTH_SLACK_S = 15
_EXTRA_WORDS = 1  # palavras do nome do vídeo que podem sobrar sem explicação


def clean_title(text: str) -> str:
    """Tira do nome do vídeo o que não é música nem artista: parênteses, "Clipe Oficial", ano, participação…"""
    text = _JUNK.sub(" ", _FEAT.sub(" ", _BRACKETS.sub(" ", text)))
    text = re.sub(r"[\"“”]", " ", text)
    return re.sub(r"\s+", " ", text).strip(" -–—|•.,")


def _words(text: str) -> set[str]:
    return set(normalize_words(text)) - _LINKING


def _matches_video(item: dict, video: str, uploader: str) -> bool:
    """O artista e a música do resultado precisam estar no nome do vídeo, e explicar quase tudo dele."""
    artist, track = _words(item.get("artistName") or ""), _words(clean_title(item.get("trackName") or ""))
    if not artist or not track:
        return False
    video_words = _words(video)
    known = video_words | _words(uploader)
    glued = "".join(normalize_words(uploader))  # canais escrevem tudo junto: MARISAMONTE
    if not track <= video_words:
        return False
    if not (artist <= known or "".join(normalize_words(item["artistName"])) in glued):
        return False
    return len(video_words - artist - track) <= _EXTRA_WORDS


def _text(item: dict) -> str:
    text = lrc_to_text(item["syncedLyrics"]) if item.get("syncedLyrics") else ""
    return text or (item.get("plainLyrics") or "").strip()


def _best(items: list[dict], duration_s: float | None) -> OnlineLyrics | None:
    """Entre os cadastros da mesma música, prefere: duração parecida, letra sincronizada (costuma vir
    completa, sem "2x") e, por fim, o texto em que mais cadastros concordam."""
    options = [(i, _text(i)) for i in items]
    options = [(i, t) for i, t in options if t]
    if not options:
        return None

    def off(item: dict) -> float:
        d = item.get("duration")
        return abs(d - duration_s) if duration_s and isinstance(d, (int, float)) else 0

    votes = Counter(" ".join(normalize_words(t)) for i, t in options if off(i) <= _LENGTH_SLACK_S)
    item, text = min(
        options,
        key=lambda o: (off(o[0]) > _LENGTH_SLACK_S, not o[0].get("syncedLyrics"), -votes[" ".join(normalize_words(o[1]))], off(o[0])),
    )
    title = _BRACKETS.sub("", item["trackName"]).strip() or item["trackName"]
    return OnlineLyrics(text=text, artist=item["artistName"], title=title, same_length=off(item) <= _LENGTH_SLACK_S)


def same_names(artist: str | None, title: str, found: OnlineLyrics) -> bool:
    return bool(artist) and _exact({"artistName": found.artist, "trackName": found.title}, artist, title)


def find_online(
    artist: str | None,
    title: str,
    video_title: str | None = None,
    uploader: str | None = None,
    duration_s: float | None = None,
    client: httpx.Client | None = None,
) -> OnlineLyrics | None:
    """Procura a letra pronta, primeiro com os nomes dados e depois com o que dá para entender do nome do vídeo.

    Retorna None se a letra não está no site e levanta LyricsSiteDown se ele não respondeu.
    """
    video = clean_title(video_title or f"{artist or ''} - {title}")
    uploader = uploader or artist or ""
    parts = [p for p in (clean_title(p) for p in _SEPARATOR.split(video)) if p][:3]
    pairs = [(artist, title), (artist, clean_title(title))]
    pairs += [(a, t) for i, a in enumerate(parts) for j, t in enumerate(parts) if i != j]
    if len(parts) == 1:  # o canal só vale como artista quando o nome do vídeo não traz os dois
        pairs.append((uploader, parts[0]))

    own = client is None
    client = client or _new_client()
    try:
        tried: set[tuple] = set()
        for a, t in pairs:
            names = (" ".join(normalize_words(a or "")), " ".join(normalize_words(t or "")))
            if not all(names) or names in tried:
                continue
            tried.add(names)
            found = [i for i in _query(client, {"track_name": t, "artist_name": a}) if _exact(i, a, t)]
            if best := _best(found, duration_s):
                return best
        everything = " ".join(parts)
        for q in dict.fromkeys((everything, f"{everything} {uploader}".strip())):
            if q and (best := _best([i for i in _query(client, {"q": q}) if _matches_video(i, everything, uploader)], duration_s)):
                return best
        if len(parts) == 1:  # canal com o nome todo junto: procura só pela música e confere o artista
            found = [i for i in _query(client, {"track_name": parts[0]}) if _matches_video(i, everything, uploader)]
            return _best(found, duration_s)
        return None
    finally:
        if own:
            client.close()
