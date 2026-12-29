import json

from cantae.results import append_result
from cantae.textmatch import normalize_words


def test_normalize_words():
    assert normalize_words("Ó, Noite FELIZ!") == ["o", "noite", "feliz"]
    assert normalize_words("  ") == []


def test_append_result(tmp_path):
    path = tmp_path / "r.jsonl"
    append_result(path, {"name": "Ana", "total": 900})
    append_result(path, {"name": "Bia", "total": 800})
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [r["name"] for r in rows] == ["Ana", "Bia"]
    assert "timestamp" in rows[0]
