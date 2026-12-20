# tests/console/test_api_settings.py
"""API-level settings endpoints: app settings round-trip, tenant settings."""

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
def client(app):
    c = TestClient(app)
    c.app.dependency_overrides[auth.require_auth] = lambda: None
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
