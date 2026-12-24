"""Joined data tables for Workspaces.

Builds wide, analysis-ready Arrow tables from a tenant's extracted CSVs and
caches them as Arrow IPC under <extracts_root>/<slug>/joined/. All columns
are read as strings (the DBA display contract served by /files/data), and
column-name collisions across sources are resolved by prefixing every
non-key column with its source table: person__first_name,
register__check_amount. The key columns stay unprefixed so panels can
filter every joined table by employee_id.

Caches carry a sidecar meta file (rows, cols, source signature): the
listing never parses the cache, a rebuild happens when the source-file set
or any mtime changes, and after delivery (raw CSVs deleted) the cache keeps
serving. One malformed source or unreadable cache degrades that table's
listing instead of raising.
"""

import json
import os
import time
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

# Sidecar schema version: v2 adds the column-name list (the workspaces page
# builds its join dropdowns from the listing, never from a schema fetch).
META_VERSION = 2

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


def _dedupe_first_per_employee(table: pa.Table) -> pa.Table:
    """Several employee sources ship multiple records per employee_id
    (education: one row per degree; job_history: one per job event). The
    employees master promises one row per employee, so keep the first
    record in file order — full detail stays available in the raw tables."""
    seen: set[str] = set()
    keep = []
    for i, value in enumerate(table.column("employee_id").to_pylist()):
        if value not in seen:
            seen.add(value)
            keep.append(i)
    return table.take(keep)


def _build_employees(tables_dir: Path) -> pa.Table | None:
    tables = []
    for source in EMPLOYEE_SOURCES:
        path = _source_path(tables_dir, source)
        if not path.is_file():
            continue
        try:
            raw = _read_csv(path)
        except (pa.ArrowInvalid, pa.ArrowIOError, OSError):
            continue  # malformed/partial export: skip, don't poison the join
        if "employee_id" not in raw.column_names:
            continue  # parseable but not joinable: same treatment
        prefixed = _prefix(raw, _PREFIXES[source], keys={"employee_id"})
        tables.append(_dedupe_first_per_employee(prefixed))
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
    # unique tmp name: two concurrent refreshes must not truncate each other
    tmp = cache.with_name(f"{cache.name}.{os.getpid()}.{time.time_ns()}.tmp")
    with pa.ipc.new_file(tmp, table.schema) as writer:
        writer.write_table(table)
    os.replace(tmp, cache)  # atomic: a reader never sees a partial cache


def _meta_path(cache: Path) -> Path:
    return cache.with_suffix(".meta.json")


def _write_meta(cache: Path, meta: dict) -> None:
    tmp = _meta_path(cache).with_name(
        f"{_meta_path(cache).name}.{os.getpid()}.{time.time_ns()}.tmp")
    tmp.write_text(json.dumps(meta), encoding="utf-8")
    os.replace(tmp, _meta_path(cache))


def _read_meta(cache: Path) -> dict | None:
    try:
        meta = json.loads(_meta_path(cache).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (not isinstance(meta, dict) or meta.get("v") != META_VERSION
            or "rows" not in meta or "signature" not in meta):
        return None
    return meta


def _migrate_v1_meta(cache: Path) -> dict | None:
    """One-time upgrade of a v1 sidecar (no version field): re-read the cache
    to recover rows and column names. Only reached for delivered tenants (no
    sources left) — with sources present a rebuild is cheaper than this full
    read. The sidecar write is best-effort: a read-only joined dir must not
    unlist the table."""
    try:
        table = pa.ipc.open_file(pa.BufferReader(cache.read_bytes())).read_all()
    except Exception:  # noqa: BLE001 — unreadable cache falls to the legacy entry
        return None
    meta = {
        "v": META_VERSION,
        "rows": table.num_rows,
        "cols": len(table.schema),
        "columns": list(table.column_names),
        "signature": "",  # unknown: sources-present tenants rebuild once
    }
    try:
        _write_meta(cache, meta)
    except OSError:
        pass
    return meta


def _legacy_meta(cache: Path) -> dict | None:
    """Serve from a v1 sidecar's own metadata when the cache cannot be read
    (corrupt bytes on a delivered tenant): v1 listed such tables — keep
    listing them, just without column names."""
    try:
        meta = json.loads(_meta_path(cache).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(meta, dict) or "rows" not in meta or "cols" not in meta:
        return None
    return {"rows": meta["rows"], "cols": meta["cols"], "columns": []}


def _signature(mtimes: dict[str, int]) -> str:
    return ",".join(f"{name}:{mtime}" for name, mtime in sorted(mtimes.items()))


def _source_mtimes(tables_dir: Path, sources) -> dict[str, int]:
    mtimes = {}
    for source in sources:
        path = _source_path(tables_dir, source)
        if path.is_file():
            mtimes[source] = path.stat().st_mtime_ns
    return mtimes


def _refresh_one(extracts_root, slug: str, tables_dir: Path, name: str,
                 build, sources) -> dict | None:
    mtimes = _source_mtimes(tables_dir, sources)
    cache = joined_dir(extracts_root, slug) / f"{name}.arrow"

    def cached_entry(meta: dict, stale: bool) -> dict:
        return {
            "name": name,
            "rows": meta["rows"],
            "cols": meta["cols"],
            "columns": meta.get("columns", []),
            "built_at": cache.stat().st_mtime,
            "stale": stale,
        }

    meta = _read_meta(cache) if cache.is_file() else None
    if not mtimes:
        # every raw source is gone (delivered): the cache is what remains.
        # Migrate a v1 sidecar only here — with sources present a rebuild
        # beats reading the whole cache just to learn its column names.
        if not cache.is_file():
            return None
        if meta is None:
            meta = _migrate_v1_meta(cache) or _legacy_meta(cache)
        return cached_entry(meta, stale=False) if meta else None
    if meta is not None and meta["signature"] == _signature(mtimes):
        return cached_entry(meta, stale=False)  # sources unchanged: reuse

    table = build(tables_dir)
    if table is None:
        return cached_entry(meta, stale=True) if meta else None
    _write_cache(cache, table)
    meta = {"v": META_VERSION, "rows": table.num_rows,
            "cols": len(table.schema), "columns": list(table.column_names),
            "signature": _signature(mtimes)}
    _write_meta(cache, meta)
    return cached_entry(meta, stale=False)


def refresh(extracts_root, slug: str) -> list[dict]:
    """Build missing/stale caches; return one listing entry per table whose
    cache can be served. Never raises: a broken table degrades its own
    listing and the rest still answer."""
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    entries = []
    for name in JOINED_NAMES:
        build, sources = _BUILDERS[name]
        try:
            entry = _refresh_one(extracts_root, slug, tables_dir, name, build, sources)
        except Exception:  # noqa: BLE001 — a bad table must not 500 the listing
            entry = None
        if entry is not None:
            entries.append(entry)
    return entries


def rebuild(extracts_root, slug: str, name: str) -> bool:
    """Force-build one joined cache; the data endpoint calls this when cached
    bytes fail validation (a corrupt cache newer than its sources never goes
    stale on its own)."""
    if name not in JOINED_NAMES:
        return False
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    build, sources = _BUILDERS[name]
    try:
        table = build(tables_dir)
    except Exception:  # noqa: BLE001 — a parse failure is the caller's 4xx
        return False
    if table is None:
        return False
    cache = joined_dir(extracts_root, slug) / f"{name}.arrow"
    _write_cache(cache, table)
    # v2 sidecar: a v1-shaped one here would force a full-cache read plus a
    # second full rebuild on the next listing (review finding)
    _write_meta(cache, {
        "v": META_VERSION,
        "rows": table.num_rows,
        "cols": len(table.schema),
        "columns": list(table.column_names),
        "signature": _signature(_source_mtimes(tables_dir, sources)),
    })
    return True


# --- grouped raw tables (sidebar loads all parts of one extract table) ---


def raw_parts(tables_dir: Path, name: str) -> list[Path] | None:
    """Every part file of one raw table group, in name order — or None when
    the name is not a real extract table. This is the ?table= allowlist: no
    separators, no dot names, only children of the tenant's tables dir."""
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    table_dir = tables_dir / name
    if not table_dir.is_dir():
        return None
    parts = [
        p for p in sorted(table_dir.iterdir(), key=lambda e: e.name)
        if p.is_file() and p.suffix in (".csv", ".jsonl")
    ]
    return parts or None


def raw_cache_path(extracts_root, slug: str, name: str) -> Path | None:
    """Concat-cache location for a multi-part raw table; None for unknown
    names and single-part groups (those serve the one file directly)."""
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    parts = raw_parts(tables_dir, name)
    if parts is None or len(parts) < 2:
        return None
    return joined_dir(extracts_root, slug) / f"raw_{name}.arrow"


def _read_raw_part(part: Path) -> pa.Table:
    if part.suffix == ".jsonl":
        table = extractfiles.stringify_nested(pa.json.read_json(part))
    else:
        schema = pa.csv.read_csv(part).schema
        convert = pa.csv.ConvertOptions(column_types={f.name: pa.string() for f in schema})
        table = pa.csv.read_csv(part, convert_options=convert)
    # one uniform all-string schema: parts of a group drift (93-207 columns
    # across pay-statement files), and mixed types would break the concat
    return table.cast(pa.schema([(f.name, pa.string()) for f in table.schema]))


def _build_raw_concat(parts: list[Path]) -> pa.Table:
    tables = [_read_raw_part(p) for p in parts]
    return pa.concat_tables(tables, promote_options="default")


def refresh_raw(extracts_root, slug: str, name: str) -> dict | None:
    """Build or reuse the concat cache for one multi-part raw table; returns
    its meta (rows/cols/columns) or None. A failing rebuild degrades to the
    previous cache instead of raising."""
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    parts = raw_parts(tables_dir, name)
    if parts is None or len(parts) < 2:
        return None
    cache = joined_dir(extracts_root, slug) / f"raw_{name}.arrow"
    mtimes = {p.name: p.stat().st_mtime_ns for p in parts}
    meta = _read_meta(cache) if cache.is_file() else None
    if meta is not None and meta["signature"] == _signature(mtimes):
        return meta
    try:
        table = _build_raw_concat(parts)
    except Exception:  # noqa: BLE001 — a bad part must not break the endpoint
        return meta
    _write_cache(cache, table)
    meta = {"v": META_VERSION, "rows": table.num_rows,
            "cols": len(table.schema), "columns": list(table.column_names),
            "signature": _signature(mtimes)}
    _write_meta(cache, meta)
    return meta


def rebuild_raw(extracts_root, slug: str, name: str) -> bool:
    """Force-rebuild one raw concat cache (the data endpoint's corrupt-cache
    recovery, mirroring rebuild())."""
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    parts = raw_parts(tables_dir, name)
    if parts is None or len(parts) < 2:
        return False
    try:
        table = _build_raw_concat(parts)
    except Exception:  # noqa: BLE001 — the caller turns failure into a 4xx
        return False
    cache = joined_dir(extracts_root, slug) / f"raw_{name}.arrow"
    mtimes = {p.name: p.stat().st_mtime_ns for p in parts}
    _write_cache(cache, table)
    _write_meta(cache, {"v": META_VERSION, "rows": table.num_rows,
                        "cols": len(table.schema),
                        "columns": list(table.column_names),
                        "signature": _signature(mtimes)})
    return True
