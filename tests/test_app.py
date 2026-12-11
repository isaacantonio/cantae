from fastapi.testclient import TestClient

from cantae.app import create_app


def test_config_endpoint(settings):
    client = TestClient(create_app(settings))
    body = client.get("/api/config").json()
    assert body["timingPoints"] == 700
    assert body["pitchPoints"] == 300
    assert body["wordsBonusPoints"] == 300


def test_serves_web_index(settings):
    client = TestClient(create_app(settings))
    r = client.get("/")
    assert r.status_code == 200
    assert "Cantaê!" in r.text
