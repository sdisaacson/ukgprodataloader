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

EMPLOYMENT = "employee_employment_details"
PERSON = "person_details"
JOB_HISTORY = "employee_job_history_details"
COMPENSATION = "employee_compensation_details"
PAY_REGISTER = "pay_register"
DEDUCTIONS = "payroll_deductions_history"
PAGE_TABLE = extractfiles.PAGE_TABLE  # company_pay_statements

# (check id, a-table, a-column, b-table, b-column): every check compares the
# two unique-value sets in both directions.
CHECKS = (
    ("employment_details_vs_pay_statements",
     EMPLOYMENT, "employee_number", PAGE_TABLE, "employeenumber"),
    ("employment_details_vs_pay_register",
     EMPLOYMENT, "employee_number", PAY_REGISTER, "employee_number"),
    ("employment_details_vs_payroll_deductions_history",
     EMPLOYMENT, "employee_number", DEDUCTIONS, "employee_number"),
    ("employment_details_vs_person_details",
     EMPLOYMENT, "employee_id", PERSON, "employee_id"),
    ("employment_details_vs_job_history_details",
     EMPLOYMENT, "employee_id", JOB_HISTORY, "employee_id"),
    ("employment_details_vs_compensation_details",
     EMPLOYMENT, "employee_id", COMPENSATION, "employee_id"),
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
            "only_in_a_values": only_a,
            "only_in_b_values": only_b,
            "missing": missing,
            "ok": not missing and not only_a and not only_b,
        })
    ps_check = next((c for c in checks
                     if c["check"] == "employment_details_vs_pay_statements"), None)
    if ps_check and ps_check["only_in_a_values"]:
        expected_values, expected_entries = _expected_recent_hires(
            tables_dir, files_by_table, set(ps_check["only_in_a_values"]), errors)
        if expected_values:
            ps_check["expected_in_a"] = expected_entries
            ps_check["only_in_a_values"] = [v for v in ps_check["only_in_a_values"]
                                            if v not in expected_values]
            ps_check["only_in_a"] = len(ps_check["only_in_a_values"])
            ps_check["ok"] = (not ps_check["missing"] and not ps_check["only_in_a"]
                              and not ps_check["only_in_b"])
    # employee_employment_details and person_details must carry the same ROW
    # count: value sets can still agree when one side has duplicate rows.
    person_check = next((c for c in checks
                         if c["check"] == "employment_details_vs_person_details"),
                        None)
    if person_check and not person_check["missing"]:
        def _count_rows(table: str) -> int:
            n = 0
            for rel in files_by_table.get(table, []):
                for _row in _iter_rows(tables_dir, rel, errors):
                    n += 1
            return n
        a_rows, b_rows = _count_rows(EMPLOYMENT), _count_rows(PERSON)
        person_check["a_rows"] = a_rows
        person_check["b_rows"] = b_rows
        if a_rows != b_rows:
            person_check["ok"] = False
    missing_values: set = set()
    deductions_missing: set = set()
    for c in checks:
        missing_values.update(c["only_in_a_values"])
        missing_values.update(c["only_in_b_values"])
        if c["check"] == "employment_details_vs_payroll_deductions_history":
            deductions_missing.update(c["only_in_a_values"])
            deductions_missing.update(c["only_in_b_values"])
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "files": sorted(covered),
        "checks": checks,
        "aid": _aid_index(tables_dir, files_by_table, missing_values,
                          deductions_missing, errors),
        "errors": errors,
        "ok": all(c["ok"] for c in checks) and not errors,
    }


def _iter_rows(tables_dir: Path, rel: str, errors: list):
    """Stream one reference CSV as dicts; unreadable files land in errors."""
    path = Path(tables_dir) / rel
    try:
        with path.open("r", encoding="utf-8", newline="") as fh:
            yield from csv.DictReader(fh)
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        errors.append(f"{rel}: {exc}")


def _join_name(first, last):
    return " ".join(x for x in (_norm(first), _norm(last)) if x)


def _aid_index(tables_dir: Path, files_by_table: dict, missing_values: set,
               deductions_missing: set, errors: list) -> dict:
    """Resolve as many missing values as possible against the roster, person
    and pay-register files so the exported workbook can show WHY a value is
    off (name, status, hire/termination dates). Values nothing knows map to
    None — a hard gap. Keyed by value; bounded by the missing count."""
    if not missing_values:
        return {}
    emp_by_number, emp_by_id = {}, {}
    for rel in files_by_table.get(EMPLOYMENT, []):
        for row in _iter_rows(tables_dir, rel, errors):
            eid = _norm(row.get("employee_id"))
            num = _norm(row.get("employee_number"))
            info = {
                "source": EMPLOYMENT,
                "employee_id": eid or "",
                "employee_number": num or "",
                "status": _norm(row.get("employee_status_code")) or "",
                "hire_date": _norm(row.get("original_hire_date")) or "",
                "termination_date": _norm(row.get("termination_date")) or "",
                "name": "",
            }
            if num:
                emp_by_number[num] = info
            if eid:
                emp_by_id[eid] = info
    person_by_id = {}
    for rel in files_by_table.get(PERSON, []):
        for row in _iter_rows(tables_dir, rel, errors):
            eid = _norm(row.get("employee_id"))
            if eid:
                person_by_id[eid] = {
                    "employee_id": eid,
                    "name": _join_name(row.get("first_name"), row.get("last_name")),
                }
    reg_by_number = {}
    for rel in files_by_table.get(PAY_REGISTER, []):
        for row in _iter_rows(tables_dir, rel, errors):
            num = _norm(row.get("employee_number"))
            if num and num not in reg_by_number:
                reg_by_number[num] = {
                    "source": PAY_REGISTER,
                    "employee_id": _norm(row.get("employee_id")) or "",
                    "employee_number": num,
                    "name": _join_name(row.get("name_first"), row.get("name_last")),
                }
    aid: dict = {}
    for value in sorted(missing_values):
        info = emp_by_number.get(value) or emp_by_id.get(value) or reg_by_number.get(value)
        if info:
            info = dict(info)
            person = person_by_id.get(info.get("employee_id"))
            if person and not info.get("name"):
                info["name"] = person["name"]
            aid[value] = info
        elif value in person_by_id:
            aid[value] = {"source": PERSON, "employee_id": value,
                          "name": person_by_id[value]["name"]}
        else:
            aid[value] = None
    # deductions gaps gain pay-statement evidence: paid-in-range vs never paid
    for value, f in _pay_statement_facts(
            tables_dir, files_by_table, deductions_missing, errors).items():
        if aid.get(value) is None:
            aid[value] = {"source": "", "employee_id": "", "employee_number": value,
                          "name": "", "status": "", "hire_date": "",
                          "termination_date": ""}
        aid[value].update(f)
    return aid


def _pay_statement_facts(tables_dir: Path, files_by_table: dict,
                         values: set, errors: list) -> dict:
    """Per employee number in `values`: the deduction lines from that
    number's LATEST pay statement (code, description, employee amount, plus
    the period total) — the evidence for why payroll deductions history has
    nothing for them. Streams the .jsonl pages once; facts land only for the
    deductions-affected numbers."""
    if not values:
        return {}
    wanted = set(values)
    last_record: dict = {}
    for rel in files_by_table.get(PAGE_TABLE, []):
        path = Path(tables_dir) / rel
        try:
            with path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(record, dict):
                        continue
                    num = _norm(record.get("employeenumber"))
                    if num not in wanted:
                        continue
                    paydate = str(_norm(record.get("paydate")) or "")
                    if paydate >= str(last_record.get(num, {}).get("paydate", "")):
                        record["paydate"] = paydate
                        last_record[num] = record
        except OSError as exc:
            errors.append(f"{rel}: {exc}")

    def fmt(value):
        try:
            return f"{float(value):g}"
        except (TypeError, ValueError):
            return str(value)

    facts: dict = {}
    for num in wanted:
        record = last_record.get(num)
        if record is None:
            continue  # no pay statements at all: the blank says it
        parts = []
        total = record.get("deductionscurrent")
        if total is not None:
            parts.append(f"total {fmt(total)}")
        for d in record.get("deductions") or []:
            if not isinstance(d, dict):
                continue
            code = _norm(d.get("deductioncode")) or "?"
            desc = _norm(d.get("deductiondescription")) or ""
            parts.append(f"{code} {desc}: {fmt(d.get('employeeamount'))}".strip())
        facts[num] = {
            "statement_deductions": "; ".join(parts) if parts
            else "no deduction lines on statement",
        }
    return facts


def _expected_recent_hires(tables_dir: Path, files_by_table: dict,
                           values: set, errors: list) -> tuple[set, list]:
    """Classify roster employees absent from Company Pay Statements: an ACTIVE
    employee who was not yet payable in the covered window — expected, not a
    gap. Payability anchors on the first present of job_start_date (first day
    reporting for the job) → date_in_job → employee_status_start_date; UKG
    exports today carry date_in_job, so that is the effective anchor. With no
    start date at all the employee has not reported when they can start and
    cannot have been paid — expected, but only when genuinely recent (rehire
    after every covered date of their pay group); an old employee with no
    start date is a data problem and stays a hard gap. Anything unjudgeable —
    inactive, no start date and no recent rehire, or a pay group with no
    covered pay dates — stays a hard gap. Returns (expected value set,
    entries); the caller prunes its gap list."""
    if not values:
        return set(), []
    roster: dict = {}
    for rel in files_by_table.get(EMPLOYMENT, []):
        for row in _iter_rows(tables_dir, rel, errors):
            num = _norm(row.get("employee_number"))
            if num in values and num not in roster:
                roster[num] = row
    if not roster:
        return set(), []
    dates_by_group: dict = {}
    for rel in files_by_table.get(PAY_REGISTER, []):
        for row in _iter_rows(tables_dir, rel, errors):
            grp = _norm(row.get("pay_group"))
            paydate = _norm(row.get("pay_date"))
            if grp and paydate:
                dates_by_group.setdefault(grp, []).append(paydate)

    def next_estimate(dates: list) -> str:
        """Next pay date ≈ the last covered interval carried forward."""
        uniq = sorted(set(dates))
        if len(uniq) < 2:
            return ""
        try:
            from datetime import date

            a, b = date.fromisoformat(uniq[-2][:10]), date.fromisoformat(uniq[-1][:10])
            return str(b + (b - a))
        except ValueError:
            return ""

    expected: set = set()
    entries: list = []
    for num in sorted(roster):
        row = roster[num]
        if (_norm(row.get("employee_status_code")) or "").upper() != "A":
            continue
        grp = _norm(row.get("pay_group_code")) or ""
        dates = sorted(set(dates_by_group.get(grp, [])))
        if not dates:
            continue
        # Start-date anchor, first present wins; hire dates are NOT start
        # dates — an employee with none of these has not reported a start
        # date and cannot have been paid yet.
        start = ""
        for col in ("job_start_date", "date_in_job",
                    "employee_status_start_date"):
            start = _norm(row.get(col))
            if start:
                break
        last_hire = (_norm(row.get("last_hire_date"))
                     or _norm(row.get("original_hire_date")) or "")
        est = next_estimate(dates)
        if not start:
            # No reported start date: expected only if hired after the
            # covered window; otherwise unexplainable — a hard gap.
            if not last_hire or last_hire <= dates[-1]:
                continue
            note = (f"hired {last_hire} but has not reported a start date; "
                    f"{grp or 'paygroup'} coverage ends {dates[-1]}")
            if est:
                note += f"; first pay ~{est}"
            expected.add(num)
            entries.append({"value": num, "name": "", "hire_date": last_hire,
                            "start_date": "", "paygroup": grp, "note": note})
            continue
        if start <= dates[-1]:
            continue  # on the job before coverage ended: should have been paid
        note = (f"hired {last_hire or start}, starts {start}; "
                f"{grp or 'paygroup'} coverage ends {dates[-1]}")
        if est:
            note += f"; first pay ~{est}"
        expected.add(num)
        entries.append({"value": num, "name": "", "hire_date": last_hire or start,
                        "start_date": start, "paygroup": grp, "note": note})
    if entries:  # names via the person index, bounded by the expected count
        ids = {_norm(roster[e["value"]].get("employee_id")) or "" for e in entries}
        names: dict = {}
        for rel in files_by_table.get(PERSON, []):
            for row in _iter_rows(tables_dir, rel, errors):
                eid = _norm(row.get("employee_id"))
                if eid in ids:
                    names[eid] = _join_name(row.get("first_name"), row.get("last_name"))
        for e in entries:
            eid = _norm(roster[e["value"]].get("employee_id")) or ""
            e["name"] = names.get(eid, "")
    return expected, entries


def reconciliation_path(tables_dir: Path) -> Path:
    return Path(tables_dir) / MANIFEST_NAME


HISTORY_NAME = "reconciliation_history.json"
HISTORY_KEEP = 30


def _history_path(tables_dir: Path) -> Path:
    return Path(tables_dir) / HISTORY_NAME


def _load_history(path: Path) -> list:
    """Past-run records; a corrupt or missing file degrades to no history —
    the delta is decoration, never a reason to fail the build."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _history_record(report: dict) -> dict:
    """The compact per-run record deltas compare against: gap value lists per
    check (bounded by headcount), no aid entries or notes."""
    return {
        "generated_at": report["generated_at"],
        "ok": report["ok"],
        "files": report["files"],
        "checks": [{"check": c["check"],
                    "only_in_a_values": c["only_in_a_values"],
                    "only_in_b_values": c["only_in_b_values"]}
                   for c in report["checks"]],
    }


def _delta(prev: dict | None, report: dict) -> dict:
    """Per check, per side: values new since the previous run, recurring
    (still present), and fixed (were gaps, are gone). A check unknown to the
    previous run (id changed) compares against empty sets — nothing leaks."""
    prev_checks = {c["check"]: c for c in (prev or {}).get("checks", [])}
    out = {}
    for c in report["checks"]:
        sides = {}
        p = prev_checks.get(c["check"], {})
        for side in ("only_in_a_values", "only_in_b_values"):
            cur, was = set(c[side]), set(p.get(side, []))
            sides[side.replace("_values", "")] = {
                "new": sorted(cur - was),
                "recurring": sorted(cur & was),
                "fixed": sorted(was - cur),
            }
        out[c["check"]] = sides
    return out


def write_reconciliation(tables_dir: Path) -> dict | None:
    """Build and persist atomically (tmp + replace); None when the tenant has
    no tables dir yet. Also appends the run to the per-tenant history and
    stamps the report with the delta against the previous run — "did the
    problem get fixed?" survives a vanished gap."""
    tables_dir = Path(tables_dir)
    if not tables_dir.is_dir():
        return None
    report = build_reconciliation(tables_dir)
    history = _load_history(_history_path(tables_dir))
    prev = history[-1] if history else None
    report["delta_against"] = prev.get("generated_at") if prev else None
    report["delta"] = _delta(prev, report)
    history.append(_history_record(report))
    tmp = reconciliation_path(tables_dir).with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report), encoding="utf-8")
    os.replace(tmp, reconciliation_path(tables_dir))
    htmp = _history_path(tables_dir).with_suffix(".json.tmp")
    htmp.write_text(json.dumps(history[-HISTORY_KEEP:]), encoding="utf-8")
    os.replace(htmp, _history_path(tables_dir))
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
