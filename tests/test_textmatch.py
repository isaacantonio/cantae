import json

from cantae.results import append_result
from cantae.textmatch import match_ratio, normalize_words


def test_normalize_words():
    assert normalize_words("Ó, Noite FELIZ!") == ["o", "noite", "feliz"]
    assert normalize_words("  ") == []


def test_match_ratio_tolerates_spelling():
    assert match_ratio(["noite", "feliz"], ["noiti", "feliz"]) == 1.0


def test_match_ratio_partial_and_order():
    assert match_ratio(["a", "noite", "feliz", "chegou"], ["noite", "chegou"]) == 0.5


def test_match_ratio_empty():
    assert match_ratio(["a"], []) == 0.0
    assert match_ratio([], ["a"]) == 0.0


def test_match_ratio_wrong_words():
    assert match_ratio(["noite", "feliz"], ["batata", "frita"]) == 0.0


def test_append_result(tmp_path):
    path = tmp_path / "r.jsonl"
    append_result(path, {"name": "Ana", "total": 900})
    append_result(path, {"name": "Bia", "total": 800})
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [r["name"] for r in rows] == ["Ana", "Bia"]
    assert "timestamp" in rows[0]
