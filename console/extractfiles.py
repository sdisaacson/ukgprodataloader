"""Discovery and safe resolution of completed extract files for viewing."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa

TABLES_SUBPATH = ("data_extracts", "ukg_extracts")
PAGE_TABLE = "company_pay_statements"


def extract_tables_dir(extracts_root, slug: str) -> Path:
    return Path(extracts_root) / slug / os.path.join(*TABLES_SUBPATH)


def _iter_tables(tables_dir: Path):
    if not tables_dir.is_dir():
        return
    for entry in sorted(tables_dir.iterdir(), key=lambda e: e.name):
        if entry.is_dir() and not entry.name.startswith("_") and entry.name != "init":
            yield entry


def discover_files(tables_dir: Path) -> list[dict]:
    files: list[dict] = []
    for table in _iter_tables(tables_dir):
        for f in sorted(table.iterdir(), key=lambda e: e.name):
            if not f.is_file():
                continue
            # stage tables hold consolidated CSVs; the page table holds only
            # its page .jsonl files (spec: "just completed data")
            ok = (table.name != PAGE_TABLE and f.name.endswith(".csv")) or (
                table.name == PAGE_TABLE and f.name.endswith(".jsonl")
            )
            if ok:
                files.append({
                    "table": table.name,
                    "name": f.name,
                    "rel": f"{table.name}/{f.name}",
                    "size": f.stat().st_size,
                })
    return files


def resolve_extract_file(tables_dir: Path, rel: str | None) -> Path | None:
    if not isinstance(rel, str) or rel.count("/") != 1:
        return None
    table, _, name = rel.partition("/")
    if table.startswith("_") or table in ("init",) or not table or not name:
        return None
    allowed = (table != PAGE_TABLE and name.endswith(".csv")) or (
        table == PAGE_TABLE and name.endswith(".jsonl")
    )
    if not allowed or name != os.path.basename(name):
        return None
    candidate = (tables_dir / table / name).resolve()
    root = tables_dir.resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        return None
    return candidate


_UNITS = ("B", "KB", "MB", "GB", "TB")


# --- per-file row counts ------------------------------------------------------

MANIFEST_NAME = "row_counts.json"


def count_data_rows(path: Path) -> int:
    """Data rows in an export: CSV excludes its header line; JSONL lines are
    records (blank lines skipped). Parsed — not newline-counted — so quoted
    embedded newlines in CSV fields stay correct."""
    if path.suffix == ".jsonl":
        with path.open("rb") as fh:
            return sum(1 for line in fh if line.strip())
    import csv

    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.reader(fh)
        try:
            next(reader)  # header
        except StopIteration:
            return 0
        return sum(1 for _ in reader)


def build_row_counts(tables_dir: Path) -> dict:
    """Count rows for every discovered export file, with per-table totals and
    a grand total. Mirrors discover_files exactly (same file set, same
    excludes), so the counts always describe what the Files page lists."""
    files: dict[str, int] = {}
    for entry in discover_files(tables_dir):
        files[entry["rel"]] = count_data_rows(tables_dir / entry["rel"])
    tables: dict[str, int] = {}
    for rel, rows in files.items():
        table = rel.split("/", 1)[0]
        tables[table] = tables.get(table, 0) + rows
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "files": files,
        "tables": tables,
        "total_rows": sum(files.values()),
    }


def manifest_path(tables_dir: Path) -> Path:
    return tables_dir / MANIFEST_NAME


def write_row_counts(tables_dir: Path) -> dict | None:
    """Count and persist atomically (tmp + replace); None when the tenant has
    no tables dir yet."""
    if not tables_dir.is_dir():
        return None
    counts = build_row_counts(tables_dir)
    tmp = manifest_path(tables_dir).with_suffix(".json.tmp")
    tmp.write_text(json.dumps(counts), encoding="utf-8")
    os.replace(tmp, manifest_path(tables_dir))
    return counts


def read_row_counts(tables_dir: Path) -> dict | None:
    try:
        return json.loads(manifest_path(tables_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def row_counts_stale(tables_dir: Path) -> bool:
    """True when counts are missing, any counted file was rewritten after the
    manifest, or the discovered file set no longer matches the manifest."""
    manifest = read_row_counts(tables_dir)
    if manifest is None:
        return True
    try:
        manifest_mtime = manifest_path(tables_dir).stat().st_mtime
    except OSError:
        return True
    current = discover_files(tables_dir)
    if {entry["rel"] for entry in current} != set(manifest.get("files", {})):
        return True
    return any(
        (tables_dir / entry["rel"]).stat().st_mtime > manifest_mtime
        for entry in current
    )


def format_bytes(n: int | float) -> str:
    """Human-readable size, 1024-based with SI labels: 512 B, 5.0 MB, 3.2 GB."""
    size = float(n)
    # Destructure so the terminal-unit return is unconditional and provable:
    # a re-ordered _UNITS can no longer make this fall off the end as None.
    *small_units, last = _UNITS
    for unit in small_units:
        if size < 1024:
            return f"{size:,.0f} {unit}" if unit == "B" else f"{size:,.1f} {unit}"
        size /= 1024
    return f"{size:,.0f} {last}" if last == "B" else f"{size:,.1f} {last}"


def stringify_nested(table: "pa.Table") -> "pa.Table":
    """Replace list/struct/map columns with their JSON text.

    Perspective's engine aborts on ragged list columns (e.g. a row whose
    deductions array holds 5 entries next to earnings holding 3); nested
    values ship as readable JSON strings instead, top-level columns as-is.
    """
    import json as _json

    for i, field in enumerate(table.schema):
        t = field.type
        if (
            pa.types.is_list(t)
            or pa.types.is_large_list(t)
            or pa.types.is_struct(t)
            or pa.types.is_map(t)
        ):
            col = table.column(i)
            as_str = pa.array(
                [None if v is None else _json.dumps(v, default=str) for v in col.to_pylist()]
            )
            table = table.set_column(i, field.with_type(pa.string()), as_str)
    return table
