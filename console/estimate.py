"""Estimate job lifecycle: guards, status, subprocess launch, finalization —
the read-only sibling of runner.py."""

import json
import os
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from console import runner

ESTIMATE_STATUS_FILE = "estimate.status"
REPORT_FILE = "estimate.json"
LOG_FILE = "estimate.log"


class EstError(Exception):
    """Refusal to start; reason in {"already-estimating", "run-active"}."""

    def __init__(self, reason: str, message: str | None = None):
        self.reason = reason
        super().__init__(message or reason)


@dataclass
class EstStatus:
    state: str
    pid: int | None = None
    started: str | None = None
    ended: str | None = None
    exit_code: int | None = None
    reason: str | None = None

    def to_dict(self) -> dict:
        return {
            "state": self.state,
            "pid": self.pid,
            "started": self.started,
            "ended": self.ended,
            "exit_code": self.exit_code,
            "reason": self.reason,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "EstStatus":
        return cls(
            state=data.get("state", "idle"),
            pid=data.get("pid"),
            started=data.get("started"),
            ended=data.get("ended"),
            exit_code=data.get("exit_code"),
            reason=data.get("reason"),
        )


@dataclass
class EstHandle:
    popen: subprocess.Popen


# Live estimates by slug; the watcher removes the entry when it finalizes.
ESTIMATES: dict[str, EstHandle] = {}

# ONE shared start lock, borrowed from runner: guard -> status-write ->
# registration must be atomic across BOTH start paths, or an estimate and a
# run for the same tenant can each pass the other's live-check concurrently.
START_LOCK = runner.START_LOCK

# Route tests monkeypatch this to a stub command.
DEFAULT_CMD: list[str] | None = None


def read_status(tenant_dir: Path) -> EstStatus:
    """Read estimate.status; a missing or unparsable file reads as idle."""
    try:
        data = json.loads((Path(tenant_dir) / ESTIMATE_STATUS_FILE).read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, json.JSONDecodeError, UnicodeDecodeError):
        return EstStatus(state="idle")
    if not isinstance(data, dict):
        return EstStatus(state="idle")
    return EstStatus.from_dict(data)


def write_status(tenant_dir: Path, status: EstStatus) -> None:
    (Path(tenant_dir) / ESTIMATE_STATUS_FILE).write_text(
        json.dumps(status.to_dict(), indent=2) + "\n", encoding="utf-8"
    )


def read_report(tenant_dir: Path) -> dict | None:
    """The tenant's last report; missing or corrupt reads as None, never raises."""
    try:
        data = json.loads((Path(tenant_dir) / REPORT_FILE).read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def has_window_report(tenant_dir: Path, start_date: str | None, end_date: str | None) -> bool:
    """True when estimate.json exists and its stamped window equals these
    dates — a matching report already answers this window, no replay needed."""
    if not start_date or not end_date:
        return False
    report = read_report(tenant_dir)
    return bool(report) and (
        report.get("start_date") == start_date and report.get("end_date") == end_date
    )


def log_tail(tenant_dir: Path, max_bytes: int = 8000) -> str:
    """Last max_bytes of estimate.log; empty string when there is no log yet."""
    try:
        data = (Path(tenant_dir) / LOG_FILE).read_bytes()
    except (FileNotFoundError, NotADirectoryError):
        return ""
    return data[-max_bytes:].decode("utf-8", errors="replace")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def effective_status(tenant_dir: Path) -> EstStatus:
    """read_status plus restart-safety: an "estimating" status whose pid is gone
    is finalized as failed/app-restarted and persisted."""
    status = read_status(tenant_dir)
    if status.state == "estimating" and (status.pid is None or not runner.pid_alive(status.pid)):
        failed = EstStatus(
            state="failed",
            pid=status.pid,
            started=status.started,
            ended=_now_iso(),
            reason="app-restarted",
        )
        write_status(tenant_dir, failed)
        return failed
    return status


def _watch(slug: str, tenant_dir: Path, handle: EstHandle, started: str) -> None:
    """Poll the estimate until exit, then finalize."""
    while True:
        rc = handle.popen.poll()
        if rc is not None:
            break
        time.sleep(0.25)
    final = "done" if rc == 0 else "failed"
    write_status(
        tenant_dir,
        EstStatus(
            state=final,
            pid=handle.popen.pid,
            started=started,
            ended=_now_iso(),
            exit_code=rc,
        ),
    )
    ESTIMATES.pop(slug, None)


def start_estimate(
    *,
    tenants_root: Path,
    slug: str,
    repo_root: Path,
    venv_python: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    cmd: list[str] | None = None,
) -> EstStatus:
    """Launch the estimate worker for one tenant; EstError on refusal."""
    tenant_dir = Path(tenants_root) / slug
    with START_LOCK:  # shared with start_run: guard -> spawn must be atomic across both paths
        if effective_status(tenant_dir).state == "estimating":
            raise EstError("already-estimating", f"tenant {slug} is already estimating")
        if runner.effective_status(tenant_dir).state == "running":
            raise EstError("run-active", f"tenant {slug} has a run in progress")

        date_env = runner._date_env(start_date, end_date)  # validate before any state change
        started = _now_iso()
        write_status(tenant_dir, EstStatus(state="estimating", started=started))

        env = os.environ | {
            "DLT_HOME": str(tenant_dir),
            "PYTHONPATH": str(repo_root),
        } | date_env
        command = cmd or DEFAULT_CMD or [str(venv_python), "-m", "console.estimate_worker"]

        try:
            with (tenant_dir / LOG_FILE).open("w") as log_fh:  # truncate estimate.log at launch
                popen = subprocess.Popen(
                    command,
                    cwd=str(tenant_dir),
                    env=env,
                    stdout=log_fh,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
        except OSError:
            write_status(
                tenant_dir,
                EstStatus(state="failed", started=started, ended=_now_iso(), reason="spawn-failed"),
            )
            raise

        # The pid status is written before the watcher starts, so the watcher can
        # never be overtaken and leave a stale "estimating" status behind.
        running = EstStatus(state="estimating", pid=popen.pid, started=started)
        write_status(tenant_dir, running)
        handle = EstHandle(popen=popen)
        ESTIMATES[slug] = handle

    threading.Thread(
        target=_watch, args=(slug, tenant_dir, handle, started), name=f"estimate-watch-{slug}", daemon=True
    ).start()
    return running
