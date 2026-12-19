# tests/console/test_routes_estimate.py
"""The row-estimate feature is unreachable from the console: no button and
no routes. The modules behind it (console/estimate.py,
console/estimate_worker.py) stay; these tests pin that its web surface is
gone.
"""

import pytest
from fastapi.testclient import TestClient

from console import auth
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
def client(tmp_path, monkeypatch):
    """Auth'd TestClient over a tmp workspace."""
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    tenants_root = tmp_path / "tenants"
    app = create_app(tenants_root=tenants_root, settings_file=tmp_path / "settings.json")
    c = TestClient(app)
    c.app.dependency_overrides[auth.require_auth] = lambda: None  # signed in as a test user
    yield c


def create_retail(client) -> None:
    r = client.post("/tenants/new", data=NEW_TENANT_FORM, follow_redirects=False)
    assert r.status_code == 302, r.text


def test_estimate_button_removed_from_tenant_page(client):
    create_retail(client)
    page = client.get("/tenants/retail-department").text
    assert "Estimate rows" not in page
    assert "formaction" not in page


def test_estimate_routes_are_unreachable(client, tmp_path):
    create_retail(client)
    assert client.get("/tenants/retail-department/estimate").status_code == 404
    assert client.post("/tenants/retail-department/estimate", data={}).status_code == 404
    # an unknown slug must 404 the same way and materialize nothing
    assert client.get("/tenants/nope/estimate").status_code == 404
    assert client.post("/tenants/nope/estimate", data={}).status_code == 404
    assert not (tmp_path / "tenants" / "nope").exists()
