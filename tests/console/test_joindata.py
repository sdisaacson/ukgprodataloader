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


def test_multi_row_sources_dedupe_to_one_row_per_employee(tmp_path):
    """education/job_history hold several records per employee; the employees
    master promises one row per employee (first record wins)."""
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    _seed(tables_dir, "employee_education", "employee_id,degree",
          ["E1,BA", "E1,MA", "E2,PHD"])
    table = joindata._build_employees(tables_dir)
    assert table.num_rows == 2  # one per employee, not one per degree
    degrees = {r["employee_id"]: r["education__degree"]
               for r in table.to_pylist()}
    assert degrees == {"E1": "BA", "E2": "PHD"}


def test_cache_served_after_sources_deleted(tmp_path):
    """Delivery deletes the raw CSVs; the joined caches must keep serving."""
    import shutil

    extracts_root = tmp_path / "extracts"
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    assert joindata.refresh(extracts_root, "acme")  # builds employees
    shutil.rmtree(tables_dir)
    entries = joindata.refresh(extracts_root, "acme")
    assert [e["name"] for e in entries] == ["employees"]
    assert entries[0]["rows"] == 1 and entries[0]["stale"] is False


def test_malformed_source_skipped_not_raised(tmp_path):
    """A source CSV without the join column is skipped; the listing degrades
    instead of erroring."""
    extracts_root = tmp_path / "extracts"
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    d = tables_dir / "employee_education"
    d.mkdir(parents=True)
    (d / "employee_education.csv").write_text(
        "garbage,not,a,schema\n1,2,3\n", encoding="utf-8")
    entries = joindata.refresh(extracts_root, "acme")
    assert [e["name"] for e in entries] == ["employees"]


def test_listing_survives_corrupt_or_unreadable_cache(tmp_path):
    """Rows/cols come from the build-time sidecar: the listing never parses
    the cache, so a corrupt or unreadable cache still lists."""
    extracts_root = tmp_path / "extracts"
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    first = joindata.refresh(extracts_root, "acme")
    cache = joindata.cache_path(extracts_root, "acme", "employees")
    cache.write_bytes(b"garbage, not arrow")
    os.chmod(cache, 0o000)
    try:
        again = joindata.refresh(extracts_root, "acme")
    finally:
        os.chmod(cache, 0o600)
    assert again[0]["rows"] == first[0]["rows"]
    assert again[0]["cols"] == first[0]["cols"]


def test_meta_sidecar_has_version_and_columns(tmp_path):
    import json

    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    extracts_root = tmp_path / "extracts"
    joindata.refresh(extracts_root, "acme")
    meta_path = joindata._meta_path(
        joindata.cache_path(extracts_root, "acme", "employees"))
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["v"] == 2
    assert meta["columns"] == ["employee_id", "person__first_name"]


def test_v1_sidecar_upgrades_without_losing_the_table(tmp_path):
    import json

    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    extracts_root = tmp_path / "extracts"
    joindata.refresh(extracts_root, "acme")
    # a cache built by v1: its sidecar carries no version field
    meta_path = joindata._meta_path(
        joindata.cache_path(extracts_root, "acme", "employees"))
    old = json.loads(meta_path.read_text(encoding="utf-8"))
    meta_path.write_text(
        json.dumps({k: old[k] for k in ("rows", "cols", "signature")}),
        encoding="utf-8",
    )
    entries = joindata.refresh(extracts_root, "acme")
    assert [e["name"] for e in entries] == ["employees"]  # still served,
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["v"] == 2 and meta["columns"]  # after exactly one rebuild


def test_delivered_tenant_v1_sidecar_migrates_from_cache_alone(tmp_path):
    import json
    import shutil

    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    extracts_root = tmp_path / "extracts"
    joindata.refresh(extracts_root, "acme")
    meta_path = joindata._meta_path(
        joindata.cache_path(extracts_root, "acme", "employees"))
    old = json.loads(meta_path.read_text(encoding="utf-8"))
    meta_path.write_text(
        json.dumps({k: old[k] for k in ("rows", "cols", "signature")}),
        encoding="utf-8",
    )
    shutil.rmtree(tables_dir)  # delivered: raw sources are gone
    entries = joindata.refresh(extracts_root, "acme")
    # no sources left to rebuild from — the cache itself must carry the
    # upgrade, or a delivered tenant silently loses its joined tables
    assert [e["name"] for e in entries] == ["employees"]
    assert entries[0]["columns"] == ["employee_id", "person__first_name"]


def test_rebuild_writes_v2_sidecar_with_columns(tmp_path):
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    extracts_root = tmp_path / "extracts"
    joindata.refresh(extracts_root, "acme")
    cache = joindata.cache_path(extracts_root, "acme", "employees")
    cache.write_bytes(b"garbage")  # triggers the endpoint's rebuild path
    assert joindata.rebuild(extracts_root, "acme", "employees")
    import json
    meta = json.loads(
        joindata._meta_path(cache).read_text(encoding="utf-8"))
    # a v1 sidecar here would force a full-cache read + second rebuild on
    # the next listing (review finding)
    assert meta["v"] == 2
    assert meta["columns"]


def test_delivered_readonly_dir_still_lists_tables(tmp_path):
    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    extracts_root = tmp_path / "extracts"
    joindata.refresh(extracts_root, "acme")
    # strip the v2 sidecar: delivered tenant with a v1-era cache whose dir
    # is read-only (disk full, bind-mount ro) must still serve its tables
    import json as _json
    meta_path = joindata._meta_path(cache := joindata.cache_path(extracts_root, "acme", "employees"))
    old = _json.loads(meta_path.read_text(encoding="utf-8"))
    meta_path.write_text(_json.dumps(
        {k: old[k] for k in ("rows", "cols", "signature")}), encoding="utf-8")
    import shutil
    shutil.rmtree(tables_dir)
    joined_dir = joindata.joined_dir(extracts_root, "acme")
    joined_dir.chmod(0o555)
    try:
        entries = joindata.refresh(extracts_root, "acme")
        assert [e["name"] for e in entries] == ["employees"]
    finally:
        joined_dir.chmod(0o755)


def test_delivered_corrupt_cache_with_v1_sidecar_still_lists(tmp_path):
    import json as _json
    import shutil

    tables_dir = _tables_dir(tmp_path)
    _seed_people(tables_dir)
    extracts_root = tmp_path / "extracts"
    joindata.refresh(extracts_root, "acme")
    meta_path = joindata._meta_path(joindata.cache_path(extracts_root, "acme", "employees"))
    old = _json.loads(meta_path.read_text(encoding="utf-8"))
    meta_path.write_text(_json.dumps(
        {k: old[k] for k in ("rows", "cols", "signature")}), encoding="utf-8")
    shutil.rmtree(tables_dir)
    # cache unreadable: v1 listed such a table from sidecar metadata alone
    (extracts_root / "acme" / "joined" / "employees.arrow").write_bytes(b"junk")
    entries = joindata.refresh(extracts_root, "acme")
    assert [e["name"] for e in entries] == ["employees"]
    assert entries[0]["columns"] == []  # no cache to read names from
