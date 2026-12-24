# tests/console/test_joindata.py
"""joindata: python-joined Arrow tables (employees master, pay_events) with
per-tenant caches under <extracts_root>/<slug>/joined/."""

import os

import pyarrow as pa
import pytest

from console import joindata

TABLES = "data_extracts/ukg_extracts"


def _tables_dir(tmp_path):
    return tmp_path / "extracts" / "acme" / TABLES


def _seed(tables_dir, table, header, rows):
    d = tables_dir / table
    d.mkdir(parents=True, exist_ok=True)
    body = "".join(r + "\n" for r in rows)
    (d / f"{table}.csv").write_text(header + "\n" + body, encoding="utf-8")


def _seed_people(tables_dir):
    _seed(tables_dir, "person_details", "employee_id,first_name", ["E1,Ann"])


def _seed_employment(tables_dir):
    _seed(tables_dir, "employee_employment_details", "employee_id,company_id",
          ["E1,C1", "E2,C2"])


def _seed_register(tables_dir):
    _seed(tables_dir, "pay_register", "employee_id,pay_date,check_amount",
          ["E1,2026-01-15,100", "E2,2026-01-15,200"])


def _seed_deductions(tables_dir):
    _seed(tables_dir, "payroll_deductions_history",
          "employee_id,pay_date,benefit_amount",
          ["E1,2026-01-15,10", "E1,2026-01-15,20"])


def test_employees_outer_join_prefixed_columns(tmp_path):
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    _seed_employment(tables_dir)
    table = joindata._build_employees(tables_dir)
    assert table.num_rows == 2  # E2 has employment but no person row (outer)
    names = table.column_names
    assert names.count("employee_id") == 1
    assert "person__first_name" in names
    assert "employment__company_id" in names
    assert len(names) == len(set(names))  # no duplicate field names
    # value spot-check: the E2 row keeps its employment company, null person
    row = table.to_pylist()[1]
    assert row["employee_id"] == "E2"
    assert row["employment__company_id"] == "C2"
    assert row["person__first_name"] is None


def test_pay_events_multiplies_per_deduction(tmp_path):
    tables_dir = _tables_dir(tmp_path)
    _seed_register(tables_dir)
    _seed_deductions(tables_dir)
    table = joindata._build_pay_events(tables_dir)
    assert table.num_rows == 3  # E1 x 2 deductions, E2 register-only
    names = table.column_names
    assert names.count("employee_id") == 1 and names.count("pay_date") == 1
    assert "register__check_amount" in names
    assert "deductions__benefit_amount" in names
    e2 = next(r for r in table.to_pylist() if r["employee_id"] == "E2")
    assert e2["register__check_amount"] == "200"
    assert e2["deductions__benefit_amount"] is None


def test_all_columns_are_strings(tmp_path):
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    _seed_employment(tables_dir)
    _seed_register(tables_dir)
    _seed_deductions(tables_dir)
    for built in (joindata._build_employees(tables_dir),
                  joindata._build_pay_events(tables_dir)):
        assert all(f.type == pa.string() for f in built.schema)


def test_missing_sources_are_skipped(tmp_path):
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    table = joindata._build_employees(tables_dir)
    assert table.num_rows == 1
    assert "person__first_name" in table.column_names


def test_no_sources_builds_nothing(tmp_path):
    extracts_root = tmp_path / "extracts"
    assert joindata.refresh(extracts_root, "acme") == []
    assert not list(joindata.joined_dir(extracts_root, "acme").glob("*.arrow"))


def test_cache_written_and_reused_until_source_changes(tmp_path):
    extracts_root = tmp_path / "extracts"
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    _seed_employment(tables_dir)

    first = joindata.refresh(extracts_root, "acme")
    assert [e["name"] for e in first] == ["employees"]
    cache = joindata.cache_path(extracts_root, "acme", "employees")
    assert cache.is_file()
    mtime1 = cache.stat().st_mtime
    entry = first[0]
    assert entry["rows"] == 2 and entry["cols"] == len(
        pa.ipc.open_file(cache).schema)
    assert entry["built_at"] == pytest.approx(mtime1)
    assert entry["stale"] is False

    joindata.refresh(extracts_root, "acme")  # unchanged sources: reuse
    assert cache.stat().st_mtime == mtime1

    os.utime(tables_dir / "person_details" / "person_details.csv",
             (mtime1 + 10, mtime1 + 10))
    joindata.refresh(extracts_root, "acme")  # newer source: rebuild
    assert cache.stat().st_mtime != mtime1
    assert joindata.refresh(extracts_root, "acme")[0]["stale"] is False


def test_cache_path_allowlist(tmp_path):
    root = tmp_path / "extracts"
    good = joindata.cache_path(root, "acme", "employees")
    assert good is not None and good.parent == joindata.joined_dir(root, "acme")
    assert good.name == "employees.arrow"
    assert joindata.cache_path(root, "acme", "../x") is None
    assert joindata.cache_path(root, "acme", "raw:pay_register") is None
    assert joindata.cache_path(root, "acme", "pay_register") is None
