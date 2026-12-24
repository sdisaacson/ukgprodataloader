"""Joined data tables for Workspaces.

Builds wide, analysis-ready Arrow tables from a tenant's extracted CSVs and
caches them as Arrow IPC under <extracts_root>/<slug>/joined/. All columns
are read as strings (the DBA display contract served by /files/data), and
column-name collisions across sources are resolved by prefixing every
non-key column with its source table: person__first_name,
register__check_amount. The key columns stay unprefixed so panels can
filter every joined table by employee_id.

Caches rebuild when any source CSV is newer than the cache file; with no
sources there is nothing to build and refresh() lists nothing.
"""

import os
from pathlib import Path

import pyarrow as pa
import pyarrow.csv  # noqa: F401 — binds pa.csv
import pyarrow.ipc  # noqa: F401 — binds pa.ipc

from console import extractfiles

EMPLOYEE_SOURCES = (
    "person_details",
    "employee_employment_details",
    "employee_compensation_details",
    "employee_demographic_details",
    "employee_education",
    "employee_job_history_details",
)

REGISTER_SOURCE = "pay_register"
DEDUCTIONS_SOURCE = "payroll_deductions_history"

JOINED_NAMES = ("employees", "pay_events")

# Short column prefixes: person_details -> person__first_name,
# pay_register -> register__check_amount (readable in a 300-column grid).
_PREFIXES = {
    "person_details": "person",
    "employee_employment_details": "employment",
    "employee_compensation_details": "compensation",
    "employee_demographic_details": "demographic",
    "employee_education": "education",
    "employee_job_history_details": "job_history",
    "pay_register": "register",
    "payroll_deductions_history": "deductions",
}

_BUILDERS = {
    "employees": (lambda td: _build_employees(td), EMPLOYEE_SOURCES),
    "pay_events": (
        lambda td: _build_pay_events(td),
        (REGISTER_SOURCE, DEDUCTIONS_SOURCE),
    ),
}


def joined_dir(extracts_root, slug: str) -> Path:
    return Path(extracts_root) / slug / "joined"


def cache_path(extracts_root, slug: str, name: str) -> Path | None:
    """Cache file for an allowlist name; None for anything else — the data
    endpoint serves only what this returns, so no query input ever becomes
    a filesystem path."""
    if name not in JOINED_NAMES:
        return None
    return joined_dir(extracts_root, slug) / f"{name}.arrow"


def _source_path(tables_dir: Path, source: str) -> Path:
    return tables_dir / source / f"{source}.csv"


def _read_csv(path: Path) -> pa.Table:
    # Same two-pass shape as /files/data: discover the schema, then re-read
    # every column as a string so values display exactly as written.
    schema = pa.csv.read_csv(path).schema
    convert = pa.csv.ConvertOptions(column_types={f.name: pa.string() for f in schema})
    return pa.csv.read_csv(path, convert_options=convert)


def _prefix(table: pa.Table, source: str, keys: set[str]) -> pa.Table:
    renames = {f.name: f"{source}__{f.name}" for f in table.schema if f.name not in keys}
    return table.rename_columns([renames.get(f.name, f.name) for f in table.schema])


def _build_employees(tables_dir: Path) -> pa.Table | None:
    tables = []
    for source in EMPLOYEE_SOURCES:
        path = _source_path(tables_dir, source)
        if path.is_file():
            tables.append(
                _prefix(_read_csv(path), _PREFIXES[source], keys={"employee_id"})
            )
    if not tables:
        return None
    joined = tables[0]
    for right in tables[1:]:
        joined = joined.join(right, keys="employee_id", join_type="full outer")
    return joined.sort_by([("employee_id", "ascending")])


def _build_pay_events(tables_dir: Path) -> pa.Table | None:
    register_path = _source_path(tables_dir, REGISTER_SOURCE)
    deductions_path = _source_path(tables_dir, DEDUCTIONS_SOURCE)
    if not register_path.is_file() or not deductions_path.is_file():
        return None
    keys = {"employee_id", "pay_date"}
    register = _prefix(_read_csv(register_path), _PREFIXES[REGISTER_SOURCE], keys)
    deductions = _prefix(_read_csv(deductions_path), _PREFIXES[DEDUCTIONS_SOURCE], keys)
    # One row per employee/pay-date/deduction: multiple deduction codes in a
    # period multiply the register rows (the long-table grain the UI labels).
    return register.join(
        deductions, keys=["employee_id", "pay_date"], join_type="full outer"
    ).sort_by([("employee_id", "ascending")])


def _write_cache(cache: Path, table: pa.Table) -> None:
    cache.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache.with_suffix(".arrow.tmp")
    with pa.ipc.new_file(tmp, table.schema) as writer:
        writer.write_table(table)
    os.replace(tmp, cache)  # atomic: a reader never sees a partial cache


def _sources_mtimes(tables_dir: Path, sources) -> float | None:
    mtimes = [
        p.stat().st_mtime
        for p in (_source_path(tables_dir, s) for s in sources)
        if p.is_file()
    ]
    return max(mtimes) if mtimes else None


def refresh(extracts_root, slug: str) -> list[dict]:
    """Build missing/stale caches; return one listing entry per built table."""
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    entries = []
    for name in JOINED_NAMES:
        build, sources = _BUILDERS[name]
        newest = _sources_mtimes(tables_dir, sources)
        if newest is None:
            continue  # no sources for this join in this tenant
        cache = joined_dir(extracts_root, slug) / f"{name}.arrow"
        if not cache.is_file() or cache.stat().st_mtime < newest:
            table = build(tables_dir)
            if table is None:
                continue
            _write_cache(cache, table)
        reader = pa.ipc.open_file(cache)
        rows = sum(
            reader.get_batch(i).num_rows for i in range(reader.num_record_batches)
        )
        entries.append({
            "name": name,
            "rows": rows,
            "cols": len(reader.schema),
            "built_at": cache.stat().st_mtime,
            "stale": False,
        })
    return entries
