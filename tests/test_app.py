from fastapi.testclient import TestClient

from cantae.app import create_app
from cantae.prep.jobs import JobQueue
from tests.test_jobs import FakeSteps


def create_test_app(settings):
    jobs = JobQueue(settings.library_dir, settings.temp_dir / "prep", FakeSteps(), autostart=False)
    return create_app(settings, jobs=jobs)


def test_config_endpoint(settings):
    client = TestClient(create_test_app(settings))
    body = client.get("/api/config").json()
    assert body["timingPoints"] == 700
    assert body["pitchPoints"] == 300
    assert body["timingPoints"] + body["pitchPoints"] == 1000
    assert "wordsBonusPoints" not in body
    assert body["shortMaxPoints"] == 500


def test_serves_web_index(settings):
    client = TestClient(create_test_app(settings))
    r = client.get("/")
    assert r.status_code == 200
    assert "Cantaê!" in r.text


def test_web_files_are_revalidated(settings):
    """Sem isso o Chrome guarda JS/CSS antigos e mistura versões depois de uma atualização."""
    client = TestClient(create_test_app(settings))
    for path in ("/", "/js/game.js", "/css/style.css"):
        assert client.get(path).headers["cache-control"] == "no-cache", path
