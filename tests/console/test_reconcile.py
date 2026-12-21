# tests/console/test_reconcile.py
"""Cross-file reconciliation for exported extracts: the employee numbers in
Company Pay Statements (.jsonl), Pay Register and Payroll Deductions History
must match the Employee Employment Details roster in BOTH directions; then
employee_id in Employment Details must match Person Details and Job History.
Findings persist per tenant and surface on the tenant detail endpoint."""

import json
import os
import shutil

import pytest

from console import reconcile, runner


def _csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        ",".join(header) + "\n" + "".join(",".join(r) + "\n" for r in rows),
        encoding="utf-8",
    )


def _jsonl(path, numbers):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps({"employeenumber": n}) + "\n" for n in numbers),
        encoding="utf-8",
    )


@pytest.fixture
def tables(tmp_path):
    td = tmp_path / "extracts" / "slug" / "data_extracts" / "ukg_extracts"
    _csv(td / "employee_employment_details" / "employee_employment_details.csv",
         ["employee_id", "employee_number"], [["e1", "100"], ["e2", "101"]])
    _csv(td / "person_details" / "person_details.csv", ["employee_id"], [["e1"], ["e2"]])
    _csv(td / "employee_job_history_details" / "employee_job_history_details.csv",
         ["employee_id"], [["e1"], ["e2"]])
    _csv(td / "pay_register" / "pay_register.csv", ["employee_number"], [["100"], ["101"]])
    _csv(td / "payroll_deductions_history" / "payroll_deductions_history.csv",
         ["employee_number"], [["100"], ["101"]])
    _jsonl(td / "company_pay_statements" / "cps.p1.jsonl", [100, "101"])
    return td


def _checks(report):
    return {c["check"]: c for c in report["checks"]}


def test_clean_export_reconciles_in_both_directions(tables):
    report = reconcile.build_reconciliation(tables)
    assert report["ok"] is True
    c = _checks(report)
    assert set(c) == {
        "pay_statements_vs_employment_details",
        "employment_details_vs_pay_register",
        "employment_details_vs_payroll_deductions_history",
        "employment_details_vs_person_details",
        "employment_details_vs_job_history_details",
    }
    ps = c["pay_statements_vs_employment_details"]
    assert (ps["a_count"], ps["b_count"], ps["matched"]) == (2, 2, 2)
    assert ps["only_in_a"] == 0 and ps["only_in_b"] == 0
    assert ps["ok"] is True and ps["missing"] == []


def test_int_jsonl_numbers_match_string_csv_numbers(tables):
    # fixture stores 100 as a json int but "100" in the CSV columns
    assert reconcile.build_reconciliation(tables)["ok"] is True


def test_mismatch_reported_both_directions_with_samples(tables):
    _jsonl(tables / "company_pay_statements" / "cps.p2.jsonl", ["999"])
    _csv(tables / "employee_employment_details" / "employee_employment_details.csv",
         ["employee_id", "employee_number"], [["e1", "100"], ["e3", "555"]])
    ps = _checks(reconcile.build_reconciliation(tables))[
        "pay_statements_vs_employment_details"]
    # statements {100,101,999} vs roster {100,555}
    assert ps["matched"] == 1
    assert ps["only_in_a"] == 2 and ps["only_in_a_values"] == ["101", "999"]
    assert ps["only_in_b"] == 1 and ps["only_in_b_values"] == ["555"]
    assert ps["ok"] is False


def test_all_missing_values_are_listed_not_capped(tables):
    _jsonl(tables / "company_pay_statements" / "cps.p2.jsonl",
           ["901", "902", "903", "904", "905", "906", "999"])
    ps = _checks(reconcile.build_reconciliation(tables))[
        "pay_statements_vs_employment_details"]
    assert ps["only_in_a"] == 7  # the roster already covers 100 and 101
    assert ps["only_in_a_values"] == [
        "901", "902", "903", "904", "905", "906", "999"]


def test_employee_id_tier_compared_to_person_and_job_history(tables):
    _csv(tables / "person_details" / "person_details.csv", ["employee_id"], [["e1"]])
    report = reconcile.build_reconciliation(tables)
    c = _checks(report)
    person = c["employment_details_vs_person_details"]
    # employment has e2 but person_details was reduced to e1 only
    assert person["only_in_a"] == 1 and person["only_in_b"] == 0
    assert person["ok"] is False
    assert c["employment_details_vs_job_history_details"]["ok"] is True


def test_missing_table_file_fails_its_check(tables):
    shutil.rmtree(tables / "pay_register")
    pr = _checks(reconcile.build_reconciliation(tables))[
        "employment_details_vs_pay_register"]
    assert pr["ok"] is False and "pay_register" in pr["missing"]


def test_blank_and_none_number_values_are_skipped(tables):
    _jsonl(tables / "company_pay_statements" / "cps.p3.jsonl", ["", None])
    ps = _checks(reconcile.build_reconciliation(tables))[
        "pay_statements_vs_employment_details"]
    assert ps["a_count"] == 2


def test_manifest_roundtrip_and_staleness(tables):
    assert reconcile.read_reconciliation(tables) is None
    assert reconcile.write_reconciliation(tables)["ok"] is True
    assert reconcile.read_reconciliation(tables)["ok"] is True
    assert not reconcile.reconciliation_stale(tables)
    csv = tables / "person_details" / "person_details.csv"
    csv.write_text(csv.read_text(), encoding="utf-8")
    # age the manifest so the rewritten file is strictly newer than it
    os.utime(reconcile.reconciliation_path(tables), (1e9, 1e9))
    assert reconcile.reconciliation_stale(tables)


class _DonePopen:
    pid = 4242

    def poll(self):
        return 0


class _FailPopen:
    pid = 4243

    def poll(self):
        return 1


def _watch_run(tmp_path, popen):
    extracts = tmp_path / "extracts"
    tables = extracts / "slug" / "data_extracts" / "ukg_extracts"
    _csv(tables / "employee_employment_details" / "employee_employment_details.csv",
         ["employee_id", "employee_number"], [["e1", "100"]])
    _jsonl(tables / "company_pay_statements" / "cps.p1.jsonl", [100])
    tenant_dir = tmp_path / "tenants" / "slug"
    tenant_dir.mkdir(parents=True)
    handle = runner.RunHandle(popen=popen())
    runner.RUNS["slug"] = handle
    try:
        runner._watch("slug", tenant_dir, handle,
                      "2026-01-01T00:00:00+00:00", None, None, extracts)
    finally:
        runner.RUNS.pop("slug", None)
    return tables


def test_watch_writes_reconciliation_after_successful_run(tmp_path):
    tables = _watch_run(tmp_path, _DonePopen)
    assert reconcile.read_reconciliation(tables) is not None


def test_watch_failed_run_does_not_write_reconciliation(tmp_path):
    tables = _watch_run(tmp_path, _FailPopen)
    assert reconcile.read_reconciliation(tables) is None
