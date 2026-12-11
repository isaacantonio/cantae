import httpx

from cantae.lrc import LrcResult, lrc_to_text, parse_lrc, search_lrclib


def test_parse_lrc():
    text = "[ar:Artista]\n[00:12.30]Oi\n[00:15.00][00:20.00]Refrão\n[00:16.50]\n"
    assert parse_lrc(text) == [(12.3, "Oi"), (15.0, "Refrão"), (16.5, ""), (20.0, "Refrão")]


def test_lrc_to_text_skips_empty_lines():
    assert lrc_to_text("[00:01.00]A\n[00:02.00]\n[00:03.00]B") == "A\nB"


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_search_lrclib_returns_first_with_lyrics():
    def handler(request):
        assert request.url.path == "/api/search"
        assert request.url.params["artist_name"] == "Artista"
        return httpx.Response(200, json=[
            {"plainLyrics": None, "syncedLyrics": None},
            {"plainLyrics": "A\nB", "syncedLyrics": "[00:01.00]A\n[00:02.00]B"},
        ])

    r = search_lrclib("Artista", "Música", client=_client(handler))
    assert r == LrcResult(plain="A\nB", synced="[00:01.00]A\n[00:02.00]B")


def test_search_lrclib_network_error_returns_none():
    def handler(request):
        raise httpx.ConnectError("offline")

    assert search_lrclib("Artista", "Música", client=_client(handler)) is None


def test_search_lrclib_empty_result_returns_none():
    assert search_lrclib(None, "Música", client=_client(lambda r: httpx.Response(200, json=[]))) is None
