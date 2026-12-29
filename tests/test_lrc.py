import httpx
import pytest

from cantae.lrc import LyricsSiteDown, find_online, lrc_to_text, parse_lrc, timed_versions


def test_parse_lrc():
    text = "[ar:Artista]\n[00:12.30]Oi\n[00:15.00][00:20.00]Refrão\n[00:16.50]\n"
    assert parse_lrc(text) == [(12.3, "Oi"), (15.0, "Refrão"), (16.5, ""), (20.0, "Refrão")]


def test_lrc_to_text_skips_empty_lines():
    assert lrc_to_text("[00:01.00]A\n[00:02.00]\n[00:03.00]B") == "A\nB"


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_find_online_skips_entries_without_lyrics_and_unrelated_songs():
    def handler(request):
        assert request.url.path == "/api/search"
        return httpx.Response(200, json=[
            {"trackName": "Música", "artistName": "Artista", "plainLyrics": None, "syncedLyrics": None},
            {"trackName": "Outra Coisa", "artistName": "Artista", "plainLyrics": "X", "syncedLyrics": None},
            {"trackName": "Musica (Ao Vivo)", "artistName": "Artista", "plainLyrics": "A\nB", "syncedLyrics": "[00:01.00]A\n[00:02.00]B"},
        ])

    assert find_online("Artista", "Música", client=_client(handler)).text == "A\nB"


def test_find_online_rejects_unrelated_results():
    def handler(request):
        return httpx.Response(200, json=[
            {"trackName": "Mix Mix Mix", "artistName": "Kids Songs", "plainLyrics": "x", "syncedLyrics": None},
        ])

    assert find_online("Artista", "Mix", client=_client(handler)) is None
    assert find_online(None, "Mix", client=_client(handler)) is None


def test_find_online_empty_result_returns_none():
    assert find_online("Artista", "Música", client=_client(lambda r: httpx.Response(200, json=[]))) is None


# ---------- busca a partir do nome do vídeo ----------
CATALOG = [
    ("Tribalistas", "Velha Infância", 250),
    ("Carlinhos Brown - Marisa Monte - Arnaldo Antunes", "Tribalistas", 200),
    ("Skank", "Vamos Fugir", 200),
    ("Marisa Monte", "Ainda Bem", 220),
    ("Biquini Cavadão", "Timidez", 226),
    ("Marília Mendonça", "Graveto", 180),
    ("Roberto Carlos", "Amor", 100),
    ("Paula Fernandes", "Pássaro de Fogo", 230),
]


def _site(request):
    """Imita o LRCLIB: devolve as músicas que têm todas as palavras procuradas."""
    from cantae.textmatch import normalize_words as nz

    p = request.url.params
    wanted = nz(" ".join(p.get(k, "") for k in ("q", "artist_name", "track_name")))
    hits = [(a, t, d) for a, t, d in CATALOG if set(wanted) <= set(nz(f"{a} {t}"))]
    return httpx.Response(200, json=[
        {"artistName": a, "trackName": t, "duration": d, "plainLyrics": f"letra de {t}", "syncedLyrics": None} for a, t, d in hits
    ])


@pytest.mark.parametrize(
    "video, uploader, expected",
    [
        ("Velha Infância - Tribalistas", "Arnaldo Antunes", ("Tribalistas", "Velha Infância")),
        ("vamos fugir. Skank", "luana taina", ("Skank", "Vamos Fugir")),
        ('"Ainda Bem"  Marisa Monte - Clipe Oficial', "MARISAMONTE", ("Marisa Monte", "Ainda Bem")),
        ("Ainda Bem", "MARISAMONTE", ("Marisa Monte", "Ainda Bem")),
        ("BIQUINI CAVADÃO TIMIDEZ 1986 (Video Original )", "Fulano", ("Biquini Cavadão", "Timidez")),
        ("Marília Mendonça - Graveto (Todos Os Cantos - Ao Vivo)", "Marília Mendonça", ("Marília Mendonça", "Graveto")),
        ("Paula Fernandes - Passáro de Fogo - Clipe Oficial", "Universal Music", ("Paula Fernandes", "Pássaro de Fogo")),
    ],
)
def test_find_online_understands_messy_video_titles(video, uploader, expected):
    from cantae.prep.download import guess_artist_title

    artist, title = guess_artist_title(video, uploader)
    r = find_online(artist, title, video_title=video, uploader=uploader, client=_client(_site))
    assert (r.artist, r.title) == expected
    assert r.text == f"letra de {expected[1]}"


def test_find_online_rejects_another_song_by_the_same_artist():
    video = "Roberto Carlos - Como é Grande o Meu Amor por Você"
    assert find_online("Roberto Carlos", "Como é Grande o Meu Amor por Você", video_title=video, client=_client(_site)) is None


def test_find_online_prefers_the_recording_with_the_same_length():
    def handler(request):
        return httpx.Response(200, json=[
            {"artistName": "A", "trackName": "M", "duration": 400, "plainLyrics": None, "syncedLyrics": "[00:01.00]ao vivo"},
            {"artistName": "A", "trackName": "M", "duration": 201, "plainLyrics": None, "syncedLyrics": "[00:01.00]estudio"},
        ])

    assert find_online("A", "M", duration_s=200, client=_client(handler)).text == "estudio"


def test_find_online_tells_when_the_site_is_down():
    def handler(request):
        raise httpx.ConnectError("offline")

    with pytest.raises(LyricsSiteDown):
        find_online("Artista", "Música", client=_client(handler))


def test_find_online_prefers_the_text_most_entries_agree_on():
    def handler(request):
        def item(text, duration):
            return {"artistName": "A", "trackName": "M", "duration": duration, "plainLyrics": None, "syncedLyrics": f"[00:01.00]{text}"}

        return httpx.Response(200, json=[item("letra incompleta", 200), item("letra certa e completa", 201), item("Letra certa e completa!", 202)])

    assert find_online("A", "M", duration_s=200, client=_client(handler)).text == "letra certa e completa"


def test_find_online_warns_when_only_another_recording_exists():
    def handler(request):
        return httpx.Response(200, json=[{"artistName": "A", "trackName": "M", "duration": 894, "plainLyrics": "x", "syncedLyrics": None}])

    assert not find_online("A", "M", duration_s=456, client=_client(handler)).same_length
    assert find_online("A", "M", duration_s=890, client=_client(handler)).same_length


def test_timed_versions_only_brings_this_song_with_line_times():
    def handler(request):
        return httpx.Response(200, json=[
            {"trackName": "Música", "artistName": "Artista", "syncedLyrics": "[00:01.00]A\n[00:02.00]\n[00:03.00]B"},
            {"trackName": "Música", "artistName": "Artista", "syncedLyrics": None},
            {"trackName": "Outra", "artistName": "Artista", "syncedLyrics": "[00:01.00]X"},
        ])

    assert timed_versions("Artista", "Música", client=_client(handler)) == [[(1.0, "A"), (3.0, "B")]]
    assert timed_versions(None, "Música", client=_client(handler)) == []


def test_timed_versions_is_empty_when_the_site_is_down():
    assert timed_versions("Artista", "Música", client=_client(lambda request: httpx.Response(503))) == []
