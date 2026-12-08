# tests/console/test_runner_cancel.py
import os, signal, sys, time, pytest
from pathlib import Path
from console import registry, runner
from console.runner import (RunError, RunStatus, cancel_run, pid_alive,
                            read_status, start_run, write_status)

STUB = Path(__file__).parent / "stub_pipeline.py"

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
        status = read_status(tenant_dir)
        if status.state == state:
            return status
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

def test_cancel_marks_cancelled_and_kills_child(tmp_tenant, monkeypatch):
    monkeypatch.setenv("STUB_SLEEP", "60")
    st = start(tmp_tenant)
    assert st.state == "running" and isinstance(st.pid, int)
    wait_for_state(tmp_tenant, "running")
    try:
        cancel_run(tenants_root=tmp_tenant.parent, slug=tmp_tenant.name)
        final = wait_for_state(tmp_tenant, "cancelled")
        assert final.reason == "cancelled"
        assert not pid_alive(final.pid)  # pins Review Focus 2
        assert "=== cancelled at" in (tmp_tenant / "run.log").read_text(encoding="utf-8")
    finally:
        kill_run(tmp_tenant)

def test_cancel_not_running_raises(tmp_tenant):
    with pytest.raises(RunError) as exc:
        cancel_run(tenants_root=tmp_tenant.parent, slug=tmp_tenant.name)
    assert exc.value.reason == "not-running"

def test_orphan_cancel_skips_newer_run_status(tmp_tenant, monkeypatch):
    """_finish_cancel landing after a newer run started must not clobber it."""
    monkeypatch.setattr(runner, "GRACE_SECONDS", 0)
    monkeypatch.setattr(runner, "_kill_group", lambda pid, sig: None)
    newer = RunStatus(state="running", pid=os.getpid(), started="newer-started")
    write_status(tmp_tenant, newer)
    runner._finish_cancel(tmp_tenant, pid=999_999, started="older-started")
    assert read_status(tmp_tenant).to_dict() == newer.to_dict()

def test_orphan_cancel_finalizes_matching_pid_and_logs(tmp_tenant, monkeypatch):
    """With the pid unchanged, the orphan cancel writes cancelled and logs it."""
    monkeypatch.setattr(runner, "GRACE_SECONDS", 0)
    monkeypatch.setattr(runner, "_kill_group", lambda pid, sig: None)
    write_status(tmp_tenant, RunStatus(state="running", pid=4_242_424, started="older-started"))
    runner._finish_cancel(tmp_tenant, pid=4_242_424, started="older-started")
    final = read_status(tmp_tenant)
    assert final.state == "cancelled" and final.reason == "cancelled"
    assert "=== cancelled at" in (tmp_tenant / "run.log").read_text(encoding="utf-8")
