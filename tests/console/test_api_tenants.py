# tests/console/test_api_tenants.py
"""API-level tenant endpoints: auth, list, create, detail, run/cancel."""

import json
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
def client(app, monkeypatch):
    c = TestClient(app)
    # The real auth seam: every request verifies as this admin test user.
    class _State:
        is_signed_in = True
        payload = {"sub": "test-admin"}

    monkeypatch.setenv("ADMIN_USER_IDS", "test-admin")
    monkeypatch.setattr(auth, "_authenticate", lambda request: _State())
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
                      "status", "milestones", "row_counts", "reconciliation", "sftp", "sftp_upload", "secrets_set"}
    assert d["base_url"] == "https://servicet.ultipro.com"
    assert d["status"]["state"] == "idle"
    assert d["secrets_set"] == {"api_key": True, "client_id": True,
                                "username": True, "password": True}
    assert d["milestones"] is None  # no metrics db yet: no milestones line


def test_tenant_create_via_api(client):
    create_retail(client)
    r = client.post("/api/tenants", json={"display_name": "", "base_url": "https://x"})
    assert r.status_code == 422 and "error" in r.json()


def test_tenant_create_blank_base_url_is_422_and_materializes_nothing(client, tmp_path):
    """Whitespace base_url must 422 JSON — never a 500 — and leave no orphan
    tenant directory (validated before create, as the legacy form route did)."""
    r = client.post("/api/tenants", json={"display_name": "Ok Name", "base_url": "   "})
    assert r.status_code == 422 and "base_url" in r.json()["error"]
    assert not (tmp_path / "tenants" / "ok-name").exists()


def test_tenant_create_without_credentials_is_422_and_materializes_nothing(client, tmp_path):
    """A tenant created without its UKG credentials can only fail its first
    run with an opaque gateway error — refuse the create instead."""
    for missing in ("api_key", "client_id", "username", "password"):
        body = {**NEW_TENANT_FORM, missing: ""}
        r = client.post("/api/tenants", json=body)
        assert r.status_code == 422, (missing, r.status_code)
        assert missing in r.json()["error"], (missing, r.json())
    assert not (tmp_path / "tenants" / "retail-department").exists()


def test_run_rejects_malformed_dates(client, tmp_path):
    """A bad date is a 422 JSON error, never a 500, and spawns no run
    (start_run validates dates before any state change)."""
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    r = client.post("/api/tenants/retail-department/run",
                    json={"start_date": "2026/12/08", "end_date": "2026-12-08"})
    assert r.status_code == 422 and r.json() == {"error": "invalid dates"}
    assert runner.read_status(tdir).state == "idle"  # no run was started


def _metrics_row(stage: str, recorded_at: str) -> dict:
    """One full job_metrics row the way the pipeline writes them."""
    return {
        "recorded_at": recorded_at,
        "pipeline_name": "ukg_extracts_pipeline",
        "stage_name": stage,
        "load_id": "pkg-1",
        "step": "extract",
        "started_at": None,
        "finished_at": None,
        "duration_sec": 1.0,
        "has_exception": 0,
        "exception": None,
        "total_rows": 1,
        "job_count": 1,
        "job_id": None,
        "job_state": None,
        "file_size_bytes": None,
    }


def test_tenant_detail_milestones_from_metrics_db(client, tmp_path):
    """A finished run keeps its `started`; milestones read from the metrics db
    are frozen to that run (the contract's {count,last_stage,last_at,failed_stage})."""
    from datetime import datetime, timedelta, timezone

    from metrics_logger import save_metrics_to_sqlite

    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    now = datetime.now(timezone.utc)
    save_metrics_to_sqlite(
        [
            _metrics_row("paygroup_payperiods", (now - timedelta(minutes=10)).isoformat()),
            _metrics_row("pay_register", (now - timedelta(minutes=2)).isoformat()),
        ],
        db_path=str(tdir / "pipeline_metrics.sqlite"),
    )
    (tdir / "run.status").write_text(json.dumps({
        "state": "done", "pid": 99999, "started": (now - timedelta(hours=1)).isoformat(),
        "ended": now.isoformat(), "exit_code": 0, "reason": None,
    }), encoding="utf-8")

    d = client.get("/api/tenants/retail-department").json()

    assert d["milestones"]["count"] == 2
    assert d["milestones"]["last_stage"] == "pay_register"  # the later stage
    assert d["milestones"]["last_at"] == (now - timedelta(minutes=2)).isoformat()
    assert d["milestones"]["failed_stage"] is None


def test_api_responses_never_contain_secrets(client):
    """Pin (migrated from the page routes): no /api response ever echoes a
    saved secret value back."""
    create_retail(client)
    for path in ("/api/tenants", "/api/tenants/retail-department", "/api/settings"):
        assert "SEKRIT-" not in client.get(path).text, f"secret value leaked on {path}"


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


def test_api_404_unknown_slug(client, tmp_path):
    """Guard before every mutating call: a bad slug 404s and materializes
    nothing on disk."""
    assert client.get("/api/tenants/nope").status_code == 404
    assert client.post("/api/tenants/nope/run", json={}).status_code == 404
    assert client.post("/api/tenants/nope/cancel", json={}).status_code == 404
    assert client.post("/api/tenants/nope/settings", json={"base_url": "https://x"}).status_code == 404
    assert not (tmp_path / "tenants" / "nope").exists()
