"""parse_run_log: stage markers and per-request lines from run.log become
per-stage request counts and employee-id sets."""

import json
from datetime import datetime, timedelta

from console import runprogress
from console.runprogress import parse_run_log
from console.runner import RunStatus, read_status, write_status
from metrics_logger import save_metrics_to_sqlite

LOG = """\
=== stage: paygroup_payperiods -> csv
GET payroll/v1/paygroup-payperiods?page=1&per_Page=1000 -> 200 (120ms)
GET payroll/v1/paygroup-payperiods?page=2&per_Page=1000 -> 200 (95ms)
=== stage: company_pay_statements -> jsonl
POST payroll/v1/companies/pay-statements -> 200 (300ms)
=== stage: pay_register -> csv
GET payroll/v1/pay-register?payDate=2026-12-15T00%3A00%3A00.000Z&per_Page=1000&page=1 -> 200 (200ms)
=== stage: employee_employment_details -> csv
GET personnel/v1/employee-employment-details?employeeId=e1&per_Page=1000 -> 200 (50ms)
GET personnel/v1/employee-employment-details?employeeID=e2&per_Page=1000 -> 200 (61ms)
GET personnel/v1/employee-employment-details?employeeId=e1&per_Page=1000 -> 404 (12ms)
"""


def test_stages_in_order_and_current():
    parsed = parse_run_log(LOG)
    assert parsed["stages"] == ["paygroup_payperiods", "company_pay_statements",
                                "pay_register", "employee_employment_details"]
    assert parsed["current_stage"] == "employee_employment_details"


def test_request_counts_per_stage():
    parsed = parse_run_log(LOG)
    assert parsed["requests"] == {
        "paygroup_payperiods": 2,
        "company_pay_statements": 1,
        "pay_register": 1,
        "employee_employment_details": 3,
    }


def test_employee_ids_both_casings_deduped():
    parsed = parse_run_log(LOG)
    ids = parsed["employee_ids"]["employee_employment_details"]
    assert ids == {"e1", "e2"}


def test_no_markers_returns_empty_shape():
    parsed = parse_run_log("POST payroll/v1/companies/pay-statements -> 200 (5ms)\n")
    assert parsed == {"stages": [], "current_stage": None,
                      "requests": {}, "employee_ids": {}}


def test_truncated_marker_ignored():
    parsed = parse_run_log(LOG + "=== stage: pay_regis")
    assert parsed["current_stage"] == "employee_employment_details"
    assert parsed["stages"][-1] == "employee_employment_details"


# ---------------------------------------------------------------------------
# build_progress: merge status + log + metrics + window-matched estimate
# ---------------------------------------------------------------------------

STARTED = "2026-12-23T10:00:00+00:00"

ESTIMATE = {
    "api_requests": 10,
    "calendar": {"rows_total": 400, "pages": 2, "in_range_pay_dates": 1,
                 "in_range_pay_groups": ["ALPHA"], "all_pay_groups": ["ALPHA", "BETA"]},
    "pay_statements": {"groups": [{"pay_group": "ALPHA", "rows": 10, "pages": 4}],
                       "empty_groups": ["BETA"], "rows_total": 10},
    "pay_register": {"rows": 5, "pages": 1, "unique_employees": 2},
    "payroll_deductions": {"rows": 5},
    "employee_files": {"minimum_rows": 2,
                       "files": ["employee_employment_details", "employee_job_history_details",
                                 "employee_compensation_details", "person_details",
                                 "employee_demographic_details", "employee_education"]},
}

LIVE_LOG = """\
=== stage: paygroup_payperiods -> csv
GET payroll/v1/paygroup-payperiods?page=1&per_Page=1000 -> 200 (120ms)
GET payroll/v1/paygroup-payperiods?page=2&per_Page=1000 -> 200 (95ms)
=== stage: company_pay_statements -> jsonl
POST payroll/v1/companies/pay-statements -> 200 (300ms)
POST payroll/v1/companies/pay-statements -> 200 (280ms)
POST payroll/v1/companies/pay-statements -> 200 (310ms)
POST payroll/v1/companies/pay-statements -> 200 (290ms)
=== stage: pay_register -> csv
GET payroll/v1/pay-register?payDate=2026-12-15T00%3A00%3A00.000Z&per_Page=1000&page=1 -> 200 (200ms)
=== stage: employee_employment_details -> csv
GET personnel/v1/employee-employment-details?employeeId=e1&per_Page=1000 -> 200 (50ms)
GET personnel/v1/employee-employment-details?employeeId=e2&per_Page=1000 -> 200 (50ms)
=== stage: employee_job_history_details -> csv
GET personnel/v1/employee-job-history-details?employeeId=e1&per_Page=1000 -> 200 (40ms)
"""


def _metric_row(stage, recorded_at, duration=5.0, rows=400, exception=0):
    return {"recorded_at": recorded_at, "pipeline_name": "ukg_extracts_pipeline",
            "stage_name": stage, "load_id": "pkg-1", "step": "extract",
            "started_at": recorded_at, "finished_at": None,
            "duration_sec": duration, "has_exception": exception, "exception": None,
            "total_rows": rows, "job_count": 1, "job_id": None, "job_state": None,
            "file_size_bytes": None}


def _setup(td, log=LIVE_LOG, estimate=ESTIMATE, est_window=("2026-12-01", "2026-12-15"),
           done_stages=("paygroup_payperiods", "company_pay_statements", "pay_register",
                        "employee_employment_details")):
    write_status(td, RunStatus(state="running", started=STARTED,
                               start_date="2026-12-01", end_date="2026-12-15"))
    (td / "run.log").write_text(log)
    if estimate is not None:
        report = {**estimate, "start_date": est_window[0], "end_date": est_window[1]}
        (td / "estimate.json").write_text(json.dumps(report))
    base = datetime.fromisoformat(STARTED)
    rows = [_metric_row(s, (base + timedelta(minutes=i + 1)).isoformat())
            for i, s in enumerate(done_stages)]
    if rows:
        save_metrics_to_sqlite(rows, db_path=str(td / "pipeline_metrics.sqlite"))


def test_current_stage_gets_exact_percent_from_first_employee_stage(tmp_path):
    _setup(tmp_path)
    p = runprogress.build_progress(tmp_path, read_status(tmp_path))
    job = p["per_stage"]["employee_job_history_details"]
    assert job["state"] == "running"
    assert job["done"] == 1 and job["total"] == 2      # exact: employment saw e1+e2
    assert job["percent"] == 50.0
    assert p["current_stage"] == "employee_job_history_details"


LOG_AT_EMPLOYMENT = LIVE_LOG.split("=== stage: employee_job_history_details")[0]
LOG_AT_REGISTER = LIVE_LOG.split("=== stage: employee_employment_details")[0]


def test_first_employee_stage_running_uses_estimate_total(tmp_path):
    _setup(tmp_path, log=LOG_AT_EMPLOYMENT,
           done_stages=("paygroup_payperiods", "company_pay_statements",
                        "pay_register"))
    p = runprogress.build_progress(tmp_path, read_status(tmp_path))
    emp = p["per_stage"]["employee_employment_details"]
    assert emp["state"] == "running"
    assert emp["done"] == 2 and emp["total"] == 2      # estimate minimum_rows
    assert emp["phase"] == "writing files" and emp["percent"] == 99.0


def test_window_mismatch_means_no_totals(tmp_path):
    _setup(tmp_path, log=LOG_AT_REGISTER, est_window=("2026-11-01", "2026-11-15"),
           done_stages=("paygroup_payperiods", "company_pay_statements"))
    p = runprogress.build_progress(tmp_path, read_status(tmp_path))
    reg = p["per_stage"]["pay_register"]
    assert reg["state"] == "running" and reg["done"] == 1
    assert reg["total"] is None and reg["percent"] is None


def test_missing_estimate_degrades(tmp_path):
    _setup(tmp_path, log=LOG_AT_REGISTER, estimate=None,
           done_stages=("paygroup_payperiods", "company_pay_statements"))
    p = runprogress.build_progress(tmp_path, read_status(tmp_path))
    reg = p["per_stage"]["pay_register"]
    assert reg["total"] is None and reg["percent"] is None and reg["done"] == 1


def test_done_stages_carry_metrics_facts(tmp_path):
    _setup(tmp_path)
    p = runprogress.build_progress(tmp_path, read_status(tmp_path))
    cal = p["per_stage"]["paygroup_payperiods"]
    assert cal["state"] == "done" and cal["duration_sec"] == 5.0
    assert cal["rows"] == 400 and cal["percent"] == 100.0
    stmt = p["per_stage"]["company_pay_statements"]
    assert stmt["state"] == "done" and stmt["done"] == 4 and stmt["total"] == 5


def test_pending_stages_present_for_all_ten(tmp_path):
    _setup(tmp_path)
    p = runprogress.build_progress(tmp_path, read_status(tmp_path))
    assert len(p["per_stage"]) == 10
    assert p["per_stage"]["employee_education"]["state"] == "pending"


def test_build_progress_tolerates_unreadable_log(tmp_path):
    """An unreadable run.log must not break progress assembly."""
    log = tmp_path / "run.log"
    log.write_text("=== stage: paygroup_payperiods -> csv\n", encoding="utf-8")
    log.chmod(0o000)
    try:
        progress = runprogress.build_progress(tmp_path, None)
    finally:
        log.chmod(0o644)
    assert progress["per_stage"]["paygroup_payperiods"]["state"] == "pending"
    assert progress["per_stage"]["paygroup_payperiods"]["done"] is None
