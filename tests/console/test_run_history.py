"""Run history: the runner archives finished runs to runs.jsonl; readers
get newest-first history and tolerate corrupt lines."""

import json
from datetime import datetime, timezone

from console.runner import (
    RunHandle,
    RunStatus,
    _watch,
    archive_run,
    effective_status,
    read_runs,
    write_status,
)


def _status(**kw) -> RunStatus:
    base = dict(state="done", started="2026-12-23T10:00:00+00:00",
                ended="2026-12-23T10:05:00+00:00", exit_code=0,
                start_date="2026-12-01", end_date="2026-12-15")
    base.update(kw)
    return RunStatus(**base)


class _FakePopen:
    def __init__(self, code=0):
        self.pid = 4242
        self._code = code

    def poll(self):
        return self._code


def test_watch_finalize_appends_exactly_one_line(tmp_path):
    _watch("t", tmp_path, RunHandle(popen=_FakePopen(0)),
           "2026-12-23T10:00:00+00:00", "2026-12-01", "2026-12-15", None)
    lines = (tmp_path / "runs.jsonl").read_text().strip().split("\n")
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["state"] == "done" and rec["exit_code"] == 0
    assert rec["start_date"] == "2026-12-01" and rec["end_date"] == "2026-12-15"
    assert rec["started"] == "2026-12-23T10:00:00+00:00"


def test_cancelled_run_archived_with_reason(tmp_path):
    handle = RunHandle(popen=_FakePopen(0), cancelled=True)
    _watch("t", tmp_path, handle, "2026-12-23T10:00:00+00:00", None, None, None)
    rec = json.loads((tmp_path / "runs.jsonl").read_text().strip())
    assert rec["state"] == "cancelled" and rec["reason"] == "cancelled"


def test_read_runs_newest_first_skips_corrupt(tmp_path):
    archive_run(tmp_path, _status(state="done"))
    (tmp_path / "runs.jsonl").open("a").write("{not json\n")
    archive_run(tmp_path, _status(state="failed", exit_code=1,
                                  ended="2026-12-23T11:00:00+00:00"))
    runs = read_runs(tmp_path)
    assert [r["state"] for r in runs] == ["failed", "done"]
    assert runs[0]["ended"] == "2026-12-23T11:00:00+00:00"


def test_read_runs_missing_file(tmp_path):
    assert read_runs(tmp_path) == []


def test_restart_finalize_also_archives(tmp_path):
    write_status(tmp_path, RunStatus(state="running", pid=999999,
                                     started="2026-12-23T10:00:00+00:00",
                                     start_date="2026-12-01", end_date="2026-12-15"))
    now = datetime.now(timezone.utc)
    effective_status(tmp_path)
    recs = read_runs(tmp_path)
    assert len(recs) == 1 and recs[0]["state"] == "failed"
    assert recs[0]["reason"] == "app-restarted"
    assert recs[0]["ended"] >= "2026"
    _ = now


def test_read_runs_tolerates_unreadable(tmp_path):
    """An unreadable runs.jsonl reads as no history, not a 500."""
    f = tmp_path / "runs.jsonl"
    f.write_text('{"state": "done"}\n', encoding="utf-8")
    f.chmod(0o000)
    try:
        assert read_runs(tmp_path) == []
    finally:
        f.chmod(0o644)
