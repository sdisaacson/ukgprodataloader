"""Stage 2 direct writer: filenames, money types by depth, filesystem safety."""

import json
from pathlib import Path

import pytest

import ukg_extract_pipeline_dashboard as m


def test_pay_group_slug_keeps_case_and_neutralises_path_characters():
    assert m._pay_group_slug("SALW") == "SALW"
    assert "/" not in m._pay_group_slug("SAL/W")
    # must stay exactly one path component, never "." or ".."
    for hostile in ("SAL/W", "../../etc", "..", "../..", ""):
        slug = m._pay_group_slug(hostile)
        assert Path(slug).name == slug
        assert slug not in {".", ".."}
        assert slug != ""


def test_page_filename_sorts_lexically_in_request_order():
    names = [
        m._page_filename(1, "SALW", 1),
        m._page_filename(1, "SALW", 2),
        m._page_filename(2, "RETAIL", 1),
    ]
    assert names[0] == "company_pay_statements.00001.SALW.p0001.jsonl"
    assert sorted(names) == names  # group order, then page order


def test_stringify_top_level_money_keeps_types_by_depth():
    row = {
        "grosswagescurrent": 5026.2,
        "payrate": 0.0,
        "pretax": False,
        "city": "Toronto",
        "accruals": [{"amountcurrent": 5.76}],
    }
    out = m._stringify_top_level_money(row)
    assert out["grosswagescurrent"] == "5026.2"
    assert out["payrate"] == "0.0"
    assert out["pretax"] is False
    assert out["city"] == "Toronto"
    # nested money must stay numeric, and the nesting must not be flattened
    assert isinstance(out["accruals"][0]["amountcurrent"], float)
    assert out["accruals"][0]["amountcurrent"] == 5.76


def test_stringify_top_level_money_passes_through_none_and_strings():
    row = {"grosswagesytd": None, "netpayytd": "1234.50"}
    out = m._stringify_top_level_money(row)
    assert out["grosswagesytd"] is None
    assert out["netpayytd"] == "1234.50"


def test_write_page_writes_compact_one_object_per_line(tmp_path):
    rows = [{"a": 1}, {"b": "x"}]
    name = "company_pay_statements.00001.SALW.p0001.jsonl"
    size = m._write_page(tmp_path, name, rows)
    written = tmp_path / name
    # compact separators, one JSON object per line, trailing newline
    assert written.read_text(encoding="utf-8") == '{"a":1}\n{"b":"x"}\n'
    assert size == written.stat().st_size


def test_file_roundtrip_top_level_money_string_nested_money_number(tmp_path):
    """Spec: top-level money serializes as a string, nested money as a number."""
    row = {
        "grosswagescurrent": 5026.2,
        "accruals": [{"amountcurrent": 5.76}],
        "city": "Toronto",
    }
    name = "company_pay_statements.00001.SALW.p0001.jsonl"
    m._write_page(tmp_path, name, [m._stringify_top_level_money(row)])

    lines = (tmp_path / name).read_text(encoding="utf-8").splitlines()
    parsed = json.loads(lines[0])
    assert isinstance(parsed["grosswagescurrent"], str)
    assert parsed["grosswagescurrent"] == "5026.2"
    # the nested array must survive as a real list, not an escaped string
    assert isinstance(parsed["accruals"], list)
    assert isinstance(parsed["accruals"][0]["amountcurrent"], float)
    assert parsed["accruals"][0]["amountcurrent"] == 5.76
    assert parsed["city"] == "Toronto"


def test_clear_removes_pages_and_legacy_consolidated_file(tmp_path):
    page = tmp_path / "company_pay_statements.00001.SALW.p0001.jsonl"
    legacy = tmp_path / "company_pay_statements.jsonl"
    keep = tmp_path / "pay_register.csv"
    for path in (page, legacy, keep):
        path.write_text("x", encoding="utf-8")

    assert m._clear_pay_statement_files(tmp_path) == 2
    assert not page.exists()
    assert not legacy.exists()   # the glob alone would NOT match this name
    assert keep.exists()


def test_clear_tolerates_a_missing_directory(tmp_path):
    assert m._clear_pay_statement_files(tmp_path / "nope") == 0


class _FakeClient:
    """Yields pre-canned pages per pay group; records the bodies it was given."""

    def __init__(self, pages_by_group):
        self.pages_by_group = pages_by_group
        self.bodies = []

    def paginate(self, path, *, method, json, paginator):
        self.bodies.append(json)
        yield from self.pages_by_group[json["payGroup"]]


def _stage_two_env(monkeypatch, tmp_path, pages_by_group, pay_groups=("SALW",)):
    """Point the runner at tmp_path and a fake client; return (client, table_dir)."""
    client = _FakeClient(pages_by_group)
    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    monkeypatch.setattr(m, "_client", lambda: client)
    monkeypatch.setitem(m._CACHE, "pay_groups", list(pay_groups))
    return client, tmp_path / "ukg_extracts" / "company_pay_statements"


def test_run_writes_one_file_per_page(tmp_path, monkeypatch):
    _, table_dir = _stage_two_env(
        monkeypatch,
        tmp_path,
        {"SALW": [[{"grosswagescurrent": 1.5}], [{"grosswagescurrent": 2.5}]]},
    )
    summary = m._run_company_pay_statements()

    assert sorted(p.name for p in table_dir.glob("*.jsonl")) == [
        "company_pay_statements.00001.SALW.p0001.jsonl",
        "company_pay_statements.00001.SALW.p0002.jsonl",
    ]
    assert summary["pages"] == 2
    assert summary["rows"] == 2
    assert summary["bytes"] == sum(p.stat().st_size for p in table_dir.glob("*.jsonl"))


def test_trailing_empty_page_writes_no_file_and_leaves_no_gap(tmp_path, monkeypatch):
    """An exact multiple of per_Page makes the paginator probe an empty page."""
    _, table_dir = _stage_two_env(
        monkeypatch,
        tmp_path,
        {"SALW": [[{"grosswagescurrent": 1.5}], []], "RETAIL": [[{"grosswagescurrent": 9.5}]]},
        pay_groups=("SALW", "RETAIL"),
    )
    summary = m._run_company_pay_statements()

    # the empty page produced no file, and RETAIL (group 1, sorted first) and
    # SALW (group 2) each index by their own group, pages gapless within it
    assert sorted(p.name for p in table_dir.glob("*.jsonl")) == [
        "company_pay_statements.00001.RETAIL.p0001.jsonl",
        "company_pay_statements.00002.SALW.p0001.jsonl",
    ]
    assert summary["pages"] == 2


def test_shorter_rerun_leaves_no_stale_page_files(tmp_path, monkeypatch):
    """Spec: a rerun that produces fewer pages removes the stale page files."""
    client, table_dir = _stage_two_env(
        monkeypatch,
        tmp_path,
        {"SALW": [[{"grosswagescurrent": 1.5}], [{"grosswagescurrent": 2.5}]]},
    )
    m._run_company_pay_statements()
    stale = table_dir / "company_pay_statements.00001.SALW.p0002.jsonl"
    assert stale.exists()

    client.pages_by_group = {"SALW": [[{"grosswagescurrent": 3.5}]]}
    summary = m._run_company_pay_statements()

    # only the fresh single page survives, resequenced from 00001
    assert sorted(p.name for p in table_dir.glob("*.jsonl")) == [
        "company_pay_statements.00001.SALW.p0001.jsonl"
    ]
    assert summary["pages"] == 1


def test_missing_pay_groups_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    monkeypatch.setitem(m._CACHE, "pay_groups", None)
    with pytest.raises(RuntimeError, match="paygroup_payperiods"):
        m._run_company_pay_statements()


def test_api_failure_propagates(tmp_path, monkeypatch):
    class _Boom(_FakeClient):
        def paginate(self, path, *, method, json, paginator):
            raise RuntimeError("upstream 500")
            yield  # pragma: no cover

    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    monkeypatch.setattr(m, "_client", lambda: _Boom({}))
    monkeypatch.setitem(m._CACHE, "pay_groups", ["SALW"])
    with pytest.raises(RuntimeError, match="upstream 500"):
        m._run_company_pay_statements()


def test_request_bodies_ask_for_per_page_1000(tmp_path, monkeypatch):
    client, _ = _stage_two_env(
        monkeypatch,
        tmp_path,
        {"SALW": [[{"grosswagescurrent": 1.5}]]},
    )
    m._run_company_pay_statements()
    assert all(b["per_Page"] == 1000 for b in client.bodies)


def test_stage2_resource_body_asks_for_per_page_1000(monkeypatch):
    """The dlt resource body pins the literal too (production uses the direct runner)."""
    from dlt.common.pendulum import pendulum

    client = _FakeClient({"SALW": [[{"grosswagescurrent": 1.5}]]})
    monkeypatch.setattr(m, "_client", lambda: client)
    monkeypatch.setattr(
        m,
        "_range",
        lambda: (
            pendulum.parse("2026-11-19T00:00:00.000Z"),
            pendulum.parse("2026-12-19T23:59:59.000Z"),
        ),
    )
    monkeypatch.setitem(m._CACHE, "pay_groups", ["SALW"])

    rows = list(m.company_pay_statements())

    assert rows
    assert client.bodies
    assert all(b["per_Page"] == 1000 for b in client.bodies)


def test_concurrent_run_is_deterministic(tmp_path, monkeypatch):
    """Two runs over the same data produce byte-identical filenames and counters."""
    pages = {
        "SALW": [[{"grosswagescurrent": 1.5}], [{"grosswagescurrent": 2.5}]],
        "RETAIL": [[{"grosswagescurrent": 9.5}]],
    }

    def once():
        client, table_dir = _stage_two_env(
            monkeypatch, tmp_path, pages, pay_groups=("RETAIL", "SALW")
        )
        summary = m._run_company_pay_statements()
        return summary, sorted(p.name for p in table_dir.glob("*.jsonl"))

    first = once()
    second = once()
    assert first == second
    assert first[0]["pages"] == 3 and first[0]["rows"] == 3


def test_one_group_failing_fails_the_run(tmp_path, monkeypatch):
    class _HalfBoom(_FakeClient):
        def paginate(self, path, *, method, json, paginator):
            if json["payGroup"] == "RETAIL":
                raise RuntimeError("upstream 500")
            yield from self.pages_by_group[json["payGroup"]]

    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    monkeypatch.setattr(m, "_client", lambda: _HalfBoom({"SALW": [[{"a": 1}]]}))
    monkeypatch.setitem(m._CACHE, "pay_groups", ["RETAIL", "SALW"])
    with pytest.raises(RuntimeError, match="upstream 500"):
        m._run_company_pay_statements()


def test_metric_rows_satisfy_dashboard_aggregations():
    rows = m._pay_statement_metric_rows(
        {"pages": 3, "rows": 1500, "bytes": 4096}, duration_sec=12.5
    )
    assert {r["step"] for r in rows} == {"extract", "load_job:company_pay_statements"}
    # the dashboard sums total_rows only for step == "extract" ...
    assert sum(r["total_rows"] or 0 for r in rows if r["step"] == "extract") == 1500
    # ... and bytes only for steps starting with "load_job:"
    assert sum(
        r["file_size_bytes"] or 0 for r in rows if r["step"].startswith("load_job:")
    ) == 4096
    # a per-stage load_id would inflate df["load_id"].nunique()
    assert all(r["load_id"] is None for r in rows)
    assert all(r["stage_name"] == "company_pay_statements" for r in rows)


def test_metric_rows_are_bindable_by_sqlite(tmp_path):
    from metrics_logger import save_metrics_to_sqlite

    rows = m._pay_statement_metric_rows(
        {"pages": 1, "rows": 2, "bytes": 3}, duration_sec=1.0
    )
    # a partial dict raises sqlite3.ProgrammingError; this must not
    save_metrics_to_sqlite(rows, db_path=str(tmp_path / "m.sqlite"))
    assert (tmp_path / "m.sqlite").exists()


def test_metric_rows_flag_failure():
    rows = m._pay_statement_metric_rows(
        {"pages": 1, "rows": 2, "bytes": 3},
        duration_sec=1.0,
        failed=True,
        exception="upstream 500",
    )
    assert all(r["has_exception"] == 1 for r in rows)
    assert any(r["exception"] == "upstream 500" for r in rows)
    # a failed run must not claim its load job reached "loaded"
    load_rows = [r for r in rows if r["step"].startswith("load_job:")]
    assert all(r["job_state"] == "failed" for r in load_rows)

    # the non-failed case keeps job_state "loaded"
    ok_rows = m._pay_statement_metric_rows({"pages": 1, "rows": 2, "bytes": 3}, duration_sec=1.0)
    ok_load_rows = [r for r in ok_rows if r["step"].startswith("load_job:")]
    assert all(r["job_state"] == "loaded" for r in ok_load_rows)


def test_consolidate_skips_pay_statements_and_keeps_the_pages(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "_extract_root", lambda: tmp_path)
    table_dir = tmp_path / "ukg_extracts" / "company_pay_statements"
    table_dir.mkdir(parents=True)
    pages = [
        table_dir / "company_pay_statements.00001.SALW.p0001.jsonl",
        table_dir / "company_pay_statements.00002.SALW.p0002.jsonl",
    ]
    for page in pages:
        page.write_text('{"a":1}\n', encoding="utf-8")

    m.consolidate_all(stages=["company_pay_statements"])

    # not merged into one file, and critically not unlinked
    assert sorted(p.name for p in table_dir.glob("*")) == sorted(p.name for p in pages)


def test_load_all_dispatches_stage_two_without_pipeline_run(monkeypatch):
    seen = {}

    def fake_runner(*, progress=False):
        seen["progress"] = progress
        return {"pages": 2, "rows": 10, "bytes": 100}

    monkeypatch.setitem(m.DIRECT_STAGE_FUNCS, "company_pay_statements", fake_runner)
    monkeypatch.setattr(m.dlt, "pipeline", lambda **kwargs: object())
    monkeypatch.setattr(
        m, "save_metrics_to_sqlite", lambda rows, db_path=None: seen.setdefault("rows", rows)
    )

    m.load_all(stages=["company_pay_statements"])

    assert seen["progress"] is False
    assert seen["rows"]  # metrics were recorded for the direct stage


def test_direct_stage_records_failure_metrics_and_reraises(monkeypatch):
    seen = {}

    def boom(*, progress=False):
        raise RuntimeError("upstream 500")

    monkeypatch.setitem(m.DIRECT_STAGE_FUNCS, "company_pay_statements", boom)
    monkeypatch.setattr(
        m, "save_metrics_to_sqlite", lambda rows, db_path=None: seen.setdefault("rows", rows)
    )

    with pytest.raises(RuntimeError, match="upstream 500"):
        m._run_direct_stage("company_pay_statements")
    assert any(r["has_exception"] == 1 for r in seen["rows"])
