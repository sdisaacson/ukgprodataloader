from datetime import datetime, timezone
import sqlite3
from typing import Any, Optional
import dlt


def extract_job_metrics(
    pipeline: dlt.Pipeline,
    load_info: Optional[Any] = None,
    stage_name: Optional[str] = None,
) -> list[dict]:
    trace = pipeline.last_trace
    if not trace:
        return []

    rows = []

    for step in trace.steps:
        step_info = step.step_info
        row_counts = getattr(step_info, "row_counts", {}) or {}
        job_metrics = getattr(step_info, "job_metrics", {}) or {}

        rows.append({
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "pipeline_name": pipeline.pipeline_name,
            "stage_name": stage_name,
            "load_id": trace.transaction_id,
            "step": step.step,
            "started_at": step.started_at.isoformat() if step.started_at else None,
            "finished_at": step.finished_at.isoformat() if step.finished_at else None,
            "duration_sec": (step.finished_at - step.started_at).total_seconds() if step.finished_at else None,
            "has_exception": int(step.step_exception is not None),
            "exception": str(step.step_exception) if step.step_exception else None,
            "total_rows": sum(row_counts.values()) if isinstance(row_counts, dict) else 0,
            "job_count": len(job_metrics),
            "job_id": None,
            "job_state": None,
            "file_size_bytes": None,
        })

    if load_info and getattr(load_info, "load_packages", None):
        for package in load_info.load_packages:
            for state, jobs in package.jobs.items():
                for job in jobs:
                    rows.append({
                        "recorded_at": datetime.now(timezone.utc).isoformat(),
                        "pipeline_name": pipeline.pipeline_name,
                        "stage_name": stage_name or job.job_file_info.table_name,
                        "load_id": package.load_id,
                        "step": f"load_job:{job.job_file_info.table_name}",
                        "started_at": None,
                        "finished_at": None,
                        "duration_sec": job.elapsed,
                        "has_exception": int(state == "failed_jobs"),
                        "exception": job.failed_message,
                        "total_rows": None,
                        "job_count": 1,
                        "job_id": job.job_file_info.job_id(),
                        "job_state": state,
                        "file_size_bytes": job.file_size,
                    })

    return rows


def save_metrics_to_sqlite(rows: list[dict], db_path: str = "pipeline_metrics.sqlite") -> None:
    if not rows:
        return

      

with sqlite3.connect(db_path, timeout=10.0) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS job_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recorded_at TEXT NOT NULL,
                pipeline_name TEXT,
                stage_name TEXT,
                load_id TEXT,
                step TEXT,
                started_at TEXT,
                finished_at TEXT,
                duration_sec REAL,
                has_exception INTEGER,
                exception TEXT,
                total_rows INTEGER,
                job_count INTEGER,
                job_id TEXT,
                job_state TEXT,
                file_size_bytes INTEGER
            )
        """)

        # Auto-migrate existing table if stage_name column doesn't exist yet
        cols = {row[1] for row in conn.execute("PRAGMA table_info(job_metrics)").fetchall()}
        if "stage_name" not in cols:
            conn.execute("ALTER TABLE job_metrics ADD COLUMN stage_name TEXT")

        conn.executemany("""
            INSERT INTO job_metrics (
                recorded_at, pipeline_name, stage_name, load_id, step, started_at,
                finished_at, duration_sec, has_exception, exception,
                total_rows, job_count, job_id, job_state, file_size_bytes
            ) VALUES (
                :recorded_at, :pipeline_name, :stage_name, :load_id, :step, :started_at,
                :finished_at, :duration_sec, :has_exception, :exception,
                :total_rows, :job_count, :job_id, :job_state, :file_size_bytes
            )
        """, rows)
def record_pipeline_metrics(
    pipeline: dlt.Pipeline,
    load_info: Optional[Any] = None,
    stage_name: Optional[str] = None,
    db_path: str = "pipeline_metrics.sqlite",
) -> None:
    rows = extract_job_metrics(pipeline, load_info, stage_name=stage_name)
    save_metrics_to_sqlite(rows, db_path=db_path)
