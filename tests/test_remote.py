from fastapi.testclient import TestClient

from cantae.app import create_app
from cantae.prep.jobs import JobQueue
from tests.test_api import FakeVerifier
from tests.test_jobs import FakeSteps

PHONE = ("192.168.0.50", 50000)


def make_app(settings, lan=True):
    jobs = JobQueue(settings.library_dir, settings.temp_dir / "prep", FakeSteps(), autostart=False)
    return create_app(settings, jobs=jobs, verifier=FakeVerifier(), lan=lan)


def test_pair_returns_qr_and_token(settings):
    app = make_app(settings)
    local = TestClient(app)
    r = local.post("/api/remote/pair").json()
    assert r["lan"] is True
    assert r["token"] and r["url"].endswith(f"/remote.html#t={r['token']}")
    assert r["qrSvg"].startswith("<svg")


def test_phone_sends_command_and_notebook_receives(settings):
    app = make_app(settings)
    local, phone = TestClient(app), TestClient(app, client=PHONE)
    token = local.post("/api/remote/pair").json()["token"]
    cmd = {"token": token, "type": "start", "singer": "Ana", "songId": "x", "practice": False}
    assert phone.post("/api/remote/command", json=cmd).status_code == 200
    got = local.get("/api/remote/commands").json()
    assert got == [{"type": "start", "singer": "Ana", "songId": "x", "practice": False, "short": False}]
    assert local.get("/api/remote/commands").json() == []


def test_switching_phone_revokes_old_token(settings):
    app = make_app(settings)
    local, phone = TestClient(app), TestClient(app, client=PHONE)
    old = local.post("/api/remote/pair").json()["token"]
    new = local.post("/api/remote/pair").json()["token"]
    assert phone.post("/api/remote/command", json={"token": old, "type": "pause"}).status_code == 403
    assert phone.post("/api/remote/command", json={"token": new, "type": "pause"}).status_code == 200
    assert phone.get(f"/api/remote/status?token={old}").status_code == 403


def test_status_roundtrip(settings):
    app = make_app(settings)
    local, phone = TestClient(app), TestClient(app, client=PHONE)
    token = local.post("/api/remote/pair").json()["token"]
    local.post("/api/remote/status", json={"screen": "stage", "singer": "Ana", "score": 10})
    assert phone.get(f"/api/remote/status?token={token}").json()["singer"] == "Ana"


def test_phone_cannot_reach_admin_routes(settings):
    app = make_app(settings)
    phone = TestClient(app, client=PHONE)
    assert phone.get("/remote.html").status_code == 200
    assert phone.get("/api/songs").status_code == 200
    assert phone.get("/api/ranking").status_code == 200
    for method, path in [
        ("post", "/api/remote/pair"),
        ("get", "/api/remote/commands"),
        ("post", "/api/ranking/clear"),
        ("get", "/prep.html"),
        ("get", "/api/prep/jobs"),
        ("delete", "/api/songs/x"),
        ("get", "/library/x/voz.wav"),
    ]:
        assert getattr(phone, method)(path).status_code == 403, path


def test_phone_root_redirects_to_remote(settings):
    phone = TestClient(make_app(settings), client=PHONE)
    r = phone.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/remote.html"


def test_pair_without_lan_explains(settings):
    r = TestClient(make_app(settings, lan=False)).post("/api/remote/pair").json()
    assert r["lan"] is False


def test_reopening_qr_keeps_the_same_phone(settings):
    app = make_app(settings)
    local, phone = TestClient(app), TestClient(app, client=PHONE)
    token = local.post("/api/remote/pair").json()["token"]
    info = local.get("/api/remote/info").json()
    assert info["paired"] and info["token"] == token and info["qrSvg"].startswith("<svg")
    assert phone.get(f"/api/remote/status?token={token}").status_code == 200


def test_phone_keeps_control_after_restart(settings):
    token = TestClient(make_app(settings)).post("/api/remote/pair").json()["token"]
    phone = TestClient(make_app(settings), client=PHONE)  # Cantaê! reiniciado
    assert phone.get(f"/api/remote/status?token={token}").status_code == 200


def test_info_without_phone_paired(settings):
    info = TestClient(make_app(settings)).get("/api/remote/info").json()
    assert info == {"lan": True, "paired": False}