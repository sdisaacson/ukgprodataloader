# tests/console/test_runner_start.py
import os
import signal
import sys
import time
import pytest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from console import registry
from console.runner import RunError, cancel_run, log_tail, read_status, start_run

STUB = Path(__file__).parent / "stub_pipeline.py"   # helper defined in this file

def tmp_path_extracts(tmp_tenant):
    return tmp_tenant.parent / "extracts"

def start(tmp_tenant, **kw):
    return start_run(tenants_root=tmp_tenant.parent, slug=tmp_tenant.name,
                     repo_root=Path("."), venv_python=Path(sys.executable),
                     extracts_root=tmp_path_extracts(tmp_tenant),
                     cmd=[sys.executable, str(STUB)], **kw)

@pytest.fixture()
def tmp_tenant(tmp_path):
    return tmp_path / registry.create_tenant(tmp_path, "Test Tenant")

def wait_for_state(tenant_dir, state, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if read_status(tenant_dir).state == state:
            return
        time.sleep(0.25)
    pytest.fail(f"state {state!r} not reached; last={read_status(tenant_dir)!r}")

def kill_run(tenant_dir):
    """Kill the run's process group and wait until the watcher finalizes."""
    pid = read_status(tenant_dir).pid
    if not pid:
        return
    try:
        os.killpg(os.getpgid(pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and read_status(tenant_dir).state == "running":
        time.sleep(0.05)

def test_start_reaches_done(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    st = start(tmp_tenant)
    assert st.state == "running" and isinstance(st.pid, int)
    assert read_status(tmp_tenant).pid == st.pid
    wait_for_state(tmp_tenant, "done")
    final = read_status(tmp_tenant)
    assert final.exit_code == 0
    assert "stub start" in log_tail(tmp_tenant)

def test_dates_reach_env(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    start(tmp_tenant, start_date="2025-11-07", end_date="2025-12-07")
    wait_for_state(tmp_tenant, "done")
    tail = log_tail(tmp_tenant)
    assert "2025-11-07T00:00:00.000Z" in tail
    assert "2025-12-07T23:59:59.000Z" in tail

def test_single_missing_date_omits_env(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    start(tmp_tenant, start_date="2025-11-07")
    wait_for_state(tmp_tenant, "done")
    tail = log_tail(tmp_tenant)
    assert "START_DATE=None" in tail and "END_DATE=None" in tail

def test_double_start_refused(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    start(tmp_tenant)
    try:
        with pytest.raises(RunError) as exc:
            start(tmp_tenant)
        assert exc.value.reason == "already-running"
    finally:
        kill_run(tmp_tenant)

def test_cap_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    cap = 1
    a = tmp_path / registry.create_tenant(tmp_path, "Alpha One")
    b = tmp_path / registry.create_tenant(tmp_path, "Beta Two")
    start(a, cap=cap)
    try:
        with pytest.raises(RunError) as exc:
            start(b, cap=cap)
        assert exc.value.reason == "cap"
    finally:
        kill_run(a)

def test_failing_stub_marks_failed(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    monkeypatch.setenv("STUB_EXIT", "3")
    start(tmp_tenant)
    wait_for_state(tmp_tenant, "failed")
    assert read_status(tmp_tenant).exit_code == 3

def test_run_status_records_dates(tmp_tenant, monkeypatch):
    """The chosen range is stored on the status and survives finalization."""
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    start(tmp_tenant, start_date="2025-11-07", end_date="2025-12-07")
    st = read_status(tmp_tenant)
    assert st.start_date == "2025-11-07"
    assert st.end_date == "2025-12-07"
    wait_for_state(tmp_tenant, "done")
    final = read_status(tmp_tenant)
    assert final.start_date == "2025-11-07" and final.end_date == "2025-12-07"


def test_run_status_records_default_dates(tmp_tenant, monkeypatch):
    """With no dates given, the resolved 30-day defaults are stored."""
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    start(tmp_tenant)
    st = read_status(tmp_tenant)
    today = datetime.now(timezone.utc).date()
    assert st.end_date == today.isoformat()
    assert st.start_date == (today - timedelta(days=30)).isoformat()


def test_run_status_keeps_dates_after_cancel(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    start(tmp_tenant, start_date="2025-11-07", end_date="2025-12-07")
    cancel_run(tenants_root=tmp_tenant.parent, slug=tmp_tenant.name)
    wait_for_state(tmp_tenant, "cancelled")
    st = read_status(tmp_tenant)
    assert st.start_date == "2025-11-07" and st.end_date == "2025-12-07"


def test_done_run_backfills_estimate_for_window(tmp_tenant, monkeypatch, estimate_backfill_recorder):
    """A finished run leaves an estimate for its window behind, so the next
    run over the same window shows per-stage percentages."""
    from console.config import REPO_ROOT, VENV_PYTHON

    monkeypatch.setenv("STUB_SLEEP", "0.2")
    start(tmp_tenant, start_date="2025-11-07", end_date="2025-12-07")
    wait_for_state(tmp_tenant, "done")
    assert len(estimate_backfill_recorder) == 1
    call = estimate_backfill_recorder[0]
    assert call["slug"] == tmp_tenant.name
    assert call["tenants_root"] == tmp_tenant.parent
    assert call["start_date"] == "2025-11-07" and call["end_date"] == "2025-12-07"
    assert call["repo_root"] == REPO_ROOT and call["venv_python"] == VENV_PYTHON


def test_backfill_skipped_when_window_already_estimated(
    tmp_tenant, monkeypatch, estimate_backfill_recorder
):
    """A window-matched estimate.json makes the backfill a no-op."""
    from console import estimate

    monkeypatch.setattr(estimate, "has_window_report", lambda *a, **k: True)
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    start(tmp_tenant, start_date="2025-11-07", end_date="2025-12-07")
    wait_for_state(tmp_tenant, "done")
    assert estimate_backfill_recorder == []
