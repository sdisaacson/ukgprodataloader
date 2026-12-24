# tests/console/test_estimate_job.py
"""Estimate job lifecycle: spawn, guards, run/estimate mutual exclusion, restart safety."""

import json
import os
import signal
import sys
import threading
import time
from pathlib import Path

import pytest

from console import estimate, registry, runner
from console.estimate import EstError
from console.runner import RunError

STUB = Path(__file__).parent / "stub_pipeline.py"


def start(tmp_tenant, **kw):
    return estimate.start_estimate(
        tenants_root=tmp_tenant.parent, slug=tmp_tenant.name,
        repo_root=Path("."), venv_python=Path(sys.executable),
        cmd=[sys.executable, str(STUB)], **kw)


def start_run_stub(tmp_tenant, **kw):
    return runner.start_run(
        tenants_root=tmp_tenant.parent, slug=tmp_tenant.name,
        repo_root=Path("."), venv_python=Path(sys.executable),
        extracts_root=tmp_tenant.parent / "extracts",
        cmd=[sys.executable, str(STUB)], **kw)


@pytest.fixture()
def tmp_tenant(tmp_path):
    return tmp_path / registry.create_tenant(tmp_path, "Test Tenant")


@pytest.fixture(autouse=True)
def estimate_backfill_recorder(monkeypatch):
    """Shadow the shared recorder seam: this module tests the real estimate
    lifecycle, so spawning stays live here — instead the runner's post-run
    backfill is disabled so completing a stub run never spawns a worker."""
    monkeypatch.setattr(runner, "_backfill_estimate", lambda *a, **k: None)
    return []


def wait_for_state(tenant_dir, state, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if estimate.read_status(tenant_dir).state == state:
            return
        time.sleep(0.05)
    pytest.fail(f"state {state!r} not reached; last={estimate.read_status(tenant_dir)!r}")


def kill_estimate(tenant_dir):
    """SIGKILL the estimate's process group; wait until the watcher finalizes."""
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


def kill_run(tenant_dir):
    pid = runner.read_status(tenant_dir).pid
    if not pid:
        return
    try:
        os.killpg(os.getpgid(pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline and runner.read_status(tenant_dir).state == "running":
        time.sleep(0.05)


def test_start_reaches_done(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    st = start(tmp_tenant)
    assert st.state == "estimating" and isinstance(st.pid, int)
    assert estimate.read_status(tmp_tenant).pid == st.pid
    wait_for_state(tmp_tenant, "done")
    final = estimate.read_status(tmp_tenant)
    assert final.exit_code == 0
    assert "stub start" in estimate.log_tail(tmp_tenant)


def test_dates_reach_env(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    start(tmp_tenant, start_date="2025-11-07", end_date="2025-12-07")
    wait_for_state(tmp_tenant, "done")
    tail = estimate.log_tail(tmp_tenant)
    assert "2025-11-07T00:00:00.000Z" in tail
    assert "2025-12-07T23:59:59.000Z" in tail


def test_double_start_refused(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    start(tmp_tenant)
    try:
        with pytest.raises(EstError) as exc:
            start(tmp_tenant)
        assert exc.value.reason == "already-estimating"
    finally:
        kill_estimate(tmp_tenant)


def test_refused_while_run_active(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    start_run_stub(tmp_tenant)
    try:
        with pytest.raises(EstError) as exc:
            start(tmp_tenant)
        assert exc.value.reason == "run-active"
    finally:
        kill_run(tmp_tenant)


def test_start_run_refused_while_estimating(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "30")
    start(tmp_tenant)
    try:
        with pytest.raises(RunError) as exc:
            start_run_stub(tmp_tenant)
        assert exc.value.reason == "estimate-active"
    finally:
        kill_estimate(tmp_tenant)


def test_start_paths_share_one_lock(tmp_tenant, monkeypatch):
    """Both start paths serialize on one lock: while a start holds it, the
    other path cannot slip past its guard (no concurrent run + estimate)."""
    monkeypatch.setenv("STUB_SLEEP", "30")
    outcome = {}

    def other_start():
        try:
            outcome["state"] = start(tmp_tenant).state
        except EstError as exc:
            outcome["error"] = exc.reason

    with runner.START_LOCK:  # a start (either kind) is in progress
        t = threading.Thread(target=other_start)
        t.start()
        t.join(1.0)
        assert t.is_alive(), "start_estimate slipped past the shared start lock"
    t.join(15)
    assert "state" in outcome  # it proceeded once the lock was released
    kill_estimate(tmp_tenant)


def test_invalid_dates_change_nothing(tmp_tenant):
    # _date_env validates a both-dates pair (a lone date takes the pipeline's
    # own defaults, unvalidated — identical to how runs treat it)
    with pytest.raises(ValueError):
        start(tmp_tenant, start_date="2026/12/08", end_date="2026-12-08")
    assert estimate.read_status(tmp_tenant).state == "idle"  # no estimate was started
    assert not (tmp_tenant / "estimate.log").exists()


def test_failing_stub_marks_failed(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "0.2")
    monkeypatch.setenv("STUB_EXIT", "3")
    start(tmp_tenant)
    wait_for_state(tmp_tenant, "failed")
    assert estimate.read_status(tmp_tenant).exit_code == 3


def test_stale_estimating_finalizes_failed(tmp_tenant):
    (tmp_tenant / "estimate.status").write_text(json.dumps({
        "state": "estimating", "pid": 99999,
        "started": "2026-12-18T00:00:00+00:00", "ended": None,
        "exit_code": None, "reason": None,
    }), encoding="utf-8")

    st = estimate.effective_status(tmp_tenant)

    assert st.state == "failed"
    assert st.reason == "app-restarted"
    assert estimate.read_status(tmp_tenant).state == "failed"  # persisted


def test_read_report_tolerates_missing_and_corrupt(tmp_tenant):
    assert estimate.read_report(tmp_tenant) is None
    (tmp_tenant / "estimate.json").write_text("{not json", encoding="utf-8")
    assert estimate.read_report(tmp_tenant) is None
    (tmp_tenant / "estimate.json").write_text(json.dumps({"api_requests": 5}), encoding="utf-8")
    assert estimate.read_report(tmp_tenant) == {"api_requests": 5}


def test_read_report_tolerates_unreadable(tmp_tenant):
    """A present-but-unreadable report (bad SELinux label, perms) is no report."""
    import os

    p = tmp_tenant / "estimate.json"
    p.write_text(json.dumps({"api_requests": 5}), encoding="utf-8")
    p.chmod(0o000)
    try:
        assert estimate.read_report(tmp_tenant) is None
    finally:
        p.chmod(0o644)
        os.unlink(p)
