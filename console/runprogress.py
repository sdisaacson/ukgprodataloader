"""Live run progress from artifacts the pipeline already writes (approach A).

`parse_run_log` reads run.log text: `=== stage: <name> -> <fmt>` markers and
the one-line-per-response trace `METHOD path?query -> status (msms)` become
per-stage request counts and employee-id sets. No pipeline changes; the log
grammar is the pipeline's own print format."""

import re
import sqlite3
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote

STAGE_MARKER = re.compile(r"^=== stage: ([a-z_]+) -> ")
REQUEST_LINE = re.compile(r"^(GET|POST) (\S+) -> \d+ \(\d+ms\)")
EMPLOYEE_ID = re.compile(r"[?&]employee[iI][dD]=([^&\s]+)")

# canonical stage order (the pipeline's STAGES tuple); per-stage rows render
# in this order with these exact names as keys
PIPELINE_STAGES = (
    "paygroup_payperiods",
    "company_pay_statements",
    "pay_register",
    "payroll_deductions_history",
    "employee_employment_details",
    "employee_job_history_details",
    "employee_compensation_details",
    "person_details",
    "employee_demographic_details",
    "employee_education",
)
EMPLOYEE_STAGES = PIPELINE_STAGES[4:]

LOG_CAP_BYTES = 2_000_000


def _read_log(tenant_dir: Path) -> str:
    try:
        data = (Path(tenant_dir) / "run.log").read_bytes()
    except (FileNotFoundError, NotADirectoryError):
        return ""
    return data[-LOG_CAP_BYTES:].decode("utf-8", errors="replace")


def _metric_facts(tenant_dir: Path, started: str | None) -> dict:
    """Per-stage facts from job_metrics rows recorded since `started` (all
    rows when started is None): the latest extract-step row carries
    duration/rows, the latest failed row marks the stage failed."""
    try:
        conn = sqlite3.connect(Path(tenant_dir) / "pipeline_metrics.sqlite",
                               timeout=5.0)
    except sqlite3.Error:
        return {}
    try:
        rows = conn.execute(
            "SELECT stage_name, recorded_at, has_exception, exception, "
            "total_rows, duration_sec, started_at, step FROM job_metrics"
        ).fetchall()
    except sqlite3.Error:
        return {}
    finally:
        conn.close()
    facts: dict = {}
    start_dt = None
    if started:
        try:
            start_dt = datetime.fromisoformat(started)
        except ValueError:
            start_dt = None
    for stage, recorded_at, has_exc, exc, rows, duration, started_at, step in rows:
        if not stage:
            continue
        try:
            at = datetime.fromisoformat(recorded_at)
        except (TypeError, ValueError):
            continue
        if start_dt and at < start_dt:
            continue
        fact = facts.setdefault(stage, {})
        if has_exc:
            if "failed_at" not in fact or at > fact["failed_at"]:
                fact["failed_at"] = at
                fact["exception"] = exc
            continue
        if step != "extract":
            continue  # load_job rows duplicate the stage without timing
        if "recorded_at" not in fact or at > fact["recorded_at"]:
            fact.update({"recorded_at": at, "rows": rows,
                         "duration_sec": duration, "started_at": started_at})
    return facts


def _estimate_totals(tenant_dir: Path, status) -> dict | None:
    """Per-stage request totals from estimate.json, only when the estimate's
    stamped window equals the run's resolved Start/Stop days."""
    from console.estimate import read_report

    if status is None or not status.start_date or not status.end_date:
        return None
    report = read_report(tenant_dir)
    if not report:
        return None
    if (report.get("start_date") != status.start_date
            or report.get("end_date") != status.end_date):
        return None
    calendar = report.get("calendar") or {}
    statements = report.get("pay_statements") or {}
    employees = (report.get("employee_files") or {}).get("minimum_rows")
    register = report.get("pay_register") or {}
    return {
        "paygroup_payperiods": calendar.get("pages"),
        "company_pay_statements": (sum(g.get("pages") or 0
                                       for g in statements.get("groups") or [])
                                   + len(statements.get("empty_groups") or [])),
        "pay_register": register.get("pages"),
        "payroll_deductions_history": calendar.get("in_range_pay_dates"),
        **{stage: employees for stage in EMPLOYEE_STAGES},
    }


def build_progress(tenant_dir: Path, status) -> dict:
    """Merge run status, run.log request counts, metrics facts and the
    window-matched estimate into per-stage progress. Percent appears only
    with a known total (estimate match or the first employee stage's exact
    id count); otherwise done-counts stand alone."""
    tenant_dir = Path(tenant_dir)
    parsed = parse_run_log(_read_log(tenant_dir))
    facts = _metric_facts(tenant_dir, status.started if status else None)
    totals = _estimate_totals(tenant_dir, status)
    running = status is None or status.state == "running"

    # exact employee total: the first employee stage that finished with ids
    # seen in the log fixes how many employees every later stage fetches
    exact_employees = None
    first_stage = None
    for stage in parsed["stages"]:
        if stage in EMPLOYEE_STAGES:
            if first_stage is None:
                first_stage = stage
            fact = facts.get(stage) or {}
            ids = parsed["employee_ids"].get(stage) or set()
            if exact_employees is None and stage != parsed["current_stage"] \
                    and "exception" not in fact and fact and ids:
                exact_employees = len(ids)

    per_stage = {}
    for stage in PIPELINE_STAGES:
        fact = facts.get(stage) or {}
        entry = {"state": "pending", "done": None, "total": None,
                 "percent": None, "phase": None, "rows": None,
                 "duration_sec": None, "started_at": fact.get("started_at"),
                 "finished_at": None, "exception": fact.get("exception")}
        if "exception" in fact:
            entry["state"] = "failed"
            per_stage[stage] = entry
            continue
        if fact:
            entry["state"] = "done"
            entry["percent"] = 100.0
            entry["rows"] = fact.get("rows")
            entry["duration_sec"] = fact.get("duration_sec")
            entry["done"] = parsed["requests"].get(stage)
            entry["total"] = (totals or {}).get(stage) or entry["done"]
            per_stage[stage] = entry
            continue
        if running and stage == parsed["current_stage"]:
            entry["state"] = "running"
            done = parsed["requests"].get(stage, 0)
            entry["done"] = done
            total = totals.get(stage) if totals else None
            if stage in EMPLOYEE_STAGES and exact_employees is not None \
                    and stage != first_stage:
                total = exact_employees
            entry["total"] = total
            if total:
                entry["percent"] = 99.0 if done >= total else round(done / total * 100, 1)
                if done >= total:
                    entry["phase"] = "writing files"
            per_stage[stage] = entry
            continue
        per_stage[stage] = entry
    return {"current_stage": parsed["current_stage"] if running else None,
            "per_stage": per_stage}


def parse_run_log(text: str) -> dict:
    stages: list[str] = []
    requests: dict[str, int] = {}
    employee_ids: dict[str, set] = {}
    current = None
    for line in text.splitlines():
        marker = STAGE_MARKER.match(line)
        if marker:
            current = marker.group(1)
            if current not in requests:  # a stage marker appears once per run
                stages.append(current)
                requests[current] = 0
                employee_ids[current] = set()
            continue
        if not REQUEST_LINE.match(line) or current is None:
            continue
        requests[current] += 1
        for employee_id in EMPLOYEE_ID.findall(line):
            employee_ids[current].add(unquote(employee_id))
    return {"stages": stages, "current_stage": current,
            "requests": requests, "employee_ids": employee_ids}
