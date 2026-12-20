"""App-level behavior: uvicorn build, disabled schema routes, the marimo gate,
and the estimate feature's absent web surface."""

import uvicorn
from fastapi.testclient import TestClient

from console.__main__ import build_server
from console.app import create_app


def test_build_server(monkeypatch):
    """build_server() returns a uvicorn.Server on the pinned defaults; env overrides win."""
    monkeypatch.setenv("CLERK_SECRET_KEY", "sk_test_dummy")  # boot_check needs it
    monkeypatch.setenv("CLERK_AUTHORIZED_PARTIES", "http://localhost:8000")  # silence the warning
    monkeypatch.delenv("CONSOLE_HOST", raising=False)
    monkeypatch.delenv("CONSOLE_PORT", raising=False)
    server = build_server()
    assert isinstance(server, uvicorn.Server)
    assert server.config.host == "127.0.0.1"
    assert server.config.port == 8000

    monkeypatch.setenv("CONSOLE_HOST", "0.0.0.0")
    monkeypatch.setenv("CONSOLE_PORT", "8123")
    server = build_server()
    assert server.config.host == "0.0.0.0"
    assert server.config.port == 8123


def _client(tmp_path) -> TestClient:
    return TestClient(create_app(tenants_root=tmp_path / "tenants",
                                 settings_file=tmp_path / "settings.json"))


def test_docs_and_openapi_are_disabled(tmp_path):
    """FastAPI's schema routes sit outside any auth dependency; the console
    must not mount them at all (they would be reachable unauthenticated)."""
    c = _client(tmp_path)
    assert c.get("/openapi.json").status_code == 404
    assert c.get("/docs").status_code == 404
    assert c.get("/redoc").status_code == 404


def test_metrics_gate_401s_unauthenticated(tmp_path, monkeypatch):
    """The mounted marimo app bypasses FastAPI dependencies; its gate must
    answer unauthenticated HTTP with 401 JSON, not a redirect to a login
    page that no longer exists. (Starlette first 307s /metrics -> /metrics/
    at the mount itself, then the gate 401s.)"""
    monkeypatch.delenv("CLERK_SECRET_KEY", raising=False)  # gate behaves signed out
    c = _client(tmp_path)
    r = c.get("/metrics")  # follows the mount's 307
    assert r.status_code == 401
    assert r.json() == {"error": "unauthorized"}


def test_estimate_web_surface_stays_gone(tmp_path):
    """The row-estimate feature has no UI and no endpoints (global constraint);
    the modules behind it stay, its web surface does not return."""
    c = _client(tmp_path)
    assert c.get("/api/tenants/retail-department/estimate").status_code == 404
    assert c.post("/api/tenants/retail-department/estimate", json={}).status_code == 404
