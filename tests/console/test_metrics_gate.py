"""_ClerkGate role scoping: admins roam, users are forced to their tenant."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import PlainTextResponse

from console import auth, roles
from console.app import _ClerkGate


def make_client(tmp_path, monkeypatch, user_id):
    roles_file = tmp_path / "roles.json"
    roles.save(roles_file, {"admins": ["admin1"], "assignments": {"user1": "acme"}})

    async def inner(scope, receive, send):
        await PlainTextResponse("INNER")(scope, receive, send)

    app = FastAPI()
    app.mount("/metrics", _ClerkGate(inner, roles_file=roles_file))

    class _State:
        is_signed_in = True
        payload = {"sub": user_id} if user_id else {}

    monkeypatch.setattr(auth, "_authenticate", lambda request: _State())
    return TestClient(app)


def test_admin_roams_any_tenant(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch, "admin1")
    r = c.get("/metrics/?tenant=whatever", follow_redirects=False)
    assert r.status_code == 200 and r.text == "INNER"


def test_user_own_tenant_passes(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch, "user1")
    r = c.get("/metrics/?tenant=acme", follow_redirects=False)
    assert r.status_code == 200 and r.text == "INNER"


def test_gate_forces_user_tenant(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch, "user1")
    r = c.get("/metrics/?tenant=other&foo=bar", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"].startswith("/metrics/?")
    assert "tenant=acme" in r.headers["location"]
    assert "foo=bar" in r.headers["location"]


def test_user_without_param_gets_theirs(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch, "user1")
    r = c.get("/metrics/", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == "/metrics/?tenant=acme"


def test_unassigned_user_locked_out(tmp_path, monkeypatch):
    c = make_client(tmp_path, monkeypatch, "user2")
    r = c.get("/metrics/?tenant=acme", follow_redirects=False)
    assert r.status_code == 401 and r.json() == {"error": "unauthorized"}
