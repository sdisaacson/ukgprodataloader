"""read_milestones: windowing by run start, dedupe by stage, malformed-row tolerance."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from console.runner import read_milestones
from metrics_logger import save_metrics_to_sqlite

DB = "pipeline_metrics.sqlite"


def _row(stage: str, recorded_at: str) -> dict:
    """One full job_metrics row the way the pipeline writes them."""
    return {
        "recorded_at": recorded_at,
        "pipeline_name": "ukg_extracts_pipeline",
        "stage_name": stage,
        "load_id": "pkg-1",
        "step": "extract",
        "started_at": None,
        "finished_at": None,
        "duration_sec": 1.0,
        "has_exception": 0,
        "exception": None,
        "total_rows": 1,
        "job_count": 1,
        "job_id": None,
        "job_state": None,
        "file_size_bytes": None,
    }


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def test_no_db_returns_none(tmp_path):
    assert read_milestones(tmp_path, _iso(datetime.now(timezone.utc))) is None


def test_none_started_returns_none(tmp_path):
    save_metrics_to_sqlite([_row("paygroup_payperiods", _iso(datetime.now(timezone.utc)))],
                           db_path=str(tmp_path / DB))
    assert read_milestones(tmp_path, None) is None


def test_rows_before_window_are_excluded(tmp_path):
    now = datetime.now(timezone.utc)
    save_metrics_to_sqlite([_row("old_stage", _iso(now - timedelta(hours=2)))],
                           db_path=str(tmp_path / DB))
    assert read_milestones(tmp_path, _iso(now - timedelta(hours=1))) is None


def test_window_counts_distinct_stages_and_finds_last(tmp_path):
    now = datetime.now(timezone.utc)
    rows = [
        _row("paygroup_payperiods", _iso(now - timedelta(minutes=10))),
        # both row kinds of one stage share stage_name -> counted once
        {**_row("company_pay_statements", _iso(now - timedelta(minutes=5))), "step": "extract", "load_id": None},
        {**_row("company_pay_statements", _iso(now - timedelta(minutes=4, seconds=30))),
         "step": "load_job:company_pay_statements", "load_id": None},
        _row("pay_register", _iso(now - timedelta(minutes=1))),
    ]
    save_metrics_to_sqlite(rows, db_path=str(tmp_path / DB))
    m = read_milestones(tmp_path, _iso(now - timedelta(hours=1)))
    assert m["count"] == 3
    assert m["last_stage"] == "pay_register"
    assert m["last_at"] == _iso(now - timedelta(minutes=1))
    assert m["failed_stage"] is None


def test_failed_stage_is_not_counted_as_done(tmp_path):
    """A stage whose trace rows carry has_exception=1 failed; it must surface
    as failed_stage, never inflate the done count or become last_stage."""
    now = datetime.now(timezone.utc)
    rows = [
        _row("paygroup_payperiods", _iso(now - timedelta(minutes=10))),
        _row("pay_register", _iso(now - timedelta(minutes=8))),
        _row("payroll_deductions_history", _iso(now - timedelta(minutes=6))),
        # the failing stage: same stage_name, exception row only
        {**_row("employee_employment_details", _iso(now - timedelta(minutes=2))),
         "has_exception": 1, "exception": "run stage pay_register first"},
    ]
    save_metrics_to_sqlite(rows, db_path=str(tmp_path / DB))
    m = read_milestones(tmp_path, _iso(now - timedelta(hours=1)))
    assert m["count"] == 3
    assert m["failed_stage"] == "employee_employment_details"
    assert m["last_stage"] == "payroll_deductions_history"


def test_second_run_window_hides_previous_run(tmp_path):
    now = datetime.now(timezone.utc)
    save_metrics_to_sqlite([_row("pay_register", _iso(now - timedelta(hours=3)))],
                           db_path=str(tmp_path / DB))
    m = read_milestones(tmp_path, _iso(now - timedelta(minutes=5)))
    assert m is None


def test_malformed_recorded_at_is_skipped(tmp_path):
    now = datetime.now(timezone.utc)
    rows = [
        _row("paygroup_payperiods", _iso(now - timedelta(minutes=2))),
        _row("garbage_stage", "not-a-timestamp"),
    ]
    save_metrics_to_sqlite(rows, db_path=str(tmp_path / DB))
    m = read_milestones(tmp_path, _iso(now - timedelta(hours=1)))
    assert m["count"] == 1
    assert m["last_stage"] == "paygroup_payperiods"


def test_naive_started_is_treated_as_utc_not_a_crash(tmp_path):
    """A run.status written without a tz offset must degrade to a working window,
    never a TypeError from comparing naive and aware datetimes."""
    now = datetime.now(timezone.utc)
    save_metrics_to_sqlite([_row("pay_register", _iso(now - timedelta(minutes=2)))],
                           db_path=str(tmp_path / DB))
    m = read_milestones(tmp_path, (now - timedelta(hours=1)).replace(tzinfo=None).isoformat())
    assert m is not None
    assert m["count"] == 1
    assert m["last_stage"] == "pay_register"
