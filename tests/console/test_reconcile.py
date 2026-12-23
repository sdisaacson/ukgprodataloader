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
         ["employee_id", "employee_number", "employee_status_code",
          "original_hire_date", "termination_date"],
         [["e1", "100", "A", "2020-01-01", ""], ["e2", "101", "T", "2019-05-01", "2024-06-30"]])
    _csv(td / "person_details" / "person_details.csv",
         ["employee_id", "first_name", "last_name"],
         [["e1", "Ann", "Lee"], ["e2", "Bob", "Ng"]])
    _csv(td / "employee_job_history_details" / "employee_job_history_details.csv",
         ["employee_id"], [["e1"], ["e2"]])
    _csv(td / "employee_compensation_details" / "employee_compensation_details.csv",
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
        "employment_details_vs_pay_statements",
        "employment_details_vs_pay_register",
        "employment_details_vs_payroll_deductions_history",
        "employment_details_vs_person_details",
        "employment_details_vs_job_history_details",
        "employment_details_vs_compensation_details",
    }
    ps = c["employment_details_vs_pay_statements"]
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
        "employment_details_vs_pay_statements"]
    # statements {100,101,999} vs roster {100,555}: roster-only -> a, statements-only -> b
    assert ps["matched"] == 1
    assert ps["only_in_a"] == 1 and ps["only_in_a_values"] == ["555"]
    assert ps["only_in_b"] == 2 and ps["only_in_b_values"] == ["101", "999"]
    assert ps["ok"] is False


def test_all_missing_values_are_listed_not_capped(tables):
    _jsonl(tables / "company_pay_statements" / "cps.p2.jsonl",
           ["901", "902", "903", "904", "905", "906", "999"])
    ps = _checks(reconcile.build_reconciliation(tables))[
        "employment_details_vs_pay_statements"]
    assert ps["only_in_b"] == 7  # the roster already covers 100 and 101
    assert ps["only_in_b_values"] == [
        "901", "902", "903", "904", "905", "906", "999"]


def test_aid_resolves_missing_values_from_reference_files(tables):
    _jsonl(tables / "company_pay_statements" / "cps.p2.jsonl",
           ["101", "777", "999"])
    # pay_register knows 777 → e9 even though no employment record exists
    _csv(tables / "pay_register" / "pay_register.csv",
         ["employee_number", "employee_id", "name_first", "name_last"],
         [["100", "e1", "Ann", "Lee"], ["777", "e9", "Cara", "Zed"]])
    report = reconcile.build_reconciliation(tables)
    aid = report["aid"]
    assert aid["777"]["employee_id"] == "e9"
    assert aid["777"]["source"] == "pay_register"
    assert aid["777"]["name"] == "Cara Zed"
    assert aid["999"] is None  # unknown everywhere: still a hard gap
    assert aid["101"]["employee_id"] == "e2"
    assert aid["101"]["status"] == "T" and aid["101"]["termination_date"] == "2024-06-30"
    assert aid["101"]["name"] == "Bob Ng"  # employment resolves, person adds the name


def test_deduction_gaps_gain_pay_statement_facts(tables):
    # 101 is on the roster but absent from deductions; its latest pay
    # statement shows what WAS deducted, which explains the gap
    stmt = tables / "company_pay_statements" / "cps.p3.jsonl"
    stmt.parent.mkdir(parents=True, exist_ok=True)
    stmt.write_text(
        json.dumps({"employeenumber": "101", "paydate": "2026-01-01",
                    "deductions": [{"deductioncode": "OLD",
                                    "deductiondescription": "Old plan",
                                    "employeeamount": 1.0}]}) + "\n" +
        json.dumps({"employeenumber": "101", "paydate": "2026-02-01",
                    "deductionscurrent": 42.5,
                    "deductions": [
                        {"deductioncode": "MED",
                         "deductiondescription": "Medical",
                         "employeeamount": 40.0},
                        {"deductioncode": "TAX",
                         "deductiondescription": "Tax",
                         "employeeamount": 2.5}]}) + "\n",
        encoding="utf-8")
    _csv(tables / "payroll_deductions_history" / "payroll_deductions_history.csv",
         ["employee_number"], [["100"]])
    d = reconcile.build_reconciliation(tables)["aid"]["101"]["statement_deductions"]
    assert "total 42.5" in d
    assert "MED Medical: 40" in d and "TAX Tax: 2.5" in d
    assert "OLD" not in d  # only the latest statement counts


def test_employee_id_tier_compared_to_person_job_and_compensation(tables):
    _csv(tables / "person_details" / "person_details.csv", ["employee_id"], [["e1"]])
    report = reconcile.build_reconciliation(tables)
    c = _checks(report)
    person = c["employment_details_vs_person_details"]
    # employment has e2 but person_details was reduced to e1 only
    assert person["only_in_a"] == 1 and person["only_in_b"] == 0
    assert person["ok"] is False
    assert c["employment_details_vs_job_history_details"]["ok"] is True
    # compensation joins on employee_id too; fixture matches the roster
    comp = c["employment_details_vs_compensation_details"]
    assert comp["matched"] == 2 and comp["ok"] is True


def test_compensation_gap_reported_both_directions(tables):
    _csv(tables / "employee_compensation_details" /
         "employee_compensation_details.csv", ["employee_id"], [["e1"]])
    report = reconcile.build_reconciliation(tables)
    comp = _checks(report)["employment_details_vs_compensation_details"]
    assert comp["only_in_a"] == 1 and comp["only_in_b"] == 0
    assert comp["ok"] is False


def test_missing_table_file_fails_its_check(tables):
    shutil.rmtree(tables / "pay_register")
    pr = _checks(reconcile.build_reconciliation(tables))[
        "employment_details_vs_pay_register"]
    assert pr["ok"] is False and "pay_register" in pr["missing"]


def test_blank_and_none_number_values_are_skipped(tables):
    _jsonl(tables / "company_pay_statements" / "cps.p3.jsonl", ["", None])
    ps = _checks(reconcile.build_reconciliation(tables))[
        "employment_details_vs_pay_statements"]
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


def test_employment_side_is_consistently_first(tables):
    """Every check reads Employment Details first: the id, the a/b labels and
    the left/right gap columns must all agree after the Task 1 flip."""
    report = reconcile.build_reconciliation(tables)
    ps = _checks(report)["employment_details_vs_pay_statements"]
    assert "employee_employment_details" in ps["a_label"]
    assert "company_pay_statements" in ps["b_label"]

    _jsonl(tables / "company_pay_statements" / "cps.p2.jsonl", ["999"])
    _csv(tables / "employee_employment_details" / "employee_employment_details.csv",
         ["employee_id", "employee_number"], [["e1", "100"], ["e3", "555"]])
    ps = _checks(reconcile.build_reconciliation(tables))[
        "employment_details_vs_pay_statements"]
    # statements {100,101,999} vs roster {100,555}: roster-only 555 -> a;
    # statements-only 101,999 -> b.
    assert ps["only_in_a_values"] == ["555"]
    assert ps["only_in_b_values"] == ["101", "999"]


EMP_COLS = ["employee_id", "employee_number", "employee_status_code",
            "original_hire_date", "last_hire_date", "pay_group_code",
            "job_start_date"]


def _emp_rows(td, rows):
    _csv(td / "employee_employment_details" / "employee_employment_details.csv",
         EMP_COLS, rows)


def _reg_rows(td, rows):
    _csv(td / "pay_register" / "pay_register.csv",
         ["employee_number", "pay_group", "pay_date"], rows)


def _flip_check(report):
    return _checks(report)["employment_details_vs_pay_statements"]


def test_recent_hire_expected_not_gap(tables):
    # active, hired 2026-12-20; paygroup BW covered only through 2026-12-15.
    # 101 stays on the roster so the statements side reconciles cleanly.
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
                       ["e2", "101", "A", "2019-05-01", "", "BW"],
               ["e9", "900", "A", "2026-12-20", "2026-12-20", "BW"]])
    _reg_rows(tables, [["100", "BW", "2026-11-30"], ["100", "BW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == []          # not a hard gap anymore
    assert [e["value"] for e in ps["expected_in_a"]] == ["900"]
    entry = ps["expected_in_a"][0]
    assert entry["hire_date"] == "2026-12-20" and entry["paygroup"] == "BW"
    assert "2026-12-15" in entry["note"] and "900" == entry["value"]
    assert ps["ok"] is True                       # expected entries never fail


def test_hire_before_coverage_stays_gap(tables):
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
               ["e9", "900", "A", "2020-01-01", "2020-01-01", "BW"]])
    _reg_rows(tables, [["100", "BW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == ["900"] and not ps.get("expected_in_a")


def test_terminated_never_paid_stays_gap(tables):
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
               ["e9", "900", "T", "2019-05-01", "", "BW"]])
    _reg_rows(tables, [["100", "BW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == ["900"] and not ps.get("expected_in_a")


def test_unknown_hire_date_stays_gap(tables):
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
               ["e9", "900", "A", "", "", "BW"]])
    _reg_rows(tables, [["100", "BW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == ["900"] and not ps.get("expected_in_a")


def test_no_usable_pay_dates_everything_stays_gap(tables):
    # pay register without pay_group/pay_date columns: cannot judge -> gap
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
               ["e9", "900", "A", "2026-12-20", "2026-12-20", "BW"]])
    _csv(tables / "pay_register" / "pay_register.csv", ["employee_number"], [["100"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == ["900"] and not ps.get("expected_in_a")


def test_paygroup_with_post_hire_dates_stays_gap(tables):
    # hired before a covered date of THEIR paygroup: they should have been paid
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
               ["e9", "900", "A", "2026-11-01", "2026-11-01", "WW"]])
    _reg_rows(tables, [["100", "BW", "2026-12-15"], ["100", "WW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == ["900"] and not ps.get("expected_in_a")


def test_rehire_uses_last_hire_date(tables):
    # original hire ancient, rehired after coverage: expected, not a gap
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
               ["e9", "900", "A", "2015-03-01", "2026-12-20", "BW"]])
    _reg_rows(tables, [["100", "BW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == []
    assert [e["value"] for e in ps["expected_in_a"]] == ["900"]
    assert ps["expected_in_a"][0]["hire_date"] == "2026-12-20"


def test_delta_marks_fixed_new_recurring(tables):
    # 101 stays on the roster throughout so it is never a gap
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
                       ["e2", "101", "A", "2019-05-01", "", "BW"],
                       ["e3", "555", "A", "2020-01-01", "", "BW"]])
    _jsonl(tables / "company_pay_statements" / "cps.p2.jsonl", ["999"])
    reconcile.write_reconciliation(tables)
    first = reconcile.read_reconciliation(tables)

    # second extraction: 555 left the roster (fixed), 888 appeared (new), 999 persists
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
                       ["e2", "101", "A", "2019-05-01", "", "BW"]])
    _jsonl(tables / "company_pay_statements" / "cps.p3.jsonl", ["888"])
    reconcile.write_reconciliation(tables)
    second = reconcile.read_reconciliation(tables)

    assert second["delta_against"] == first["generated_at"]
    d = second["delta"]["employment_details_vs_pay_statements"]["only_in_a"]
    assert d["fixed"] == ["555"] and d["new"] == [] and d["recurring"] == []
    d_b = second["delta"]["employment_details_vs_pay_statements"]["only_in_b"]
    assert d_b["new"] == ["888"] and d_b["recurring"] == ["999"] and d_b["fixed"] == []


def test_first_build_has_no_delta(tables):
    reconcile.write_reconciliation(tables)
    report = reconcile.read_reconciliation(tables)
    assert report["delta_against"] is None
    for c in report["delta"].values():
        for side in c.values():
            assert side == {"new": [], "recurring": [], "fixed": []}


def test_corrupt_history_degrades_gracefully(tables):
    hpath = tables / "reconciliation_history.json"
    hpath.write_text("{not json", encoding="utf-8")
    reconcile.write_reconciliation(tables)
    report = reconcile.read_reconciliation(tables)
    assert report["delta_against"] is None
    assert report["ok"] is True  # the build itself is unaffected


def test_history_trims_to_thirty(tables):
    for i in range(31):
        _jsonl(tables / "company_pay_statements" / "cps.p9.jsonl", [str(700 + i)])
        reconcile.write_reconciliation(tables)
    history = json.loads((tables / "reconciliation_history.json").read_text())
    assert len(history) == 30


def test_date_in_job_anchors_expected(tables):
    # rehired 2026-12-01 but job starts 2026-12-20 (vacation): not yet payable
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
                       ["e2", "101", "A", "2019-05-01", "", "BW"],
                       ["e9", "900", "A", "2015-03-01", "2026-12-01", "BW", "2026-12-20"]])
    _reg_rows(tables, [["100", "BW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == []
    entry = ps["expected_in_a"][0]
    assert entry["start_date"] == "2026-12-20"   # the job start anchors, not the rehire
    assert entry["hire_date"] == "2026-12-01"
    assert "2026-12-15" in entry["note"]


def test_empty_start_date_recent_hire_expected(tables):
    # hired, but has not reported a start date: cannot have been paid yet
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
                       ["e2", "101", "A", "2019-05-01", "", "BW"],
                       ["e9", "900", "A", "2026-12-20", "2026-12-20", "BW", ""]])
    _reg_rows(tables, [["100", "BW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == []
    entry = ps["expected_in_a"][0]
    assert entry["start_date"] == ""
    assert "start date" in entry["note"]


def test_empty_start_date_old_hire_stays_gap(tables):
    # an OLD employee with no start date is a data problem, not an expected hire
    _emp_rows(tables, [["e1", "100", "A", "2020-01-01", "", "BW"],
                       ["e2", "101", "A", "2019-05-01", "", "BW"],
                       ["e9", "900", "A", "2019-05-01", "2019-05-01", "BW", ""]])
    _reg_rows(tables, [["100", "BW", "2026-12-15"]])
    ps = _flip_check(reconcile.build_reconciliation(tables))
    assert ps["only_in_a_values"] == ["900"] and not ps.get("expected_in_a")


def test_person_row_count_mismatch_fails_check(tables):
    # sets match but person_details carries a duplicate row: counts must agree
    _csv(tables / "person_details" / "person_details.csv",
         ["employee_id", "first_name", "last_name"],
         [["e1", "Ann", "Lee"], ["e2", "Bob", "Ng"], ["e1", "Ann", "Dup"]])
    report = reconcile.build_reconciliation(tables)
    c = _checks(report)["employment_details_vs_person_details"]
    assert c["only_in_a"] == 0 and c["only_in_b"] == 0          # sets agree
    assert c["a_rows"] == 2 and c["b_rows"] == 3
    assert c["ok"] is False and report["ok"] is False
