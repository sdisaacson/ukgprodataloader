# tests/console/test_routes_flow.py
"""Route-level tests: create/edit/run/cancel flow, secret-leak pin, error surfacing."""

import json
import os
import signal
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console import runner, auth, secretsio
from console.app import create_app
from metrics_logger import save_metrics_to_sqlite

STUB = Path(__file__).parent / "stub_pipeline.py"
PLACEHOLDER = "saved · leave blank to keep"

NEW_TENANT_FORM = {
    "display_name": "Retail Department",
    "base_url": "https://servicet.ultipro.com",
    "api_key": "SEKRIT-KEY",
    "client_id": "SEKRIT-CLIENT",
    "username": "SEKRIT-USER",
    "password": "SEKRIT-PW",
}


def kill_all_runs(tenants_root: Path) -> None:
    """SIGKILL any in-flight stub runs under tenants_root; wait for finalization."""
    if not tenants_root.is_dir():
        return
    for entry in tenants_root.iterdir():
        if not entry.is_dir():
            continue
        status = runner.read_status(entry)
        if status.state == "running" and status.pid:
            try:
                os.killpg(os.getpgid(status.pid), signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        busy = [
            e.name
            for e in tenants_root.iterdir()
            if e.is_dir()
            and (e.name in runner.RUNS or runner.read_status(e).state == "running")
        ]
        if not busy:
            return
        time.sleep(0.05)


def wait_for_state(tenant_dir: Path, state: str, timeout: float = 15) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if runner.read_status(tenant_dir).state == state:
            return
        time.sleep(0.05)
    pytest.fail(f"state {state!r} not reached; last={runner.read_status(tenant_dir)!r}")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Auth'd TestClient over a tmp workspace; runner.DEFAULT_CMD patched to the stub."""
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    monkeypatch.setattr(runner, "DEFAULT_CMD", [sys.executable, str(STUB)])
    tenants_root = tmp_path / "tenants"
    app = create_app(
        tenants_root=tenants_root, settings_file=tmp_path / "settings.json"
    )
    c = TestClient(app)
    c.app.dependency_overrides[auth.require_auth] = lambda: None  # signed in as a test user
    yield c
    kill_all_runs(tenants_root)  # keep the suite leak-free


def create_retail(client) -> None:
    r = client.post("/tenants/new", data=NEW_TENANT_FORM, follow_redirects=False)
    assert r.status_code == 302, r.text
    assert r.headers["location"] == "/tenants/retail-department"


def test_create_edit_run_flow(client, tmp_path, monkeypatch):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"

    # tenant page shows the saved-secret placeholder, never the secret itself
    page = client.get("/tenants/retail-department")
    assert page.status_code == 200
    assert PLACEHOLDER in page.text
    assert "SEKRIT-KEY" not in page.text

    # settings POST with blank secrets keeps the saved values
    r = client.post(
        "/tenants/retail-department/settings",
        data={
            "display_name": "Retail Department",
            "base_url": "https://servicet.ultipro.com",
            "api_key": "",
            "client_id": "",
            "username": "",
            "password": "",
        },
        follow_redirects=False,
    )
    assert r.status_code == 302
    saved = secretsio.read_secrets(tdir)
    assert saved["UKG_PASSWORD"] == "SEKRIT-PW"
    assert saved["UKG_API_KEY"] == "SEKRIT-KEY"
    assert saved["UKG_BASE_URL"] == "https://servicet.ultipro.com"

    # run with default dates: status goes running, then done; page shows done
    r = client.post("/tenants/retail-department/run", data={}, follow_redirects=False)
    assert r.status_code == 302
    assert "error=" not in r.headers["location"]
    wait_for_state(tdir, "done")
    assert "done" in client.get("/tenants/retail-department").text

    # restart a long stub, then cancel it: status ends cancelled; page shows it
    monkeypatch.setenv("STUB_SLEEP", "30")
    r = client.post("/tenants/retail-department/run", data={}, follow_redirects=False)
    assert r.status_code == 302
    r = client.post("/tenants/retail-department/cancel", data={}, follow_redirects=False)
    assert r.status_code == 302
    wait_for_state(tdir, "cancelled")
    assert "cancelled" in client.get("/tenants/retail-department").text


def test_responses_never_contain_secrets(client):
    """Pin: no page ever echoes a saved secret value back (Review Focus 1)."""
    create_retail(client)
    for path in ("/", "/tenants/new", "/tenants/retail-department", "/settings"):
        body = client.get(path).text
        assert "SEKRIT-" not in body, f"secret value leaked on {path}"


def test_double_run_error_surfaced(client, monkeypatch):
    create_retail(client)
    monkeypatch.setenv("STUB_SLEEP", "30")
    assert client.post(
        "/tenants/retail-department/run", data={}, follow_redirects=False
    ).status_code == 302
    r = client.post("/tenants/retail-department/run", data={}, follow_redirects=False)
    assert r.status_code == 302
    assert "error=already-running" in r.headers["location"]
    page = client.get("/tenants/retail-department", params={"error": "already-running"})
    assert "already-running" in page.text


def test_malformed_dates_redirect_with_error(client, tmp_path):
    """A bad date is a 302 with error=, never a 500, and spawns no run."""
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    r = client.post(
        "/tenants/retail-department/run",
        data={"start_date": "2026/12/08", "end_date": "2026-12-08"},
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert "error=invalid" in r.headers["location"]
    assert runner.read_status(tdir).state == "idle"  # no run was started


def test_settings_page_updates_root(client, tmp_path):
    target = tmp_path / "extracts-here"
    r = client.post(
        "/settings",
        data={"extracts_root": str(target), "concurrency_cap": "3"},
        follow_redirects=False,
    )
    assert r.status_code == 302
    assert r.headers["location"] == "/settings?saved=1"
    page = client.get("/settings")
    assert str(target) in page.text
    assert 'value="3"' in page.text


def test_unknown_slug_is_404_and_materializes_nothing(client, tmp_path):
    # guard before start_run/cancel_run: a bad slug must not create a tenant dir
    assert client.get("/tenants/nope").status_code == 404
    assert client.post("/tenants/nope/run", data={}).status_code == 404
    assert client.post("/tenants/nope/cancel", data={}).status_code == 404
    assert client.post(
        "/tenants/nope/settings", data={"base_url": "https://x"}
    ).status_code == 404
    assert not (tmp_path / "tenants" / "nope").exists()


def test_new_tenant_invalid_input_rerenders(client, tmp_path):
    r = client.post(
        "/tenants/new",
        data={"display_name": "!!!", "base_url": "https://x"},
        follow_redirects=False,
    )
    assert r.status_code == 200
    assert "valid slug" in r.text
    r = client.post(
        "/tenants/new",
        data={"display_name": "Ok Name", "base_url": " "},
        follow_redirects=False,
    )
    assert r.status_code == 200
    assert "base_url" in r.text
    assert not (tmp_path / "tenants" / "ok-name").exists()


def _row(stage: str, recorded_at: str) -> dict:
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


def test_tenant_page_shows_milestones_and_not_log_tail(client, tmp_path):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    now = datetime.now(timezone.utc)
    save_metrics_to_sqlite(
        [
            _row("paygroup_payperiods", (now - timedelta(minutes=10)).isoformat()),
            _row("pay_register", (now - timedelta(minutes=2)).isoformat()),
        ],
        db_path=str(tdir / "pipeline_metrics.sqlite"),
    )
    # a finished run keeps its `started`, so milestones must stay frozen on the page
    (tdir / "run.status").write_text(json.dumps({
        "state": "done", "pid": 99999, "started": (now - timedelta(hours=1)).isoformat(),
        "ended": now.isoformat(), "exit_code": 0, "reason": None,
    }), encoding="utf-8")

    page = client.get("/tenants/retail-department")

    assert page.status_code == 200
    assert "2 stages done" in page.text
    assert "pay_register" in page.text
    assert "Log tail" not in page.text


def test_tenant_page_without_metrics_db_renders(client):
    create_retail(client)

    page = client.get("/tenants/retail-department")

    assert page.status_code == 200
    assert "stages done" not in page.text
    assert "Log tail" not in page.text


def test_docs_and_openapi_are_disabled(client):
    """FastAPI's schema routes sit outside the auth dependency; the console
    must not mount them at all (they would be reachable unauthenticated)."""
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


def test_metrics_mount_requires_auth(client):
    """The mounted marimo app bypasses FastAPI dependencies; its gate must
    still send unauthenticated browsers to /login. (Starlette first 307s
    /metrics -> /metrics/ at the mount itself, then the gate 302s.)"""
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "log in" in r.text.lower()  # the gate's redirect lands on the Clerk sign-in page


def test_pages_use_techne_path_brand(client):
    """The Techne Path rebrand lives in base.html: font, brand tokens, logo assets."""
    page = client.get("/login")
    assert page.status_code == 200
    assert "IBM Plex Sans" in page.text
    assert "/brand-static/" in page.text
    assert "--ink:#1B2A41" in page.text


def test_brand_static_serves_assets_and_blocks_traversal(client):
    assert client.get("/brand-static/favicon.svg").status_code == 200
    assert client.get("/brand-static/techne-path-logo-reverse.png").status_code == 200
    assert client.get("/brand-static/nope.png").status_code == 404
    assert client.get("/brand-static/..%2F..%2Fpyproject.toml").status_code == 404


def test_run_confirm_dialog_without_previous_run(client):
    create_retail(client)
    page = client.get("/tenants/retail-department").text
    assert 'id="run-confirm"' in page
    assert 'id="run-form"' in page
    assert '<button type="submit">Run</button>' in page  # Run enabled when idle
    assert "replaces all extracted tables" not in page  # never run: no loss warning
    assert 'id="cancel-confirm"' not in page


def test_run_confirm_dialog_warns_after_previous_run(client, tmp_path):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    (tdir / "run.status").write_text(json.dumps({
        "state": "done", "pid": 99999, "started": "2026-12-01T00:00:00+00:00",
        "ended": "2026-12-02T03:04:05+00:00", "exit_code": 0, "reason": None,
    }), encoding="utf-8")
    page = client.get("/tenants/retail-department").text
    assert "This tenant has run before" in page
    assert "last finished 2026-12-02" in page  # date part only, not full ISO stamp
    assert "replaces all extracted tables" in page


def test_running_page_shows_cancel_confirm_and_js_refresh(client, monkeypatch):
    create_retail(client)
    monkeypatch.setenv("STUB_SLEEP", "30")
    r = client.post("/tenants/retail-department/run", data={}, follow_redirects=False)
    assert r.status_code == 302
    page = client.get("/tenants/retail-department").text
    assert 'id="cancel-confirm"' in page
    assert "Cancel the running extract for Retail Department" in page  # dialog names the tenant
    assert 'id="run-confirm"' not in page  # unreachable mid-run: Run is disabled
    assert '<button type="submit" disabled>Run</button>' in page
    assert 'id="refresh-while-running"' in page  # JS refresh, pauses for open dialogs
    assert 'http-equiv="refresh"' not in page


def test_confirm_dialogs_focus_the_safe_action(client, monkeypatch):
    """Reflexive Enter must mean Back/Keep running, not the destructive confirm."""
    create_retail(client)
    page = client.get("/tenants/retail-department").text
    assert '<button class="secondary" type="submit" autofocus>Back</button>' in page

    monkeypatch.setenv("STUB_SLEEP", "30")
    r = client.post("/tenants/retail-department/run", data={}, follow_redirects=False)
    assert r.status_code == 302
    page = client.get("/tenants/retail-department").text
    assert '<button class="secondary" type="submit" autofocus>Keep running</button>' in page


def test_tenant_page_keeps_chosen_dates_after_run(client, tmp_path):
    create_retail(client)
    tdir = tmp_path / "tenants" / "retail-department"
    r = client.post(
        "/tenants/retail-department/run",
        data={"start_date": "2021-01-01", "end_date": "2021-03-31"},
        follow_redirects=False,
    )
    assert r.status_code == 302
    page = client.get("/tenants/retail-department").text
    assert 'value="2021-01-01"' in page
    assert 'value="2021-03-31"' in page
    wait_for_state(tdir, "done")
    page = client.get("/tenants/retail-department").text  # after finalization, too
    assert 'value="2021-01-01"' in page
    assert 'value="2021-03-31"' in page


def test_app_settings_save_smtp_fields(client, tmp_path):
    from console import appsettings

    r = client.post("/settings", data={
        "extracts_root": "/tmp/x", "concurrency_cap": "2",
        "smtp_host": "smtp.example.com", "smtp_port": "587",
        "smtp_user": "extracts@example.com", "smtp_tls": "starttls",
    }, follow_redirects=False)
    assert r.status_code == 302
    page = client.get("/settings").text
    assert 'value="smtp.example.com"' in page
    assert 'value="extracts@example.com"' in page
    s = appsettings.load_settings(tmp_path / "settings.json")
    assert s.smtp_from == "extracts@example.com"  # username doubles as sender


def test_tenant_settings_save_contact_email(client, tmp_path):
    create_retail(client)
    r = client.post("/tenants/retail-department/settings", data={
        "display_name": "", "base_url": "https://servicet.ultipro.com", "api_key": "",
        "client_id": "", "username": "", "password": "",
        "contact_email": "billing@customer.example",
    }, follow_redirects=False)
    assert r.status_code == 302
    assert "error=" not in r.headers["location"]
    assert "billing@customer.example" in client.get("/tenants/retail-department").text
    # invalid address is refused
    r = client.post("/tenants/retail-department/settings", data={
        "display_name": "", "base_url": "https://servicet.ultipro.com", "api_key": "",
        "client_id": "", "username": "", "password": "", "contact_email": "not-an-email",
    }, follow_redirects=False)
    assert "error=" in r.headers["location"]


def test_settings_page_single_form_covers_all_fields(client):
    """One form posts everything: the SMTP-only sub-form could never save, and
    the main form alone silently wiped SMTP fields (review Critical 2)."""
    page = client.get("/settings").text
    assert page.count('action="/settings"') == 1  # one settings form, not a broken sub-form
    for name in ("extracts_root", "concurrency_cap", "smtp_host", "smtp_port",
                 "smtp_user", "smtp_tls"):  # no sender box: username doubles as sender
        assert f'name="{name}"' in page


def test_settings_saved_feedback_username_sender_and_blocks(client, tmp_path):
    from console import appsettings

    r = client.post("/settings", data={
        "extracts_root": "/tmp/x", "concurrency_cap": "2",
        "smtp_host": "smtp.example.com", "smtp_port": "587",
        "smtp_user": "extracts@example.com", "smtp_tls": "starttls",
    }, follow_redirects=True)
    assert "saved=1" in str(r.url)
    assert "Settings saved." in r.text                      # save feedback (item 3)
    assert 'name="smtp_from"' not in r.text                 # sender box removed (item 4)
    assert "SMTP Settings" in r.text                        # block outline (item 5)
    assert "pipeline extracts are written" in r.text        # extracts-root caption (item 2)
    # the username is used as the sender address
    s = appsettings.load_settings(tmp_path / "settings.json")
    assert s.smtp_from == "extracts@example.com" and s.smtp_user == "extracts@example.com"
