"""Server-side role gating: admin-only surfaces, tenant scoping, /api/me."""

import pytest
from fastapi.testclient import TestClient

from console import auth, roles
from console.app import create_app

ADMIN = "user_admin"
USER = "user_tenant_user"
OUTSIDER = "user_nobody"

NEW_TENANT_FORM = {
    "display_name": "Retail Department",
    "base_url": "https://servicet.ultipro.com",
    "api_key": "SEKRIT-KEY",
    "client_id": "SEKRIT-CLIENT",
    "username": "SEKRIT-USER",
    "password": "SEKRIT-PW",
}


def sign_in(monkeypatch, user_id):
    class _State:
        is_signed_in = True
        payload = {"sub": user_id} if user_id else {}

    monkeypatch.setattr(auth, "_authenticate", lambda request: _State())


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    return create_app(tenants_root=tmp_path / "tenants",
                      settings_file=tmp_path / "settings.json",
                      roles_file=tmp_path / "roles.json")


@pytest.fixture()
def client(app):
    return TestClient(app)


@pytest.fixture()
def seeded(app, client, monkeypatch):
    """Env admin creates two tenants; the file then assigns USER to one."""
    monkeypatch.setenv("ADMIN_USER_IDS", ADMIN)
    sign_in(monkeypatch, ADMIN)
    r = client.post("/api/tenants", json=NEW_TENANT_FORM)
    assert r.status_code == 201, r.text
    r = client.post("/api/tenants", json={**NEW_TENANT_FORM, "display_name": "Acme"})
    assert r.status_code == 201, r.text
    roles.save(app.state.roles_file,
               {"admins": [], "assignments": {USER: "retail-department"}})
    return app


def test_create_tenant_admin_only(seeded, client, monkeypatch):
    sign_in(monkeypatch, USER)
    r = client.post("/api/tenants", json=NEW_TENANT_FORM)
    assert r.status_code == 403 and r.json() == {"error": "admin role required"}
    sign_in(monkeypatch, OUTSIDER)
    assert client.post("/api/tenants", json=NEW_TENANT_FORM).status_code == 403


def test_settings_admin_only(seeded, client, monkeypatch):
    sign_in(monkeypatch, USER)
    assert client.get("/api/settings").status_code == 403
    assert client.post("/api/settings", json={"extracts_root": "/tmp/x"}).status_code == 403
    sign_in(monkeypatch, ADMIN)
    assert client.get("/api/settings").status_code == 200


def test_me_shapes(seeded, client, monkeypatch):
    sign_in(monkeypatch, ADMIN)
    assert client.get("/api/me").json() == {"role": "admin"}
    sign_in(monkeypatch, USER)
    assert client.get("/api/me").json() == {"role": "user", "tenant": "retail-department"}
    sign_in(monkeypatch, OUTSIDER)
    assert client.get("/api/me").json() == {"role": "none"}


def test_user_reads_own_tenant(seeded, client, monkeypatch):
    sign_in(monkeypatch, USER)
    assert client.get("/api/tenants/retail-department").status_code == 200


def test_other_tenant_indistinguishable_from_missing(seeded, client, monkeypatch):
    sign_in(monkeypatch, USER)
    foreign = client.get("/api/tenants/acme")
    missing = client.get("/api/tenants/does-not-exist")
    # Same status and the same error template — the slug comes from the URL,
    # so a forbidden-but-real slug looks exactly like a nonexistent one.
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == {"error": "unknown tenant acme"}
    assert missing.json() == {"error": "unknown tenant does-not-exist"}


def test_tenant_writes_scoped(seeded, client, monkeypatch):
    sign_in(monkeypatch, USER)
    r = client.post("/api/tenants/retail-department/settings",
                    json={**NEW_TENANT_FORM, "contact_email": "ops@retail.test"})
    assert r.status_code == 200, r.text
    r = client.post("/api/tenants/acme/settings",
                    json={**NEW_TENANT_FORM, "contact_email": "x@y.test"})
    assert r.status_code == 404 and r.json() == {"error": "unknown tenant acme"}


def test_tenants_list_filtered(seeded, client, monkeypatch):
    sign_in(monkeypatch, USER)
    slugs = [t["slug"] for t in client.get("/api/tenants").json()]
    assert slugs == ["retail-department"]
    sign_in(monkeypatch, ADMIN)
    slugs = sorted(t["slug"] for t in client.get("/api/tenants").json())
    assert slugs == ["acme", "retail-department"]


def test_admin_supersedes_assignment(seeded, app, client, monkeypatch):
    roles.save(app.state.roles_file,
               {"admins": [USER], "assignments": {USER: "retail-department"}})
    sign_in(monkeypatch, USER)
    assert client.get("/api/me").json() == {"role": "admin"}
    slugs = sorted(t["slug"] for t in client.get("/api/tenants").json())
    assert slugs == ["acme", "retail-department"]
