# tests/console/test_dialog_browser.py
"""Browser-level gate (Playwright): the running page's refresh timer must
never reload under an open dialog, end to end against the real app.

This automates what the code review proved once with a throwaway headless
Chrome harness: open the cancel confirmation, outwait the 5s refresh tick,
and the page must not navigate. Skipped where playwright or a chromium
build is unavailable.
"""

import os
import signal
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import sync_playwright

from console import auth, runner
from console.app import create_app

STUB = Path(__file__).parent / "stub_pipeline.py"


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


@pytest.fixture()
def server_url(tmp_path, monkeypatch):
    """Real uvicorn server on 127.0.0.1:<ephemeral>, auth'd, stub-backed runs."""
    monkeypatch.setenv("CONSOLE_PASSWORD", "pw")
    monkeypatch.setenv("STUB_SLEEP", "30")
    monkeypatch.setattr(runner, "DEFAULT_CMD", ["python", str(STUB)])
    tenants_root = tmp_path / "tenants"
    app = create_app(tenants_root=tenants_root, settings_file=tmp_path / "settings.json")
    # the browser exercises the same in-process app: a dependency override
    # signs it in without a Clerk round-trip (the gate under test is the
    # dialog/refresh JS, not auth)
    app.dependency_overrides[auth.require_auth] = lambda: None
    config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline or not thread.is_alive():
            pytest.fail("uvicorn did not start")
        time.sleep(0.05)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}", tenants_root
    kill_all_runs(tenants_root)
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="module")
def browser():
    """One chromium for the module; skip (not fail) where no browser exists."""
    with sync_playwright() as pw:
        try:
            launched = pw.chromium.launch()
        except Exception as e:  # no browser build installed
            pytest.skip(f"chromium unavailable: {e}")
        yield launched
        launched.close()


def create_tenant(page, base: str) -> None:
    """Create the tenant the flow runs against (same fields as the route tests)."""
    response = page.request.post(
        f"{base}/tenants/new",
        form={
            "display_name": "Retail Department",
            "base_url": "https://servicet.ultipro.com",
            "api_key": "SEKRIT-KEY",
            "client_id": "SEKRIT-CLIENT",
            "username": "SEKRIT-USER",
            "password": "SEKRIT-PW",
        },
    )
    assert response.url.endswith("/tenants/retail-department"), (
        response.status,
        response.url,
        response.text()[:500],
    )


def test_no_reload_while_cancel_dialog_open(server_url, browser):
    base, tenants_root = server_url
    page = browser.new_page()
    try:
        create_tenant(page, base)
        page.goto(f"{base}/tenants/retail-department")

        # start a run through the real UI: Run -> confirm dialog -> Start run
        page.click("#run-form button[type=submit]")
        run_dialog = page.locator("#run-confirm")
        run_dialog.wait_for(state="visible")
        page.click("#run-confirm-go")
        page.wait_for_selector("#cancel-form")  # run is live now

        # open the cancel confirmation; the safe action must hold focus
        page.click("#cancel-form button[type=submit]")
        cancel_dialog = page.locator("#cancel-confirm")
        cancel_dialog.wait_for(state="visible")
        assert page.evaluate("document.activeElement.textContent") == "Keep running"

        # outwait the refresh tick: no reload may happen under the open dialog
        page.evaluate("window.__no_reload_marker = 1")
        page.wait_for_timeout(6500)
        assert cancel_dialog.get_attribute("open") is not None
        assert page.evaluate("window.__no_reload_marker") == 1

        # the dialog's confirm still really cancels the run
        page.click("#cancel-confirm-go")
        page.wait_for_selector(".chip.cancelled", timeout=15000)
        assert runner.read_status(tenants_root / "retail-department").state == "cancelled"
    finally:
        page.close()
