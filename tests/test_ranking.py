import json

from fastapi.testclient import TestClient

from cantae.ranking import PlayerBook, archive_results, compute_ranking, player_id
from tests.test_app import create_test_app


def row(name, song, total, title=None):
    return {"name": name, "playerId": player_id(name), "songId": song, "title": title or song, "artist": "X", "total": total}


def test_player_id_ignores_case_accents_and_spaces():
    assert player_id("  João  Pedro ") == player_id("joao pedro") == "joao pedro"


def test_player_book_upsert_keeps_latest_display_name(tmp_path):
    book = PlayerBook(tmp_path / "players.json")
    assert book.upsert("joão")["id"] == "joao"
    book.upsert("João")
    assert book.list() == [{"id": "joao", "name": "João"}]
    assert PlayerBook(tmp_path / "players.json").list() == [{"id": "joao", "name": "João"}]


def test_ranking_sums_best_score_per_song():
    rows = [
        row("Ana", "s1", 500),
        row("ana", "s1", 700),  # mesma música: vale a melhor (700)
        row("Ana", "s2", 300),
        row("Bia", "s1", 900),
    ]
    r = compute_ranking(rows)
    assert [(p["name"], p["total"], p["songs"], p["rounds"]) for p in r["players"]] == [
        ("Ana", 1000, 2, 3),
        ("Bia", 900, 1, 1),
    ]
    s1 = next(s for s in r["songs"] if s["songId"] == "s1")
    assert s1["best"] == {"name": "Bia", "total": 900}


def test_ranking_ignores_rows_without_score():
    assert compute_ranking([{"name": "x"}, row("Ana", "s1", 10)])["players"][0]["total"] == 10


def test_archive_results_moves_file(tmp_path):
    f = tmp_path / "results.jsonl"
    assert archive_results(f, tmp_path / "archive") is None
    f.write_text('{"a":1}\n', encoding="utf-8")
    name = archive_results(f, tmp_path / "archive")
    assert not f.exists()
    assert (tmp_path / "archive" / name).read_text(encoding="utf-8") == '{"a":1}\n'


def test_api_results_ranking_and_clear(settings):
    client = TestClient(create_test_app(settings))
    r1 = client.post("/api/results", json={"name": "Ana", "songId": "s1", "title": "S1", "total": 800}).json()
    assert r1["player"] == {"id": "ana", "name": "Ana", "total": 800, "position": 1}
    r2 = client.post("/api/results", json={"name": "Bia", "songId": "s1", "title": "S1", "total": 900}).json()
    assert r2["player"]["position"] == 1
    assert [p["id"] for p in client.get("/api/players").json()] == ["ana", "bia"]
    rank = client.get("/api/ranking").json()
    assert [p["name"] for p in rank["players"]] == ["Bia", "Ana"]

    assert client.post("/api/ranking/clear").json()["archived"]
    assert client.get("/api/ranking").json()["players"] == []
    assert len(client.get("/api/players").json()) == 2  # jogadores continuam


def test_api_results_rejects_missing_name(settings):
    client = TestClient(create_test_app(settings))
    assert client.post("/api/results", json={"songId": "s1", "total": 1}).status_code == 400


def test_old_word_bonus_no_longer_counts():
    # Notas de quando a letra valia bônus (escala de 1300) entram na escala atual, de 1000.
    rows = [{**row("Ana", "s1", 1000), "wordsBonus": 250}, row("Bia", "s1", 800), {**row("Caio", "s1", 500), "wordsBonus": None}]
    r = compute_ranking(rows)
    assert [(p["name"], p["total"]) for p in r["players"]] == [("Bia", 800), ("Ana", 750), ("Caio", 500)]
    assert r["songs"][0]["best"] == {"name": "Bia", "total": 800}
