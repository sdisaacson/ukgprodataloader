# tests/console/test_api_tenants.py
"""API-level tenant endpoints: auth, list, create, detail, run/cancel."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console import auth, runner
from console.app import create_app

STUB = Path(__file__).parent / "stub_pipeline.py"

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
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    monkeypatch.setattr(runner, "DEFAULT_CMD", [sys.executable, str(STUB)])
    return create_app(tenants_root=tmp_path / "tenants", settings_file=tmp_path / "settings.json")


@pytest.fixture()
def client(app):
    c = TestClient(app)
    c.app.dependency_overrides[auth.require_auth] = lambda: None  # signed in as a test user
    return c


def create_retail(client) -> None:
    r = client.post("/api/tenants", json=NEW_TENANT_FORM)
    assert r.status_code == 201, r.text


def test_api_requires_auth(tmp_path, monkeypatch):
    monkeypatch.delenv("CLERK_SECRET_KEY", raising=False)
    c = TestClient(create_app(tenants_root=tmp_path / "tenants",
                              settings_file=tmp_path / "settings.json"))  # no override
    r = c.get("/api/tenants")
    assert r.status_code == 401
    assert r.json() == {"error": "unauthorized"}


def test_tenants_list(client, tmp_path):
    create_retail(client)
    data = client.get("/api/tenants").json()
    assert len(data) == 1
    entry = data[0]
    assert entry["slug"] == "retail-department"
    assert entry["display_name"] == "Retail Department"
    assert entry["contact_email"] == ""
    assert entry["status"]["state"] == "idle"


def test_tenant_detail_shape(client, tmp_path):
    create_retail(client)
    d = client.get("/api/tenants/retail-department").json()
    assert set(d) == {"slug", "display_name", "contact_email", "base_url",
                      "status", "milestones", "secrets_set"}
    assert d["base_url"] == "https://servicet.ultipro.com"
    assert d["status"]["state"] == "idle"
    assert d["secrets_set"] == {"api_key": True, "client_id": True,
                                "username": True, "password": True}


def test_tenant_create_via_api(client):
    create_retail(client)
    r = client.post("/api/tenants", json={"display_name": "", "base_url": "https://x"})
    assert r.status_code == 422 and "error" in r.json()


def test_run_and_cancel_via_api(client, tmp_path):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    r = client.post("/api/tenants/retail-department/run", json={})
    assert r.status_code == 200 and r.json()["state"] == "running"
    r = client.post("/api/tenants/retail-department/run", json={})
    assert r.status_code == 409 and r.json() == {"error": "already-running"}
    r = client.post("/api/tenants/retail-department/cancel", json={})
    assert r.status_code == 200
    deadline = __import__("time").monotonic() + 15
    import time as _t
    while _t.monotonic() < deadline and runner.read_status(tdir).state == "running":
        _t.sleep(0.05)
    assert runner.read_status(tdir).state == "cancelled"


def test_api_404_unknown_slug(client):
    assert client.get("/api/tenants/nope").status_code == 404
