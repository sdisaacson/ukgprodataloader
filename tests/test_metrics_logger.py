# tests/test_metrics_logger.py
"""save_metrics_to_sqlite must round-trip rows and be callable repeatedly."""

import sqlite3

from metrics_logger import save_metrics_to_sqlite


def _sample_row() -> dict:
    return {
        "recorded_at": "2026-01-01T00:00:00+00:00",
        "pipeline_name": "p",
        "stage_name": "pay_register",
        "load_id": "load-1",
        "step": "extract",
        "started_at": None,
        "finished_at": None,
        "duration_sec": 1.5,
        "has_exception": 0,
        "exception": None,
        "total_rows": 3,
        "job_count": 1,
        "job_id": None,
        "job_state": None,
        "file_size_bytes": None,
    }


def test_save_metrics_to_sqlite_roundtrip(tmp_path):
    db = tmp_path / "m.sqlite"
    save_metrics_to_sqlite([_sample_row()], db_path=str(db))
    save_metrics_to_sqlite([_sample_row()], db_path=str(db))  # schema path re-runs

    with sqlite3.connect(db) as conn:
        count = conn.execute("SELECT COUNT(*) FROM job_metrics").fetchone()[0]
        stage = conn.execute("SELECT stage_name FROM job_metrics LIMIT 1").fetchone()[0]
    assert count == 2
    assert stage == "pay_register"
