"""parse_run_log: stage markers and per-request lines from run.log become
per-stage request counts and employee-id sets."""

from console.runprogress import parse_run_log

LOG = """\
=== stage: paygroup_payperiods -> csv
GET payroll/v1/paygroup-payperiods?page=1&per_Page=1000 -> 200 (120ms)
GET payroll/v1/paygroup-payperiods?page=2&per_Page=1000 -> 200 (95ms)
=== stage: company_pay_statements -> jsonl
POST payroll/v1/companies/pay-statements -> 200 (300ms)
=== stage: pay_register -> csv
GET payroll/v1/pay-register?payDate=2026-12-15T00%3A00%3A00.000Z&per_Page=1000&page=1 -> 200 (200ms)
=== stage: employee_employment_details -> csv
GET personnel/v1/employee-employment-details?employeeId=e1&per_Page=1000 -> 200 (50ms)
GET personnel/v1/employee-employment-details?employeeID=e2&per_Page=1000 -> 200 (61ms)
GET personnel/v1/employee-employment-details?employeeId=e1&per_Page=1000 -> 404 (12ms)
"""


def test_stages_in_order_and_current():
    parsed = parse_run_log(LOG)
    assert parsed["stages"] == ["paygroup_payperiods", "company_pay_statements",
                                "pay_register", "employee_employment_details"]
    assert parsed["current_stage"] == "employee_employment_details"


def test_request_counts_per_stage():
    parsed = parse_run_log(LOG)
    assert parsed["requests"] == {
        "paygroup_payperiods": 2,
        "company_pay_statements": 1,
        "pay_register": 1,
        "employee_employment_details": 3,
    }


def test_employee_ids_both_casings_deduped():
    parsed = parse_run_log(LOG)
    ids = parsed["employee_ids"]["employee_employment_details"]
    assert ids == {"e1", "e2"}


def test_no_markers_returns_empty_shape():
    parsed = parse_run_log("POST payroll/v1/companies/pay-statements -> 200 (5ms)\n")
    assert parsed == {"stages": [], "current_stage": None,
                      "requests": {}, "employee_ids": {}}


def test_truncated_marker_ignored():
    parsed = parse_run_log(LOG + "=== stage: pay_regis")
    assert parsed["current_stage"] == "employee_employment_details"
    assert parsed["stages"][-1] == "employee_employment_details"
