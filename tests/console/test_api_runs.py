# tests/console/test_api_runs.py
"""GET /tenants/{slug}/runs: current run with live progress + run history."""

import json
import os

import pytest
from fastapi.testclient import TestClient

from console import auth
from console.app import create_app

SLUG = "retail-department"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    app = create_app(tenants_root=tmp_path / "tenants",
                     settings_file=tmp_path / "settings.json")
    c = TestClient(app)

    class _State:
        is_signed_in = True
        payload = {"sub": "test-admin"}

    monkeypatch.setenv("ADMIN_USER_IDS", "test-admin")
    monkeypatch.setattr(auth, "_authenticate", lambda request: _State)
    return c, tmp_path


def test_runs_route_merges_current_and_history(client):
    c, root = client
    r = c.post("/api/tenants", json={
        "display_name": "Retail Department",
        "base_url": "https://servicet.ultipro.com",
        "api_key": "K", "client_id": "C", "username": "U", "password": "P",
    })
    assert r.status_code == 201, r.text
    tenant_dir = next((root / "tenants").iterdir())
    (tenant_dir / "run.status").write_text(json.dumps(
        {"state": "running", "pid": os.getpid(),
         "started": "2026-12-23T10:00:00+00:00", "ended": None,
         "exit_code": None, "reason": None,
         "start_date": "2026-12-01", "end_date": "2026-12-15"}))
    (tenant_dir / "run.log").write_text(
        "=== stage: paygroup_payperiods -> csv\n"
        "GET payroll/v1/paygroup-payperiods?page=1&per_Page=1000 -> 200 (120ms)\n")
    (tenant_dir / "runs.jsonl").write_text(
        json.dumps({"state": "done", "started": "2026-12-20T10:00:00+00:00",
                    "ended": "2026-12-20T10:05:00+00:00", "exit_code": 0,
                    "reason": None, "start_date": "2026-11-20",
                    "end_date": "2026-12-20"}) + "\n")

    resp = c.get(f"/api/tenants/{SLUG}/runs")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["current"]["state"] == "running"
    assert body["current"]["start_date"] is None or "start_date" in body["current"]
    assert body["current"]["progress"]["current_stage"] == "paygroup_payperiods"
    assert len(body["history"]) == 1
    assert body["history"][0]["state"] == "done"


def test_runs_route_unknown_tenant_404(client):
    c, _ = client
    resp = c.get("/api/tenants/nope/runs")
    assert resp.status_code == 404
