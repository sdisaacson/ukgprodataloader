# tests/console/test_api_settings.py
"""API-level settings endpoints: app settings round-trip, tenant settings,
and the SMTP password secret (0600 file beside settings.json, never returned)."""

import stat

import pytest
from fastapi.testclient import TestClient

from console import auth, appsettings
from console.app import create_app

NEW_TENANT_FORM = {
    "display_name": "Retail Department",
    "base_url": "https://servicet.ultipro.com",
    "api_key": "SEKRIT-KEY",
    "client_id": "SEKRIT-CLIENT",
    "username": "SEKRIT-USER",
    "password": "SEKRIT-PW",
}


@pytest.fixture()
def app(tmp_path, monkeypatch):
    return create_app(tenants_root=tmp_path / "tenants",
                      settings_file=tmp_path / "settings.json")


@pytest.fixture()
def client(app, monkeypatch):
    c = TestClient(app)
    # The real auth seam: every request verifies as this admin test user.
    class _State:
        is_signed_in = True
        payload = {"sub": "test-admin"}

    monkeypatch.setenv("ADMIN_USER_IDS", "test-admin")
    monkeypatch.setattr(auth, "_authenticate", lambda request: _State())
    return c


def test_app_settings_round_trip(client, tmp_path):
    r = client.post("/api/settings", json={
        "extracts_root": str(tmp_path / "x"), "concurrency_cap": 3,
        "smtp_host": "smtp.example.com", "smtp_port": 587,
        "smtp_from": "extracts@example.com", "smtp_user": "extracts@example.com",
        "smtp_tls": "ssl",
    })
    assert r.status_code == 200 and r.json() == {"ok": True}
    s = appsettings.load_settings(tmp_path / "settings.json")
    assert s.smtp_host == "smtp.example.com" and s.smtp_tls == "ssl"
    assert s.smtp_from == "extracts@example.com"  # username doubles as sender
    assert client.get("/api/settings").json()["concurrency_cap"] == 3


def test_app_settings_bad_tls(client):
    r = client.post("/api/settings", json={
        "extracts_root": "/tmp/x", "concurrency_cap": 2, "smtp_tls": "bogus",
        "smtp_host": "h", "smtp_port": 1, "smtp_from": "s@x",
    })
    assert r.status_code == 422 and "smtp_tls" in r.json()["error"]


def test_app_settings_bad_cap(client):
    r = client.post("/api/settings", json={"extracts_root": "/x", "concurrency_cap": 0})
    assert r.status_code == 422


def test_smtp_password_set_flag_absent_by_default(client):
    data = client.get("/api/settings").json()
    assert data["smtp_password_set"] is False


def test_smtp_password_saved_as_0600_secret_never_returned(client, tmp_path):
    """The password lands in smtp.secrets.json (0600) beside settings.json —
    never in settings.json itself, never in any API response."""
    r = client.post("/api/settings", json={
        "extracts_root": "/tmp/x", "concurrency_cap": 2,
        "smtp_host": "smtp.example.com", "smtp_port": 587,
        "smtp_user": "extracts@example.com", "smtp_tls": "starttls",
        "smtp_password": "pw-secret-123",
    })
    assert r.status_code == 200 and r.json() == {"ok": True}
    secrets_file = tmp_path / "smtp.secrets.json"
    assert secrets_file.exists()
    assert stat.S_IMODE(secrets_file.stat().st_mode) == 0o600
    assert "pw-secret-123" not in (tmp_path / "settings.json").read_text(encoding="utf-8")
    assert appsettings.load_smtp_password(tmp_path / "settings.json") == "pw-secret-123"
    assert "pw-secret-123" not in client.get("/api/settings").text
    assert client.get("/api/settings").json()["smtp_password_set"] is True


def test_smtp_password_blank_keeps_saved(client, tmp_path):
    sf = tmp_path / "settings.json"
    client.post("/api/settings", json={
        "extracts_root": "/tmp/x", "concurrency_cap": 2, "smtp_password": "first-pw"})
    r = client.post("/api/settings", json={
        "extracts_root": "/tmp/x", "concurrency_cap": 2})
    assert r.status_code == 200
    assert appsettings.load_smtp_password(sf) == "first-pw"
    r = client.post("/api/settings", json={
        "extracts_root": "/tmp/x", "concurrency_cap": 2, "smtp_password": ""})
    assert r.status_code == 200
    assert appsettings.load_smtp_password(sf) == "first-pw"


def test_smtp_password_overwrite(client, tmp_path):
    sf = tmp_path / "settings.json"
    client.post("/api/settings", json={
        "extracts_root": "/tmp/x", "concurrency_cap": 2, "smtp_password": "first-pw"})
    r = client.post("/api/settings", json={
        "extracts_root": "/tmp/x", "concurrency_cap": 2, "smtp_password": "second-pw"})
    assert r.status_code == 200
    assert appsettings.load_smtp_password(sf) == "second-pw"


def create_retail(client) -> None:
    r = client.post("/api/tenants", json=NEW_TENANT_FORM)
    assert r.status_code == 201


def test_tenant_settings_via_api(client):
    create_retail(client)
    r = client.post("/api/tenants/retail-department/settings", json={
        "display_name": "Retail Co", "base_url": "https://servicet.ultipro.com",
        "contact_email": "billing@customer.example",
    })
    assert r.status_code == 200 and r.json() == {"ok": True}
    d = client.get("/api/tenants/retail-department").json()
    assert d["display_name"] == "Retail Co"
    assert d["contact_email"] == "billing@customer.example"
    assert d["secrets_set"] == {"api_key": True, "client_id": True,
                                "username": True, "password": True}
    r = client.post("/api/tenants/retail-department/settings", json={
        "base_url": "https://servicet.ultipro.com", "contact_email": "not-an-email"})
    assert r.status_code == 422 and "@" in r.json()["error"]
