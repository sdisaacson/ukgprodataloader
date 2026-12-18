# tests/console/test_routes_estimate.py
"""Route-level tests for the row-estimate button, report page, and refusals."""

import json
import os
import signal
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console import estimate, runner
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

# small report in the pinned Task 2 shape
CANNED_REPORT = {
    "generated_at": "2026-12-18T12:00:00+00:00",
    "start": "2026-11-18T00:00:00.000Z",
    "end": "2026-12-18T23:59:59.000Z",
    "api_requests": 11,
    "calendar": {"rows_total": 4312, "pages": 9, "in_range_pay_dates": 2,
                 "in_range_pay_groups": ["ALPHA", "GAMMA"],
                 "all_pay_groups": ["ALPHA", "BETA", "GAMMA"]},
    "pay_statements": {"groups": [{"pay_group": "ALPHA", "rows": 1620, "pages": 4}],
                       "empty_groups": ["BETA", "GAMMA"], "rows_total": 1620},
    "pay_register": {"rows": 125, "pages": 2, "unique_employees": 3},
    "payroll_deductions": {"rows": 625},
    "employee_files": {"minimum_rows": 3, "files": [
        "employee_employment_details", "employee_job_history_details",
        "employee_compensation_details", "person_details"]},
}


def _sigkill_status_pids(tenants_root: Path, status_file: str, state: str) -> None:
    if not tenants_root.is_dir():
        return
    for entry in tenants_root.iterdir():
        if not entry.is_dir():
            continue
        try:
            data = json.loads((entry / status_file).read_text(encoding="utf-8"))
        except (FileNotFoundError, NotADirectoryError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        if isinstance(data, dict) and data.get("state") == state and data.get("pid"):
            try:
                os.killpg(os.getpgid(data["pid"]), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass


def kill_all_jobs(tenants_root: Path) -> None:
    """SIGKILL any in-flight stub runs/estimates; wait for finalization."""
    _sigkill_status_pids(tenants_root, "run.status", "running")
    _sigkill_status_pids(tenants_root, "estimate.status", "estimating")
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        busy = []
        if tenants_root.is_dir():
            for entry in tenants_root.iterdir():
                if not entry.is_dir():
                    continue
                if entry.name in runner.RUNS or entry.name in estimate.ESTIMATES:
                    busy.append(entry.name)
                if (entry / "estimate.status").exists() and estimate.read_status(entry).state == "estimating":
                    busy.append(entry.name)
        if not busy:
            return
        time.sleep(0.05)


def kill_estimate(tenant_dir: Path) -> None:
    pid = estimate.read_status(tenant_dir).pid
    if not pid:
        return
    try:
        os.killpg(os.getpgid(pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and estimate.read_status(tenant_dir).state == "estimating":
        time.sleep(0.05)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Auth'd TestClient over a tmp workspace; both job seams patched to the stub."""
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    monkeypatch.setattr(runner, "DEFAULT_CMD", [sys.executable, str(STUB)])
    monkeypatch.setattr(estimate, "DEFAULT_CMD", [sys.executable, str(STUB)])
    tenants_root = tmp_path / "tenants"
    app = create_app(tenants_root=tenants_root, settings_file=tmp_path / "settings.json")
    c = TestClient(app)
    assert c.post("/login", data={"password": "pw"}, follow_redirects=False).status_code == 302
    yield c
    kill_all_jobs(tenants_root)  # keep the suite leak-free


def create_retail(client) -> None:
    r = client.post("/tenants/new", data=NEW_TENANT_FORM, follow_redirects=False)
    assert r.status_code == 302, r.text


def test_button_sits_between_end_date_and_run(client):
    create_retail(client)
    page = client.get("/tenants/retail-department").text
    assert page.index('name="end_date"') < page.index("Estimate rows") < page.index(">Run</button>")
    assert 'formaction="/tenants/retail-department/estimate"' in page


def test_estimate_post_starts_and_redirects_to_report(client, tmp_path, monkeypatch):
    create_retail(client)
    monkeypatch.setenv("STUB_SLEEP", "30")
    r = client.post("/tenants/retail-department/estimate", data={}, follow_redirects=False)
    assert r.status_code == 302
    assert r.headers["location"] == "/tenants/retail-department/estimate"
    assert "error=" not in r.headers["location"]
    tdir = tmp_path / "tenants" / "retail-department"
    assert estimate.read_status(tdir).state == "estimating"


def test_report_page_states(client, tmp_path, monkeypatch):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"

    # idle, no report yet
    page = client.get("/tenants/retail-department/estimate")
    assert page.status_code == 200
    assert "No estimate yet" in page.text

    # estimating: meta-refresh and progress message
    monkeypatch.setenv("STUB_SLEEP", "30")
    assert client.post(
        "/tenants/retail-department/estimate", data={}, follow_redirects=False
    ).status_code == 302
    page = client.get("/tenants/retail-department/estimate")
    assert 'http-equiv="refresh"' in page.text
    assert "Estimating" in page.text

    # done: the canned report renders with its key numbers
    kill_estimate(tdir)
    (tdir / "estimate.status").write_text(json.dumps(
        {"state": "done", "pid": None, "started": "2026-12-18T11:00:00+00:00",
         "ended": "2026-12-18T12:00:00+00:00", "exit_code": 0, "reason": None}), encoding="utf-8")
    (tdir / "estimate.json").write_text(json.dumps(CANNED_REPORT), encoding="utf-8")
    page = client.get("/tenants/retail-department/estimate")
    assert page.status_code == 200
    for needle in ("paygroup_payperiod.csv", "pay_register", "payroll_deductions.csv",
                   "employee_job_history_details", "≥", "4,312", "1,620",
                   "ALPHA", "BETA", "API requests used", "all calendar pay groups",
                   CANNED_REPORT["generated_at"], "/tenants/retail-department"):
        assert needle in page.text, f"missing {needle!r} on the report page"


def test_double_estimate_and_run_refusals(client, monkeypatch):
    create_retail(client)
    monkeypatch.setenv("STUB_SLEEP", "30")
    assert client.post(
        "/tenants/retail-department/estimate", data={}, follow_redirects=False
    ).status_code == 302
    r = client.post("/tenants/retail-department/estimate", data={}, follow_redirects=False)
    assert r.status_code == 302
    assert "error=already-estimating" in r.headers["location"]
    r = client.post("/tenants/retail-department/run", data={}, follow_redirects=False)
    assert r.status_code == 302
    assert "error=estimate-active" in r.headers["location"]


def test_refused_while_run_active(client, monkeypatch):
    create_retail(client)
    monkeypatch.setenv("STUB_SLEEP", "30")
    assert client.post(
        "/tenants/retail-department/run", data={}, follow_redirects=False
    ).status_code == 302
    r = client.post("/tenants/retail-department/estimate", data={}, follow_redirects=False)
    assert r.status_code == 302
    assert "error=run-active" in r.headers["location"]


def test_invalid_dates_redirect(client, tmp_path):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    r = client.post(
        "/tenants/retail-department/estimate",
        data={"start_date": "2026/12/08", "end_date": "2026-12-08"},
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert "error=invalid" in r.headers["location"]
    assert estimate.read_status(tdir).state == "idle"  # no estimate was started


def test_unknown_slug_404(client, tmp_path):
    assert client.get("/tenants/nope/estimate").status_code == 404
    assert client.post("/tenants/nope/estimate", data={}).status_code == 404
    assert not (tmp_path / "tenants" / "nope").exists()


def test_estimate_pages_never_contain_secrets(client, tmp_path):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    (tdir / "estimate.json").write_text(json.dumps(CANNED_REPORT), encoding="utf-8")
    for path in ("/tenants/retail-department/estimate", "/tenants/retail-department"):
        body = client.get(path).text
        assert "SEKRIT-" not in body, f"secret value leaked on {path}"
