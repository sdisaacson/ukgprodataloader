"""Run lifecycle: guards, per-run config, subprocess launch, status finalization."""

import json
import os
import signal
import sqlite3
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from console.config import REPO_ROOT, VENV_PYTHON
from console.dltconfig import regenerate_config

GRACE_SECONDS = 10

STATUS_FILE = "run.status"
LOG_FILE = "run.log"
RUNS_FILE = "runs.jsonl"


def archive_run(tenant_dir: Path, status: "RunStatus") -> None:
    """Append one finished run to runs.jsonl (single-line write). Best-effort
    for callers: they must not let a history failure flip a run's outcome."""
    record = {
        "state": status.state,
        "started": status.started,
        "ended": status.ended,
        "exit_code": status.exit_code,
        "reason": status.reason,
        "start_date": status.start_date,
        "end_date": status.end_date,
    }
    with (Path(tenant_dir) / RUNS_FILE).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def read_runs(tenant_dir: Path, limit: int = 50) -> list[dict]:
    """Finished runs, newest first; corrupt lines are skipped, never raised."""
    try:
        text = (Path(tenant_dir) / RUNS_FILE).read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError, UnicodeDecodeError):
        return []
    runs: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec, dict):
            runs.append(rec)
    runs.reverse()
    return runs[:limit]


class RunError(Exception):
    """Refusal to start; reason in {"already-running", "cap", "not-running"}."""

    def __init__(self, reason: str, message: str | None = None):
        self.reason = reason
        super().__init__(message or reason)


@dataclass
class RunStatus:
    state: str
    pid: int | None = None
    started: str | None = None
    ended: str | None = None
    exit_code: int | None = None
    reason: str | None = None
    # ISO days of the range this run pulls (resolved, so defaults included);
    # None when the pipeline's own defaults applied (exactly one date given).
    start_date: str | None = None
    end_date: str | None = None

    def to_dict(self) -> dict:
        return {
            "state": self.state,
            "pid": self.pid,
            "started": self.started,
            "ended": self.ended,
            "exit_code": self.exit_code,
            "reason": self.reason,
            "start_date": self.start_date,
            "end_date": self.end_date,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RunStatus":
        return cls(
            state=data.get("state", "idle"),
            pid=data.get("pid"),
            started=data.get("started"),
            ended=data.get("ended"),
            exit_code=data.get("exit_code"),
            reason=data.get("reason"),
            start_date=data.get("start_date"),
            end_date=data.get("end_date"),
        )


@dataclass
class RunHandle:
    popen: subprocess.Popen
    cancelled: bool = False


# Live runs by slug; the watcher removes the entry when the run finalizes.
RUNS: dict[str, RunHandle] = {}

# Routes are sync `def` (FastAPI threadpool), so two concurrent POSTs could
# both pass start_run's guard before either writes "running"; the lock makes
# its guard -> RUNS-registration sequence atomic.
START_LOCK = threading.Lock()

# Task 9 route tests monkeypatch this to a stub command.
DEFAULT_CMD: list[str] | None = None


def read_status(tenant_dir: Path) -> RunStatus:
    """Read run.status; a missing or unparsable file reads as idle."""
    try:
        data = json.loads((Path(tenant_dir) / STATUS_FILE).read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, json.JSONDecodeError, UnicodeDecodeError):
        return RunStatus(state="idle")
    if not isinstance(data, dict):
        return RunStatus(state="idle")
    return RunStatus.from_dict(data)


def write_status(tenant_dir: Path, status: RunStatus) -> None:
    (Path(tenant_dir) / STATUS_FILE).write_text(
        json.dumps(status.to_dict(), indent=2) + "\n", encoding="utf-8"
    )


def log_tail(tenant_dir: Path, max_bytes: int = 8000) -> str:
    """Last max_bytes of run.log; empty string when there is no log yet."""
    try:
        data = (Path(tenant_dir) / LOG_FILE).read_bytes()
    except (FileNotFoundError, NotADirectoryError):
        return ""
    return data[-max_bytes:].decode("utf-8", errors="replace")


def read_milestones(tenant_dir: Path, started: str | None) -> dict | None:
    """Stages completed since `started`, from the tenant's metrics DB; None when unknown."""
    if started is None:
        return None
    try:
        start_dt = datetime.fromisoformat(started)
    except ValueError:
        return None
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=timezone.utc)
    try:
        conn = sqlite3.connect(Path(tenant_dir) / "pipeline_metrics.sqlite", timeout=5.0)
    except sqlite3.Error:
        return None
    try:
        rows = conn.execute(
            "SELECT DISTINCT stage_name, recorded_at, has_exception FROM job_metrics"
        ).fetchall()
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    seen: dict[str, datetime] = {}
    failed: dict[str, datetime] = {}
    for stage, recorded_at, has_exception in rows:
        if not stage:
            continue
        try:
            at = datetime.fromisoformat(recorded_at)
        except (TypeError, ValueError):
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        if at < start_dt:
            continue
        bucket = failed if has_exception else seen
        if stage not in bucket or at > bucket[stage]:
            bucket[stage] = at
    done = {s: t for s, t in seen.items() if s not in failed}
    if not done and not failed:
        return None
    last_stage, last_at = max(done.items(), key=lambda kv: kv[1]) if done else (None, None)
    failed_stage = max(failed.items(), key=lambda kv: kv[1])[0] if failed else None
    return {
        "count": len(done),
        "last_stage": last_stage,
        "last_at": last_at.isoformat() if last_at else None,
        "failed_stage": failed_stage,
    }


def pid_alive(pid: int | None) -> bool:
    if pid is None or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:  # alive but owned by someone else
        return True
    return True


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def effective_status(tenant_dir: Path) -> RunStatus:
    """read_status plus restart-safety: a "running" status whose pid is gone
    is finalized as failed/app-restarted and persisted."""
    status = read_status(tenant_dir)
    if status.state == "running" and (status.pid is None or not pid_alive(status.pid)):
        failed = RunStatus(
            state="failed",
            pid=status.pid,
            started=status.started,
            ended=_now_iso(),
            reason="app-restarted",
            start_date=status.start_date,
            end_date=status.end_date,
        )
        write_status(tenant_dir, failed)
        archive_run(tenant_dir, failed)
        return failed
    return status


def _iso_day(day: str) -> str:
    return date.fromisoformat(day).isoformat()


def _day_start(day: str) -> str:
    return f"{_iso_day(day)}T00:00:00.000Z"


def _day_end(day: str) -> str:
    return f"{_iso_day(day)}T23:59:59.000Z"


def _date_env(start_date: str | None, end_date: str | None) -> dict[str, str]:
    """START_DATE/END_DATE in UKG format; both, computed defaults, or neither."""
    if start_date and end_date:
        return {"START_DATE": _day_start(start_date), "END_DATE": _day_end(end_date)}
    if not start_date and not end_date:
        end = datetime.now(timezone.utc).date()
        start = end - timedelta(days=30)
        return {"START_DATE": _day_start(start.isoformat()), "END_DATE": _day_end(end.isoformat())}
    return {}  # a single omitted date takes the pipeline's own defaults


def _kill_group(pid: int, sig: int) -> None:
    """Signal a run's process group; already-dead or foreign groups are ignored."""
    try:
        os.killpg(os.getpgid(pid), sig)
    except (ProcessLookupError, PermissionError):
        pass


def _note_cancelled(tenant_dir: Path) -> None:
    """Mark the cancellation in run.log (spec Design §Cancel)."""
    with (Path(tenant_dir) / LOG_FILE).open("a", encoding="utf-8") as f:
        f.write(f"=== cancelled at {_now_iso()} ===\n")


def _count_rows(extracts_root: Path, slug: str) -> None:
    """Row-count manifest after a successful run; best-effort — a counting
    failure must never flip the run's final status."""
    try:
        from console import extractfiles  # lazy: keeps runner import-light

        extractfiles.write_row_counts(
            extractfiles.extract_tables_dir(extracts_root, slug)
        )
    except Exception as exc:
        print(f"row counts: {slug}: {type(exc).__name__}: {exc}", flush=True)


def _reconcile(extracts_root: Path, slug: str) -> None:
    """Cross-file reconciliation after a successful run; best-effort like
    _count_rows. Runs here on the watch thread so no API request ever pays
    the parse cost of large extracts (memory: unique keys only)."""
    try:
        from console import extractfiles, reconcile  # lazy: import-light runner

        tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
        if reconcile.reconciliation_stale(tables_dir):
            reconcile.write_reconciliation(tables_dir)
    except Exception as exc:
        print(f"reconciliation: {slug}: {type(exc).__name__}: {exc}", flush=True)


def _watch(
    slug: str,
    tenant_dir: Path,
    handle: RunHandle,
    started: str,
    start_date: str | None,
    end_date: str | None,
    extracts_root: Path | None = None,
) -> None:
    """Poll the run until exit, escalating a cancel to SIGKILL, then finalize."""
    try:
        deadline = None
        while True:
            rc = handle.popen.poll()
            if rc is not None:
                break
            if handle.cancelled:
                deadline = deadline or time.monotonic() + GRACE_SECONDS
                if time.monotonic() > deadline:
                    os.killpg(os.getpgid(handle.popen.pid), signal.SIGKILL)
            time.sleep(0.25)
        final = "cancelled" if handle.cancelled else ("done" if rc == 0 else "failed")
        if handle.cancelled:
            _note_cancelled(tenant_dir)
        if final == "done" and extracts_root is not None:
            _count_rows(extracts_root, slug)
            _reconcile(extracts_root, slug)
        write_status(
            tenant_dir,
            RunStatus(
                state=final,
                pid=handle.popen.pid,
                started=started,
                ended=_now_iso(),
                exit_code=rc,
                reason="cancelled" if final == "cancelled" else None,
                start_date=start_date,
                end_date=end_date,
            ),
        )
        archive_run(tenant_dir, read_status(tenant_dir))
        _backfill_estimate(slug, tenant_dir, start_date, end_date)
    finally:
        RUNS.pop(slug, None)


def _backfill_estimate(
    slug: str, tenant_dir: Path, start_date: str | None, end_date: str | None
) -> None:
    """After a run ends, make sure an estimate exists for its window: the next
    run over the same window then shows per-stage percentages. Fire-and-forget
    — a refusal (already estimating, a newer run active) or a spawn failure
    never touches the run's final state."""
    from console.estimate import EstError, has_window_report, start_estimate

    if not (start_date and end_date) or has_window_report(tenant_dir, start_date, end_date):
        return
    try:
        start_estimate(
            tenants_root=tenant_dir.parent,
            slug=slug,
            repo_root=REPO_ROOT,
            venv_python=VENV_PYTHON,
            start_date=start_date,
            end_date=end_date,
        )
    except (EstError, OSError):
        pass


def _finish_cancel(
    tenant_dir: Path,
    pid: int,
    started: str | None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> None:
    """Orphan cancel: after the grace period, SIGKILL the group and mark cancelled."""
    time.sleep(GRACE_SECONDS)
    _kill_group(pid, signal.SIGKILL)
    if read_status(tenant_dir).pid != pid:
        return  # a newer run owns this dir now; don't clobber its status
    _note_cancelled(tenant_dir)
    final = RunStatus(
        state="cancelled",
        pid=pid,
        started=started,
        ended=_now_iso(),
        reason="cancelled",
        start_date=start_date,
        end_date=end_date,
    )
    write_status(tenant_dir, final)
    archive_run(tenant_dir, final)
    _backfill_estimate(tenant_dir.name, tenant_dir, start_date, end_date)


def start_run(
    *,
    tenants_root: Path,
    slug: str,
    repo_root: Path,
    venv_python: Path,
    extracts_root: Path,
    start_date: str | None = None,
    end_date: str | None = None,
    cap: int = 2,
    cmd: list[str] | None = None,
) -> RunStatus:
    """Launch the pipeline for one tenant; RunError on already-running or cap."""
    tenant_dir = Path(tenants_root) / slug
    with START_LOCK:  # guard -> RUNS registration must be atomic (double-start TOCTOU)
        if effective_status(tenant_dir).state == "running":
            raise RunError("already-running", f"tenant {slug} is already running")
        # Lazy import: console.estimate imports runner at module top.
        from console.estimate import effective_status as _estimate_status

        if _estimate_status(tenant_dir).state == "estimating":
            raise RunError("estimate-active", f"an estimate is running for {slug}")
        from console import compress  # lazy: compress lazily imports runner in start_compress

        if compress.effective_status(tenant_dir).state == "running":
            raise RunError("compress-active", f"a compress job is active for {slug}")
        running_others = sum(
            1
            for entry in Path(tenants_root).iterdir()
            if entry.is_dir()
            and entry.name != slug
            and effective_status(entry).state == "running"
        )
        if running_others >= cap:
            raise RunError("cap", f"concurrency cap of {cap} running tenants reached")

        date_env = _date_env(start_date, end_date)  # validate before any state change
        start_day = date_env.get("START_DATE", "")[:10] or None
        end_day = date_env.get("END_DATE", "")[:10] or None
        started = _now_iso()
        regenerate_config(tenant_dir, extracts_root)
        write_status(
            tenant_dir,
            RunStatus(state="running", started=started, start_date=start_day, end_date=end_day),
        )

        env = os.environ | {
            "DLT_HOME": str(tenant_dir),
            "PYTHONPATH": str(repo_root),
        } | date_env
        command = cmd or DEFAULT_CMD or [str(venv_python), str(repo_root / "ukg_extract_pipeline_dashboard.py")]

        try:
            with (tenant_dir / LOG_FILE).open("w") as log_fh:  # truncate run.log at launch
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
                RunStatus(
                    state="failed",
                    started=started,
                    ended=_now_iso(),
                    reason="spawn-failed",
                    start_date=start_day,
                    end_date=end_day,
                ),
            )
            raise

        # The pid status is written before the watcher starts, so the watcher can
        # never be overtaken and leave a stale "running" status behind.
        running = RunStatus(
            state="running", pid=popen.pid, started=started, start_date=start_day, end_date=end_day
        )
        write_status(tenant_dir, running)
        handle = RunHandle(popen=popen)
        RUNS[slug] = handle

    threading.Thread(
        target=_watch,
        args=(slug, tenant_dir, handle, started, start_day, end_day, extracts_root),
        name=f"run-watch-{slug}",
        daemon=True,
    ).start()
    return running


def cancel_run(*, tenants_root: Path, slug: str) -> RunStatus:
    """Cancel a running run; SIGTERM its process group, escalating to SIGKILL."""
    tenant_dir = Path(tenants_root) / slug
    status = effective_status(tenant_dir)
    handle = RUNS.get(slug)
    if handle is not None:  # in-memory path: the watcher's poll loop escalates
        handle.cancelled = True
        _kill_group(handle.popen.pid, signal.SIGTERM)
        return read_status(tenant_dir)
    if status.state != "running" or status.pid is None or not pid_alive(status.pid):
        raise RunError("not-running", f"tenant {slug} is not running")
    # Orphan path: no handle (e.g. after a restart); finish the kill ourselves.
    _kill_group(status.pid, signal.SIGTERM)
    threading.Thread(
        target=_finish_cancel,
        args=(tenant_dir, status.pid, status.started, status.start_date, status.end_date),
        name=f"run-cancel-{slug}",
        daemon=True,
    ).start()
    return status
