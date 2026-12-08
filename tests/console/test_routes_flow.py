# tests/console/test_routes_flow.py
"""Route-level tests: create/edit/run/cancel flow, secret-leak pin, error surfacing."""

import os
import signal
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from console import runner, secretsio
from console.app import create_app

STUB = Path(__file__).parent / "stub_pipeline.py"
PLACEHOLDER = "saved — leave blank to keep"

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
    assert c.post("/login", data={"password": "pw"}, follow_redirects=False).status_code == 302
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
    assert r.headers["location"] == "/settings"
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
