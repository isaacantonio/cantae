import json

from cantae.library import Line, Melody, Song, Word, list_songs, load_song, save_song, slugify


def make_song(id_="artista-musica"):
    return Song(
        id=id_,
        title="Música",
        artist="Artista",
        language="pt",
        duration_s=10.0,
        source="arquivo.mp3",
        lines=[Line(start=1, end=2, text="oi mundo", words=[Word(text="oi", start=1, end=1.5), Word(text="mundo", start=1.5, end=2)])],
        melody=Melody(hop_s=0.01, hz=[0.0, 220.0]),
    )


def test_song_roundtrip_camel_case(settings):
    save_song(make_song(), settings.library_dir)
    raw = json.loads((settings.library_dir / "artista-musica" / "song.json").read_text(encoding="utf-8"))
    assert raw["durationS"] == 10.0
    assert raw["syncOffsetMs"] == 0
    assert raw["melody"]["hopS"] == 0.01
    assert load_song(settings.library_dir, "artista-musica") == make_song()


def test_list_songs_ignores_folders_without_json(settings):
    save_song(make_song(), settings.library_dir)
    (settings.library_dir / "vazia").mkdir()
    songs = list_songs(settings.library_dir)
    assert [s["id"] for s in songs] == ["artista-musica"]
    assert songs[0]["hasCover"] is False


def test_slugify():
    assert slugify("Zé Ramalho", "Avôhai!") == "ze-ramalho-avohai"
    assert slugify(None, "Só Título") == "so-titulo"
