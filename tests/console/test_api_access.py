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


# --- /api/access (Task 3) ---

class _StubUser:
    def __init__(self, uid, email):
        self.id = uid
        self.first_name, self.last_name = "Ada", "Lovelace"
        self.primary_email_address_id = f"email_{uid}"
        self.email_addresses = [type("A", (), {"id": f"email_{uid}", "email_address": email})()]


class _StubClerk:
    def __init__(self, *users):
        self._users = list(users)
        known = self._users

        class _Users:
            def list(self, *, request):  # mirrors clerk_backend_api keyword-only signature
                q = request.query
                users = known
                # The SDK field is `user_id` (a list) despite the singular name.
                ids = getattr(request, "user_id", None)
                if ids:
                    users = [u for u in users if u.id in set(ids)]
                return [u for u in users if not q or q in u.email_addresses]

        self.users = _Users()


def test_access_admin_only(seeded, client, monkeypatch):
    sign_in(monkeypatch, USER)
    assert client.get("/api/access").status_code == 403
    assert client.post("/api/access/admins", json={"user_id": "x", "add": True}).status_code == 403
    assert client.post("/api/access/assignments",
                       json={"user_id": "x", "tenant_slug": None}).status_code == 403
    sign_in(monkeypatch, ADMIN)
    monkeypatch.setattr(auth, "clerk_sdk", lambda: _StubClerk())
    assert client.get("/api/access").status_code == 200


def test_access_shape_and_clerk_degradation(seeded, app, client, monkeypatch):
    sign_in(monkeypatch, ADMIN)
    monkeypatch.setenv("ADMIN_USER_IDS", ADMIN)  # seeded left it unset after fixture? no — ensure present
    monkeypatch.setattr(auth, "clerk_sdk", lambda: _StubClerk(_StubUser("u_ada", "ada@x.test")))
    body = client.get("/api/access").json()
    assert body["users"] == [{"id": "u_ada", "email": "ada@x.test", "name": "Ada Lovelace"}]
    assert body["clerk_error"] is None
    assert {"user_id": ADMIN, "source": "env", "email": ""} in body["admins"]
    assert {"user_id": USER, "tenant_slug": "retail-department", "email": ""} in body["assignments"]

    def _boom():
        raise RuntimeError("clerk down")

    monkeypatch.setattr(auth, "clerk_sdk", _boom)
    body = client.get("/api/access").json()
    assert body["users"] == [] and "clerk down" in body["clerk_error"]
    assert {"user_id": USER, "tenant_slug": "retail-department", "email": ""} in body["assignments"]


def test_access_overview_resolves_emails(seeded, app, client, monkeypatch):
    """The Access UI shows people, not Clerk ids: assignments and file admins
    carry the primary email resolved from Clerk; ids unknown to Clerk degrade
    to an empty email but the row stays (revocation must not need Clerk)."""
    sign_in(monkeypatch, ADMIN)
    monkeypatch.setenv("ADMIN_USER_IDS", ADMIN)
    roles.save(app.state.roles_file, {
        "admins": ["u_jane"],
        "assignments": {"u_jane": "retail-department", "u_ghost": "acme"},
    })
    monkeypatch.setattr(auth, "clerk_sdk",
                        lambda: _StubClerk(_StubUser("u_jane", "jane@hitechlowlife.com")))
    body = client.get("/api/access").json()
    by_id = {a["user_id"]: a for a in body["assignments"]}
    assert by_id["u_jane"]["email"] == "jane@hitechlowlife.com"
    assert by_id["u_ghost"]["email"] == ""
    file_admin = next(a for a in body["admins"] if a["user_id"] == "u_jane")
    assert file_admin["email"] == "jane@hitechlowlife.com"
    env_admin = next(a for a in body["admins"] if a["source"] == "env")
    assert env_admin["email"] == ""


def test_add_remove_admin_roundtrip(seeded, client, monkeypatch):
    sign_in(monkeypatch, ADMIN)
    monkeypatch.setattr(auth, "clerk_sdk", lambda: _StubClerk())
    r = client.post("/api/access/admins", json={"user_id": OUTSIDER, "add": True})
    assert r.status_code == 200 and r.json() == {"ok": True}
    sign_in(monkeypatch, OUTSIDER)
    assert client.get("/api/me").json() == {"role": "admin"}
    sign_in(monkeypatch, ADMIN)
    r = client.post("/api/access/admins", json={"user_id": OUTSIDER, "add": False})
    assert r.status_code == 200
    sign_in(monkeypatch, OUTSIDER)
    assert client.get("/api/me").json() == {"role": "none"}


def test_last_admin_guard_counts_union(seeded, app, client, monkeypatch):
    sign_in(monkeypatch, ADMIN)
    monkeypatch.setattr(auth, "clerk_sdk", lambda: _StubClerk())
    roles.save(app.state.roles_file, {"admins": ["file-admin"], "assignments": {USER: "retail-department"}})
    # An env admin (ADMIN) still exists: removing the file admin is fine.
    assert client.post("/api/access/admins", json={"user_id": "file-admin", "add": False}).status_code == 200
    monkeypatch.delenv("ADMIN_USER_IDS")
    roles.save(app.state.roles_file, {"admins": ["file-admin"], "assignments": {}})
    # The last admin tries to remove themselves: refused, not locked out.
    sign_in(monkeypatch, "file-admin")
    r = client.post("/api/access/admins", json={"user_id": "file-admin", "add": False})
    assert r.status_code == 409 and r.json() == {"error": "cannot remove the last admin"}


def test_assignment_set_unset_and_unknown_slug(seeded, client, monkeypatch):
    sign_in(monkeypatch, ADMIN)
    monkeypatch.setattr(auth, "clerk_sdk", lambda: _StubClerk())
    r = client.post("/api/access/assignments", json={"user_id": OUTSIDER, "tenant_slug": "acme"})
    assert r.status_code == 200 and r.json() == {"ok": True}
    sign_in(monkeypatch, OUTSIDER)
    assert client.get("/api/me").json() == {"role": "user", "tenant": "acme"}
    sign_in(monkeypatch, ADMIN)
    r = client.post("/api/access/assignments", json={"user_id": OUTSIDER, "tenant_slug": "nope"})
    assert r.status_code == 404 and r.json() == {"error": "unknown tenant nope"}
    r = client.post("/api/access/assignments", json={"user_id": OUTSIDER, "tenant_slug": None})
    assert r.status_code == 200
    sign_in(monkeypatch, OUTSIDER)
    assert client.get("/api/me").json() == {"role": "none"}


def test_access_write_does_not_validate_against_clerk(seeded, client, monkeypatch):
    sign_in(monkeypatch, ADMIN)
    monkeypatch.setattr(auth, "clerk_sdk", lambda: (_ for _ in ()).throw(RuntimeError("down")))
    r = client.post("/api/access/admins", json={"user_id": "user_typo", "add": True})
    assert r.status_code == 200
    r = client.post("/api/access/assignments", json={"user_id": "user_typo", "tenant_slug": None})
    assert r.status_code == 200


def test_clerk_users_uses_request_object(monkeypatch):
    # The installed clerk_backend_api only accepts users.list(request=...):
    # this stub mirrors that keyword-only signature so a wrong call shape
    # fails here instead of degrading the picker in production.
    captured = {}

    class _Users:
        def list(self, *, request):
            captured["request"] = request
            return [_StubUser("u_ada", "ada@x.test")]

    class _Clerk:
        users = _Users()

    monkeypatch.setattr(auth, "clerk_sdk", lambda: _Clerk())
    from console import api
    users, err = api._clerk_users("ada")
    assert err is None and users[0]["id"] == "u_ada"
    assert captured["request"].query == "ada"
