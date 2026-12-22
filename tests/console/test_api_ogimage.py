"""GET /og-image.png: rotation responses and the public (auth-exempt) contract."""

import time

import pytest
from fastapi.testclient import TestClient

from console import config, ogimage
from console.app import create_app


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    return create_app(tenants_root=tmp_path / "tenants",
                      settings_file=tmp_path / "settings.json")


@pytest.fixture()
def client(app):
    return TestClient(app)


def test_remote_source_redirects(client, monkeypatch):
    monkeypatch.setenv("OG_IMAGE_URLS",
                       "https://a.example/1.png,https://b.example/2.png")
    # follow_redirects must stay off: TestClient's transport re-enters this
    # app for ANY origin, so the followed 302 would 404 as /1.png.
    r = client.get("/og-image.png", follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == ogimage.active_source()
    assert r.headers["cache-control"] == "no-cache"


def test_local_fallback_serves_bytes(client, monkeypatch):
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    r = client.get("/og-image.png")
    first = sorted(config.OG_IMAGES_DIR.glob("*.png"))[
        ogimage.pick(time.time(), 24 * 3600.0, 3)]
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["cache-control"] == "no-cache"
    assert r.content == first.read_bytes()


def test_no_sources_404s(client, monkeypatch, tmp_path):
    monkeypatch.delenv("OG_IMAGE_URLS", raising=False)
    monkeypatch.setattr(config, "OG_IMAGES_DIR", tmp_path / "empty")
    assert client.get("/og-image.png").status_code == 404


def test_og_image_public_while_api_gated(app, client):
    # No dependency override: Clerk is unconfigured, so gated routes 401.
    # OG_IMAGE_URLS is unset here, so the endpoint serves local fallback
    # bytes — pin the exact 200, not any non-401.
    assert client.get("/api/tenants").status_code == 401
    assert client.get("/og-image.png").status_code == 200
