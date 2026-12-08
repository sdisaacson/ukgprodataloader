# tests/console/test_runner_liveness.py
import subprocess, sys, pytest
from pathlib import Path
from console import registry
from console.runner import (RunError, RunStatus, effective_status, read_status,
                            start_run, write_status)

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

def fake_running(pid):
    return RunStatus(state="running", pid=pid, started="2025-01-01T00:00:00+00:00")

def test_dead_pid_marked_app_restarted(tmp_tenant):
    write_status(tmp_tenant, fake_running(pid=99999999))
    st = effective_status(tmp_tenant)
    assert st.state == "failed" and st.reason == "app-restarted"
    assert st.pid == 99999999 and st.started == "2025-01-01T00:00:00+00:00"
    assert st.ended is not None
    back = read_status(tmp_tenant)  # the recovery was persisted, not just returned
    assert back.state == "failed" and back.reason == "app-restarted"
    assert back.pid == 99999999 and back.started == "2025-01-01T00:00:00+00:00"

def test_guard_counts_live_orphan(tmp_tenant):
    orphan = subprocess.Popen([sys.executable, str(STUB)], env={"STUB_SLEEP": "60"})
    try:
        write_status(tmp_tenant, fake_running(pid=orphan.pid))
        with pytest.raises(RunError) as exc:
            start(tmp_tenant)
        assert exc.value.reason == "already-running"  # pins Review Focus 3/5
        assert read_status(tmp_tenant).state == "running"  # live orphan untouched
    finally:
        orphan.kill()
        orphan.wait()
