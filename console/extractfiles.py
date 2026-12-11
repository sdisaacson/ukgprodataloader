"""Discovery and safe resolution of completed extract files for viewing."""

import os
from pathlib import Path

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


def format_bytes(n: int | float) -> str:
    """Human-readable size, 1024-based with SI labels: 512 B, 5.0 MB, 3.2 GB."""
    size = float(n)
    for unit in _UNITS:
        if size < 1024 or unit == "TB":
            return f"{size:,.0f} {unit}" if unit == "B" else f"{size:,.1f} {unit}"
        size /= 1024
