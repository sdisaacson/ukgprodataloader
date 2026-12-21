"""Cross-file reconciliation of exported extracts (data completeness).

Answers, per tenant: does every employee number appearing in Company Pay
Statements (.jsonl), Pay Register and Payroll Deductions History match the
Employee Employment Details roster — in BOTH directions — and does every
employee_id in Employment Details appear in Person Details and Job History?

Memory/perf contract: every file is STREAMED (jsonl line-by-line, csv
row-by-row) and only the unique employee numbers/ids are kept, so tenants
with 1500+ pay-statement pages stay bounded by headcount, not record count.
The report is computed ONLY in the background — after a successful run or on
explicit API trigger — never inside a page request (a full parse of a large
tenant takes tens of seconds)."""

import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from console import extractfiles

MANIFEST_NAME = "reconciliation.json"
SAMPLE_LIMIT = 5

EMPLOYMENT = "employee_employment_details"
PERSON = "person_details"
JOB_HISTORY = "employee_job_history_details"
PAY_REGISTER = "pay_register"
DEDUCTIONS = "payroll_deductions_history"
PAGE_TABLE = extractfiles.PAGE_TABLE  # company_pay_statements

# (check id, a-table, a-column, b-table, b-column): every check compares the
# two unique-value sets in both directions.
CHECKS = (
    ("pay_statements_vs_employment_details",
     PAGE_TABLE, "employeenumber", EMPLOYMENT, "employee_number"),
    ("employment_details_vs_pay_register",
     EMPLOYMENT, "employee_number", PAY_REGISTER, "employee_number"),
    ("employment_details_vs_payroll_deductions_history",
     EMPLOYMENT, "employee_number", DEDUCTIONS, "employee_number"),
    ("employment_details_vs_person_details",
     EMPLOYMENT, "employee_id", PERSON, "employee_id"),
    ("employment_details_vs_job_history_details",
     EMPLOYMENT, "employee_id", JOB_HISTORY, "employee_id"),
)


def _norm(value):
    """Normalize a key so jsonl ints compare equal to csv strings ("100");
    blank/None values carry no identity and are skipped."""
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).strip()
    return text or None


def _iter_values(tables_dir: Path, rel: str, column: str, kind: str, errors: list):
    """Yield normalized key values from one export file, streaming."""
    path = tables_dir / rel
    try:
        if kind == "jsonl":
            with path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    try:
                        record = json.loads(line)
                    except ValueError:
                        errors.append(f"{rel}: malformed json line skipped")
                        continue
                    value = _norm(record.get(column) if isinstance(record, dict) else None)
                    if value is not None:
                        yield value
        else:
            with path.open("r", encoding="utf-8", newline="") as fh:
                for row in csv.DictReader(fh):
                    value = _norm(row.get(column))
                    if value is not None:
                        yield value
    except OSError as exc:
        errors.append(f"{rel}: {exc}")


def build_reconciliation(tables_dir: Path) -> dict:
    tables_dir = Path(tables_dir)
    files_by_table: dict[str, list[str]] = {}
    covered: list[str] = []
    for entry in extractfiles.discover_files(tables_dir):
        files_by_table.setdefault(entry["table"], []).append(entry["rel"])
        covered.append(entry["rel"])

    errors: list[str] = []
    cache: dict[tuple[str, str], set] = {}

    def side(table: str, column: str) -> set:
        key = (table, column)
        if key not in cache:
            kind = "jsonl" if table == PAGE_TABLE else "csv"
            values: set = set()
            for rel in files_by_table.get(table, []):
                values.update(_iter_values(tables_dir, rel, column, kind, errors))
            cache[key] = values
        return cache[key]

    checks = []
    for name, a_table, a_column, b_table, b_column in CHECKS:
        a = side(a_table, a_column)
        b = side(b_table, b_column)
        only_a = sorted(a - b)
        only_b = sorted(b - a)
        missing = [t for t, rels in
                   ((a_table, files_by_table.get(a_table)),
                    (b_table, files_by_table.get(b_table))) if not rels]
        checks.append({
            "check": name,
            "key": a_column,
            "a_label": f"{a_table} ({a_column})",
            "b_label": f"{b_table} ({b_column})",
            "a_count": len(a),
            "b_count": len(b),
            "matched": len(a & b),
            "only_in_a": len(only_a),
            "only_in_b": len(only_b),
            "only_in_a_sample": only_a[:SAMPLE_LIMIT],
            "only_in_b_sample": only_b[:SAMPLE_LIMIT],
            "missing": missing,
            "ok": not missing and not only_a and not only_b,
        })
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "files": sorted(covered),
        "checks": checks,
        "errors": errors,
        "ok": all(c["ok"] for c in checks) and not errors,
    }


def reconciliation_path(tables_dir: Path) -> Path:
    return Path(tables_dir) / MANIFEST_NAME


def write_reconciliation(tables_dir: Path) -> dict | None:
    """Build and persist atomically (tmp + replace); None when the tenant has
    no tables dir yet."""
    tables_dir = Path(tables_dir)
    if not tables_dir.is_dir():
        return None
    report = build_reconciliation(tables_dir)
    tmp = reconciliation_path(tables_dir).with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report), encoding="utf-8")
    os.replace(tmp, reconciliation_path(tables_dir))
    return report


def read_reconciliation(tables_dir: Path) -> dict | None:
    try:
        return json.loads(reconciliation_path(tables_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def reconciliation_stale(tables_dir: Path) -> bool:
    """True when the report is missing, the covered file set changed, or any
    covered file was rewritten after the manifest."""
    manifest = read_reconciliation(tables_dir)
    if manifest is None:
        return True
    try:
        manifest_mtime = reconciliation_path(tables_dir).stat().st_mtime
    except OSError:
        return True
    covered = [entry["rel"] for entry in extractfiles.discover_files(Path(tables_dir))]
    if set(covered) != set(manifest.get("files", [])):
        return True
    return any(
        (Path(tables_dir) / rel).stat().st_mtime > manifest_mtime for rel in covered
    )
