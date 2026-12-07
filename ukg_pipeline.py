"""UKG Pro pipeline (dlt rest_api core source).

Resources:
- pay_statements: POST {base_url}/payroll/v1/companies/pay-statements
- paygroup_payperiods: GET {base_url}/payroll/v1/paygroup-payperiods
- person_details: GET {base_url}/personnel/v1/person-details (all employees)
- employee_employment_details: GET {base_url}/personnel/v1/employee-employment-details
  (transformer: one call per employeeId from person_details)
- employee_job_history_details: GET {base_url}/personnel/v1/employee-job-history-details
  (transformer: job history rows per employeeId from person_details)
- employee_compensation_details: GET {base_url}/personnel/v1/compensation-details
  (transformer: current compensation snapshot per employeeId from person_details)
- pay_register: GET {base_url}/payroll/v1/pay-register (check-level register)
- payroll_deductions_history: GET {base_url}/payroll/v1/payroll-deductions-history
  (deduction history lines)

Contract (validated against the live tenant):
- pay_statements filters in the POST json body: payGroup (NOT companyId — a
  wrong companyId silently returns an empty list) + startDate/endDate;
  pagination via `page` in the body (no Link header), per_Page = size,
  pagesCount inert
- paygroup_payperiods paginates via the Link response header (rel="next")
- Auth: Authorization: Basic (service account) + us-customer-api-key and
  us-client-id tenant headers
- pay_statements response: top-level json array; `payidentifier` is unique

Usage:
    uv run python ukg_pipeline.py
    # or with explicit range:
    # import ukg_pipeline
    # ukg_pipeline.load_ukg_pay_statements(
    #     start_date="2020-01-01T00:00:00.000Z",
    #     end_date="2026-12-05T23:59:59.000Z",
    # )
"""

from typing import Any, List, Optional
from decimal import Decimal

import dlt
from dlt.common.pendulum import pendulum
from dlt.sources.helpers.rest_client.paginators import BasePaginator
from dlt.sources.rest_api import RESTAPIConfig, rest_api_resources
from dlt.sources.rest_api.config_setup import register_paginator
from requests import Request, Response

UKG_DATE_FMT = "%Y-%m-%dT%H:%M:%S.000Z"  # e.g. 2020-12-05T17:41:23.595Z


class JsonBodyPagePaginator(BasePaginator):
    """Paginates by incrementing a `page` field inside the POST json body.

    Stops when a page comes back short (< the requested per_Page) or empty.
    """

    def __init__(self, page_key: str = "page", per_page_key: str = "per_Page") -> None:
        super().__init__()
        self.page_key = page_key
        self.per_page_key = per_page_key
        self.current_page = 0
        self.page_size: Optional[int] = None

    def init_request(self, request: Request) -> None:
        if isinstance(request.json, dict):
            self.page_size = request.json.get(self.per_page_key)

    def update_state(self, response: Response, data: Optional[List[Any]] = None) -> None:
        rows = data if data is not None else response.json()
        count = len(rows) if isinstance(rows, list) else 0
        self.current_page += 1
        # full page -> maybe more; short/empty page -> done
        self._has_next_page = count >= (self.page_size or 1)

    def update_request(self, request: Request) -> None:
        if isinstance(request.json, dict):
            request.json = {
                **request.json,
                self.page_key: self.current_page + 1,
            }


register_paginator("json_body_page", JsonBodyPagePaginator)

# money fields found at parent or nested level; converted to Decimal so dlt
# infers exact decimal instead of double (never keep money in float)
MONEY_FIELDS = frozenset(
    {
        # nested (earnings, deductions, taxes, netpay, accruals)
        "amount",
        "amountytd",
        "amountcurrent",
        "balance",
        "basisamount",
        "employeeamount",
        "employeeamountytd",
        "employeramount",
        "employeramountytd",
        "payrate",
        # parent level
        "grosswagescurrent",
        "grosswagesytd",
        "netpaycurrent",
        "netpayytd",
        "deductionscurrent",
        "deductionsytd",
        "taxescurrent",
        "taxesytd",
        "federaltaxablewagescurrent",
        "federaltaxablewagesytd",
        # API key has odd casing; normalized variant covered too
        "federaladditionalamountWithheld",
        "federaladditionalamount_withheld",
        # personnel/v1/employee-employment-details (camelCase keys)
        "annualSalary",
        "hourlyPayRate",
        # personnel/v1/employee-job-history-details
        "otherRate1",
        "otherRate2",
        "otherRate3",
        "otherRate4",
        "periodPayRate",
        "piecePayRate",
        "weeklyPayRate",
        "percentChange",
        # personnel/v1/compensation-details
        "avgPayRateCurPer",
        "payPeriodPayRate",
        "totalAnnSalary",
        # payroll/v1/pay-register (check level)
        "checkAmount",
        "directDepositAmount",
        "netAmount",
        "suiGross",
        "totalDeductionAmount",
        "totalEarningsAmount",
        "totalShiftAmount",
        "totalTaxAmount",
        # payroll/v1/payroll-deductions-history
        "benefitAmount",
        "currentArrearsAmount",
        "customAmount1",
        "customAmount2",
        "deductionCalculationBasisAmt",
        "deferredCompensationCap",
        "deferredCompensationRegularCap",
        "employeeCurrentAmount",
        "employeeGoalAmount",
        "employeeGoalToDateAmount",
        "employeeOriginalAmount",
        "employerCurrentAmount",
        "employeeCalculationRateOrPercent",
        "employerCalculationRateOrPercent",
        "wageGarnishmentAdditionalArrearageAmount",
        "wageGarnishmentAmountExempt",
        "wageGarnishmentAmountExemptFromLevy",
        "wageGarnishmentAmountExemtFromGarn",
        "wageGarnishmentAmountSubjectToCS",
        "wageGarnishmentAmountSubjectToGarnishment",
        "wageGarnishmentDisposableIncome",
        "yearToDateDeferredCompensationCombinedAmount",
    }
)


def decimalize_money(item: dict) -> dict:
    """Map step: convert every money field (any depth) to Decimal."""

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {
                k: Decimal(str(v))
                if (k in MONEY_FIELDS and isinstance(v, (int, float)))
                else walk(v)
                for k, v in node.items()
            }
        if isinstance(node, list):
            return [walk(x) for x in node]
        return node

    return walk(item)


def _secret_or_none(key: str) -> Optional[str]:
    """Read an optional top-level key from .dlt/secrets.toml (never its value)."""
    try:
        return dlt.secrets[key]
    except Exception:
        return None


@dlt.source(name="ukg_pro")
def ukg_pro_source(
    pay_group: str = dlt.config.value,
    base_url: str = "https://servicet.ultipro.com",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    per_page: int = 500,
) -> Any:
    """Load pay statements from the UKG Pro API.

    Credentials (UKG_API_KEY, UKG_CLIENT_ID, UKG_USERNAME, UKG_PASSWORD)
    and default dates (START_DATE, END_DATE) are read from
    .dlt/secrets.toml under their existing top-level keys. Values are never
    printed or logged.

    Args:
        pay_group: Pay group filter, e.g. "RETAIL". From [sources.ukg_pro] in
            config.toml. WARNING: an unknown pay_group silently returns no rows.
        base_url: Services host. Defaults to the tenant gateway servicet.ultipro.com.
        start_date: Range start, ISO8601. Defaults to START_DATE from secrets.
        end_date: Range end, ISO8601. Defaults to END_DATE from secrets.
        per_page: Page size sent as per_Page (default 500).

    Example:
        pipeline.run(ukg_pro_source())  # credentials auto-injected from TOML
        pipeline.run(
            ukg_pro_source(start_date="2020-01-01T00:00:00.000Z")
        )
    """
    # credentials from secrets.toml (existing keys), values stay out of context
    customer_api_key = dlt.secrets["UKG_API_KEY"]
    client_id = dlt.secrets["UKG_CLIENT_ID"]
    username = dlt.secrets["UKG_USERNAME"]
    password = dlt.secrets["UKG_PASSWORD"]

    if end_date is None:
        end_date = _secret_or_none("END_DATE")
    if end_date is None:
        end_date = pendulum.now("UTC").strftime(UKG_DATE_FMT)
    if start_date is None:
        start_date = _secret_or_none("START_DATE")
    if start_date is None:
        start_date = pendulum.parse(end_date).subtract(days=30).strftime(UKG_DATE_FMT)

    config: RESTAPIConfig = {
        "client": {
            "base_url": base_url,
            "headers": {
                "us-customer-api-key": customer_api_key,
                "us-client-id": client_id,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            "auth": {
                "type": "http_basic",
                "username": username,
                "password": password,
            },
        },
        "resource_defaults": {
            "write_disposition": "replace",
        },
        "resources": [
            {
                "name": "pay_statements",
                "endpoint": {
                    "path": "payroll/v1/companies/pay-statements",
                    "method": "POST",
                    "json": {
                        "startDate": pendulum.parse(start_date).strftime(UKG_DATE_FMT),
                        "endDate": pendulum.parse(end_date).strftime(UKG_DATE_FMT),
                        "payGroup": pay_group,
                        "page": 1,
                        "per_Page": per_page,
                        "pagesCount": 1,
                    },
                    "paginator": "json_body_page",
                },
                "primary_key": "payidentifier",
                "columns": {
                    # present in payload but all-null on first load, so dlt
                    # cannot infer them without explicit hints
                    "companyphoneext": {"data_type": "text"},
                    "orglevel4": {"data_type": "text"},
                },
                "processing_steps": [
                    {"map": decimalize_money},
                ],
            },
            {
                # GET; API paginates via Link header (rel="next"), unlike
                # pay-statements. per_Page sets page size (page 1 is default).
                "name": "paygroup_payperiods",
                "endpoint": {
                    "path": "payroll/v1/paygroup-payperiods",
                    "params": {
                        "per_Page": 500,
                        # API emits the Link header only when `page` is
                        # present; paginator follows absolute Link URLs after
                        "page": 1,
                    },
                    "paginator": "header_link",
                },
                "primary_key": "payPeriodId",
            },
            {
                # GET; Link-header pagination (page param must be present);
                # returns ALL employees, one row each
                "name": "person_details",
                "endpoint": {
                    "path": "personnel/v1/person-details",
                    "params": {
                        "per_Page": 500,
                        "page": 1,
                    },
                    "paginator": "header_link",
                },
                "primary_key": "employeeId",
            },
            {
                # transformer: employment details for each employeeId from
                # person_details; one row per employee
                "name": "employee_employment_details",
                "endpoint": {
                    "path": "personnel/v1/employee-employment-details",
                    "params": {
                        "employeeID": "{resources.person_details.employeeId}",
                        "per_Page": 500,
                        "page": 1,
                    },
                    "paginator": "header_link",
                },
                "primary_key": "employeeID",
                "processing_steps": [
                    {"map": decimalize_money},
                ],
            },
            {
                # transformer: job history rows per employeeId from
                # person_details (note: employeeId casing differs from
                # employment-details' employeeID); multiple rows per employee
                "name": "employee_job_history_details",
                "endpoint": {
                    "path": "personnel/v1/employee-job-history-details",
                    "params": {
                        "employeeId": "{resources.person_details.employeeId}",
                        "per_Page": 500,
                        "page": 1,
                    },
                    "paginator": "header_link",
                },
                "primary_key": "systemId",
                "processing_steps": [
                    {"map": decimalize_money},
                ],
            },
            {
                # transformer: current compensation snapshot per employeeID
                "name": "employee_compensation_details",
                "endpoint": {
                    "path": "personnel/v1/compensation-details",
                    "params": {
                        "employeeId": "{resources.person_details.employeeId}",
                        "per_Page": 500,
                        "page": 1,
                    },
                    "paginator": "header_link",
                },
                "primary_key": "employeeID",
                "processing_steps": [
                    {"map": decimalize_money},
                ],
            },
            {
                # GET; check-level pay register for the pay group (~4k rows);
                # Link-header pagination. Doc also lists periodStartDate/
                # periodEndDate/payDate filters — format unconfirmed, so we
                # pull the full register for now
                "name": "pay_register",
                "endpoint": {
                    "path": "payroll/v1/pay-register",
                    "params": {
                        "payGroup": pay_group,
                        "per_Page": 500,
                        "page": 1,
                    },
                    "paginator": "header_link",
                },
                "primary_key": "checkId",
                "processing_steps": [
                    {"map": decimalize_money},
                ],
            },
            {
                # GET; deduction history lines for the pay group (~3.3k rows)
                "name": "payroll_deductions_history",
                "endpoint": {
                    "path": "payroll/v1/payroll-deductions-history",
                    "params": {
                        "payGroup": pay_group,
                        "per_Page": 500,
                        "page": 1,
                    },
                    "paginator": "header_link",
                },
                "primary_key": "recordId",
                "processing_steps": [
                    {"map": decimalize_money},
                ],
            },
        ],
    }

    yield from rest_api_resources(config)


def load_ukg_pay_statements(
    start_date: Optional[str] = None, end_date: Optional[str] = None
) -> None:
    """Run one dev-mode load: fresh dataset, all pages in the given range."""
    pipeline = dlt.pipeline(
        pipeline_name="ukg_pro_pipeline",
        destination="duckdb",
        dataset_name="ukg_pro_data",
        dev_mode=True,  # fresh dataset on every run while debugging
    )

    source = ukg_pro_source(start_date=start_date, end_date=end_date)
    load_info = pipeline.run(source)
    print(load_info)  # noqa: T201


if __name__ == "__main__":
    load_ukg_pay_statements()
