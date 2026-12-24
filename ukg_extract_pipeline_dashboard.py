"""UKG Pro data extracts pipeline — REST API -> CSV/JSONL files (filesystem destination).

Runs stages strictly in dependency order (per extract spec):

1. paygroup_payperiods          full pull; collects in-range pay dates + pay groups
2. company_pay_statements  one POST per pay group -> one NDJSON file per page
3. pay_register                 one GET per in-range pay date; collects employee IDs
5. payroll_deductions_history   one GET per in-range pay date
6. employee_employment_details  one GET per employee ID from stage 3
7. employee_job_history_details one GET per employee ID
8. employee_compensation_details one GET per employee ID
9. person_details               one GET per employee ID
10. employee_demographic_details one GET per employee ID
11. employee_education           one GET per employee ID

Files land under {bucket_url}/ukg_extracts/ (see .dlt/config.toml); company_pay_statements writes one file per API page.
Credentials come from .dlt/secrets.toml via dlt.secrets (UKG_* keys) — never
read directly. Values are never printed or logged.

API contract (validated against the live tenant):
- company_pay_statements filters in the POST json body: payGroup (NOT
  companyId — a wrong companyId silently returns an empty list) +
  startDate/endDate; pagination via `page` in the body (no Link header),
  per_Page = size, pagesCount inert
- paygroup_payperiods paginates via the Link response header (rel="next")
- Auth: Authorization: Basic (service account) + us-customer-api-key and
  us-client-id tenant headers; partner-id on every request (global
  PARTNER_ID secret, required — a run fails fast without it)
- company_pay_statements response: top-level json array; `payidentifier`
  is unique

Usage:
    uv run python ukg_extract_pipeline_dashboard.py             # all stages
    # smoke test (fast stages only):
    # import ukg_extract_pipeline_dashboard as x
    # x.load_all(stages=["paygroup_payperiods", "company_pay_statements"])
"""

import csv
import json
import os
import re
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from typing import Any

import dlt
from dlt.common.pendulum import pendulum
from dlt.sources.helpers.rest_client import RESTClient
from dlt.sources.helpers.rest_client.auth import HttpBasicAuth
from dlt.sources.helpers.rest_client.paginators import BasePaginator, HeaderLinkPaginator
from dlt.sources.rest_api.config_setup import register_paginator
from requests import Request, Response

from metrics_logger import record_pipeline_metrics, save_metrics_to_sqlite

UKG_DATE_FMT = "%Y-%m-%dT%H:%M:%S.000Z"

# rows requested per page on every UKG REST request (platform max is 1000)
PER_PAGE: int = 1000

# in-range window + cross-stage lookups, populated by earlier stages in the
# same process (load_all runs stages sequentially)
_RANGE: dict = {}
_CACHE: dict = {}


# ---------------------------------------------------------------------------
# REST helpers: POST-body paginator + money decimalization (self-contained)
# ---------------------------------------------------------------------------


class JsonBodyPagePaginator(BasePaginator):
    """Paginates by incrementing a `page` field inside the POST json body.

    Stops when a page comes back short (< the requested per_Page) or empty.
    """

    def __init__(self, page_key: str = "page", per_page_key: str = "per_Page") -> None:
        super().__init__()
        self.page_key = page_key
        self.per_page_key = per_page_key
        self.current_page = 0
        self.page_size: int | None = None

    def init_request(self, request: Request) -> None:
        if isinstance(request.json, dict):
            self.page_size = request.json.get(self.per_page_key)

    def update_state(self, response: Response, data: list[Any] | None = None) -> None:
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


def _secret_or_none(key: str) -> str | None:
    try:
        return dlt.secrets[key]
    except Exception:
        return None


def _range() -> tuple:
    """(start_dt, end_dt) for this run, from args or START_DATE/END_DATE."""
    if not _RANGE:
        end = _secret_or_none("END_DATE") or pendulum.now("UTC").strftime(UKG_DATE_FMT)
        start = _secret_or_none("START_DATE") or (
            pendulum.parse(end).subtract(days=30).strftime(UKG_DATE_FMT)
        )
        _RANGE["start"], _RANGE["end"] = pendulum.parse(start), pendulum.parse(end)
    return _RANGE["start"], _RANGE["end"]


def _log_request_response(response, *args, **kwargs) -> None:
    """Print one line per UKG API response: METHOD path+query -> status (ms).

    Requests response hook on the shared client's session, so every extraction
    stage (and estimate runs) leaves a progress trace on stdout. Headers and
    bodies are never logged — the line carries only method, path + query
    params, status code, and elapsed milliseconds.
    """
    print(
        f"{response.request.method} {response.request.path_url} -> "
        f"{response.status_code} ({int(response.elapsed.total_seconds() * 1000)}ms)",
        flush=True,
    )


def _client() -> RESTClient:
    """RESTClient with the tenant headers + Basic auth from secrets."""
    base_url = _secret_or_none("UKG_BASE_URL")
    if not base_url:
        raise RuntimeError(
            "UKG_BASE_URL is not configured; set the tenant API base URL secret/env"
        )
    headers = {
        "us-customer-api-key": dlt.secrets["UKG_API_KEY"],
        "us-client-id": dlt.secrets["UKG_CLIENT_ID"],
        "Accept": "application/json",
    }
    # every request carries partner-id: one global value, tenant-independent;
    # a missing value is a loud config error, never a header-less request
    try:
        partner_id = dlt.secrets["PARTNER_ID"]
    except Exception as exc:
        raise RuntimeError(
            "PARTNER_ID is not configured; every request must carry the "
            "partner-id header. Set it once in the shared dlt secrets."
        ) from exc
    headers["partner-id"] = partner_id
    client = RESTClient(
        base_url=base_url,
        headers=headers,
        auth=HttpBasicAuth(
            username=dlt.secrets["UKG_USERNAME"],
            password=dlt.secrets["UKG_PASSWORD"],
        ),
    )
    # fires before raise_for_status, so failed statuses log too; assigned (not
    # appended) because each _client() call builds a fresh Session
    client.session.hooks["response"] = [_log_request_response]

    # Session-level hooks do NOT fire for paginate()d requests: dlt attaches
    # its own per-request response hook (raise-for-status), and requests'
    # merge_hooks lets the request's hooks replace the session's. Wrap the
    # send path so ours is injected into every request's hooks, PREPENDED so
    # failed statuses still get their line before dlt's handler raises.
    original_send = client._send_request

    def _send_request_with_log(request, **kwargs):
        hooks = request.hooks.setdefault("response", [])
        if _log_request_response not in hooks:
            hooks.insert(0, _log_request_response)
        return original_send(request, **kwargs)

    client._send_request = _send_request_with_log
    return client


class _FileJsonEncoder(json.JSONEncoder):
    """JSON encoder that tolerates Decimal values inside nested structures."""

    def default(self, o: Any) -> Any:
        if isinstance(o, Decimal):
            return float(o)
        return super().default(o)


def _flatten_for_file(row: dict) -> dict:
    """Stringify nested list/dict fields so each endpoint writes ONE file."""
    return {
        k: json.dumps(v, cls=_FileJsonEncoder) if isinstance(v, (dict, list)) else v
        for k, v in row.items()
    }


def _fetch_all(client: RESTClient, path: str, params: dict) -> Iterator[dict]:
    """Yield all rows across Link-header pages (page param must be present)."""
    params = {**params, "page": params.get("page", 1)}
    for page in client.paginate(path, params=params, paginator=HeaderLinkPaginator()):
        for row in page:
            yield _flatten_for_file(decimalize_money(row))


def _worker_count() -> int:
    """Thread pool size from UKG_EXTRACT_WORKERS (default 8, min 1, max 50)."""
    try:
        workers = max(1, int(os.environ.get("UKG_EXTRACT_WORKERS", "8")))
    except ValueError:
        return 8
    # dlt's session HTTPAdapter sets pool_maxsize=50; past that, workers churn
    # connections and put excess requests in flight (429-storm foot-gun)
    return min(workers, 50)


# bounded-ahead submission: keep at most ~2x workers futures outstanding so
# finished results waiting for their submission-order turn stay bounded — a
# slow consumer never buffers the whole input's rows in memory
_CONCURRENCY_OUTSTANDING_MULTIPLIER = 2


def _map_concurrent(
    fn: Callable[[Any], Any], items: Sequence[Any], max_workers: int | None = None
) -> Iterator[Any]:
    """Run fn(item) over a bounded thread pool, yielding in submission order.

    Submits ahead of the consumer by at most ~2x workers items, so memory
    stays bounded even when the consumer is slower than the pool. The first
    worker exception cancels every not-yet-started future (and work past the
    chunk is never submitted at all) before it re-raises; a consumer
    abandoning the generator cancels the rest and lets the in-flight work
    finish inside the executor shutdown.
    """
    workers = _worker_count() if max_workers is None else max_workers
    workers = max(1, min(workers, len(items) or 1))
    if not items:
        return
    outstanding = max(1, workers * _CONCURRENCY_OUTSTANDING_MULTIPLIER)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = deque(items)
        futures: deque = deque()
        try:
            while pending and len(futures) < outstanding:
                futures.append(pool.submit(fn, pending.popleft()))
            while futures:
                result = futures.popleft().result()
                if pending:
                    futures.append(pool.submit(fn, pending.popleft()))
                yield result
        except BaseException:
            for future in futures:
                future.cancel()
            raise


def _in_range(date_str: str, start, end) -> bool:
    try:
        dt = pendulum.parse(date_str)
    except Exception:
        return False
    return start <= dt <= end


# ---------------------------------------------------------------------------
# stage 1
# ---------------------------------------------------------------------------


@dlt.resource(
    name="paygroup_payperiods",
    write_disposition="replace",
    # pin sparse/always-null UKG fields so the columns always materialize
    columns={
        "combine_nacha_file_name": {"data_type": "text"},
        "ob_type": {"data_type": "text"},
    },
)
def paygroup_payperiods() -> Iterator[dict]:
    """Full pay-period calendar pull; caches in-range pay groups + dates."""
    client = _client()
    start, end = _range()
    pay_groups: set = set()
    pay_dates: set = set()
    for row in _fetch_all(client, "payroll/v1/paygroup-payperiods", {"per_Page": PER_PAGE}):
        pg = row.get("payGroup")
        pd = row.get("payDate")
        if pg:
            pay_groups.add(pg)
        if pd and _in_range(pd, start, end):
            pay_dates.add(pd)
        yield row
    _CACHE["pay_groups"] = sorted(pay_groups)
    _CACHE["pay_dates"] = sorted(pay_dates)


# ---------------------------------------------------------------------------
# stage 2
# ---------------------------------------------------------------------------

_SLUG_UNSAFE = re.compile(r"[^A-Za-z0-9._-]")


def _pay_group_slug(pay_group: str) -> str:
    slug = _SLUG_UNSAFE.sub("_", str(pay_group)).lstrip(".")
    return slug or "_"


def _page_filename(group_index: int, pay_group: str, page: int) -> str:
    """group_index is the 1-based position of the pay group in sorted(pay_groups)."""
    return f"company_pay_statements.{group_index:05d}.{_pay_group_slug(pay_group)}.p{page:04d}.jsonl"


def _stringify_top_level_money(row: dict) -> dict:
    return {
        k: (str(v) if k in MONEY_FIELDS and isinstance(v, (int, float)) else v)
        for k, v in row.items()
    }


def _write_page(table_dir: Path, filename: str, rows: list[dict]) -> int:
    """Write one NDJSON page file; return its size in bytes."""
    page_path = table_dir / filename
    with open(page_path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n")
    return page_path.stat().st_size


def _clear_pay_statement_files(table_dir: Path) -> int:
    """Remove stale pay-statement pages plus the legacy consolidated file."""
    if not table_dir.is_dir():
        return 0
    stale = list(table_dir.glob("company_pay_statements.*.jsonl"))
    legacy = table_dir / "company_pay_statements.jsonl"
    if legacy.exists():
        stale.append(legacy)
    for path in stale:
        path.unlink()
    return len(stale)


@dlt.resource(
    name="company_pay_statements",
    write_disposition="replace",
    # pin sparse/always-null UKG field so the column always materializes
    columns={"companyphoneext": {"data_type": "text"}},
)
def company_pay_statements() -> Iterator[dict]:
    """One POST per pay group from stage 1 (JSONL output)."""
    pay_groups = _CACHE.get("pay_groups")
    if pay_groups is None:
        raise RuntimeError("run stage paygroup_payperiods first")
    client = _client()
    start, end = _range()
    for pay_group in pay_groups:
        body = {
            "startDate": start.strftime(UKG_DATE_FMT),
            "endDate": end.strftime(UKG_DATE_FMT),
            "payGroup": pay_group,
            "page": 1,
            "per_Page": PER_PAGE,
            "pagesCount": 1,
        }
        for page in client.paginate(
            "payroll/v1/companies/pay-statements",
            method="POST",
            json=body,
            paginator=JsonBodyPagePaginator(),
        ):
            for row in page:
                yield _flatten_for_file(decimalize_money(row))


def _run_group_pages(
    client: RESTClient,
    start_s: str,
    end_s: str,
    table_dir: Path,
    group_index: int,
    pay_group: str,
    progress: bool = False,
) -> dict:
    """Paginate one pay group (its own pages serial), writing each page file.

    Returns {"pay_group", "group_index", "pages", "rows", "bytes"} for pages
    actually written; the paginator's empty probe page writes nothing and has
    no counter effect beyond advancing the page number, so filenames stay
    gapless within the group. `progress` is accepted and ignored for per-page
    lines: under concurrency they would interleave, so only the parent's
    per-group done lines are printed.
    """
    body = {
        "startDate": start_s,
        "endDate": end_s,
        "payGroup": pay_group,
        "page": 1,
        "per_Page": PER_PAGE,
        "pagesCount": 1,
    }
    pages = rows_total = bytes_total = 0
    page_number = 0
    for page in client.paginate(
        "payroll/v1/companies/pay-statements",
        method="POST",
        json=body,
        paginator=JsonBodyPagePaginator(),
    ):
        page_number += 1
        rows = [_stringify_top_level_money(row) for row in page]
        if not rows:
            # paginator probing one page past the end: no file, no counter
            continue
        filename = _page_filename(group_index, pay_group, page_number)
        size = _write_page(table_dir, filename, rows)
        pages += 1
        rows_total += len(rows)
        bytes_total += size
    return {
        "pay_group": pay_group,
        "group_index": group_index,
        "pages": pages,
        "rows": rows_total,
        "bytes": bytes_total,
    }


def _run_company_pay_statements(*, progress: bool = False) -> dict:
    """Direct stage-2 runner: one NDJSON file per pay-statement page.

    Pay groups fan out on the thread pool, each group paginating its own pages
    serially; filenames carry the group's 1-based position in sorted(pay_groups)
    so pages sort by group before page number regardless of completion order.
    Returns {"pages": int, "rows": int, "bytes": int} for pages actually
    written.
    """
    pay_groups = _CACHE.get("pay_groups")
    if pay_groups is None:
        raise RuntimeError("run stage paygroup_payperiods first")
    client = _client()
    start, end = _range()
    start_s = start.strftime(UKG_DATE_FMT)
    end_s = end.strftime(UKG_DATE_FMT)
    table_dir = _extract_root() / DATASET / "company_pay_statements"
    _clear_pay_statement_files(table_dir)
    table_dir.mkdir(parents=True, exist_ok=True)

    def worker(item: tuple[int, str]) -> dict:
        group_index, pay_group = item
        return _run_group_pages(
            client, start_s, end_s, table_dir, group_index, pay_group, progress
        )

    pages_written = rows_written = bytes_written = 0
    # no list(): summaries are consumed as groups complete, so each done line
    # streams immediately and a mid-stage failure leaves earlier lines printed
    for summary in _map_concurrent(
        worker, list(enumerate(sorted(pay_groups), start=1))
    ):  # submission order == sorted-group order
        pages_written += summary["pages"]
        rows_written += summary["rows"]
        bytes_written += summary["bytes"]
        # unconditional: the production console runs with progress=False, and a
        # multi-hour pull must still show one line per pay group in its log tail
        print(
            f"company_pay_statements {summary['pay_group']}: done, "
            f"{summary['pages']} pages, {summary['rows']} rows, "
            f"{summary['bytes']} bytes",
            flush=True,
        )
    return {"pages": pages_written, "rows": rows_written, "bytes": bytes_written}


def _pay_statement_metric_rows(
    summary: dict,
    *,
    duration_sec: float,
    failed: bool = False,
    exception: str | None = None,
) -> list[dict]:
    """Metric rows for the direct stage-2 runner, keyed for save_metrics_to_sqlite.

    dlt's record_pipeline_metrics reads the previous stage's trace, so this
    stage records its own: an "extract" row carrying rows, and a
    "load_job:company_pay_statements" row carrying bytes. load_id stays None
    so these rows neither inflate the dashboard's load count nor show up in
    per-run durations.
    """
    recorded_at = pendulum.now("UTC").isoformat()

    def _row(step: str) -> dict:
        return {
            "recorded_at": recorded_at,
            "pipeline_name": "ukg_extracts_pipeline",
            "stage_name": "company_pay_statements",
            "load_id": None,
            "step": step,
            "started_at": None,
            "finished_at": None,
            "duration_sec": duration_sec,
            "has_exception": int(bool(failed)),
            "exception": exception,
            "total_rows": None,
            "job_count": summary["pages"],
            "job_id": None,
            "job_state": None,
            "file_size_bytes": None,
        }

    extract = _row("extract")
    extract["total_rows"] = summary["rows"]
    load_job = _row("load_job:company_pay_statements")
    load_job["job_state"] = "failed" if failed else "loaded"
    load_job["file_size_bytes"] = summary["bytes"]
    return [extract, load_job]


# stage 2 bypasses pipeline.run(): the runner writes its NDJSON pages itself
# and dlt's trace still belongs to the previous stage, so it records its own
# metrics and consolidation must never merge (and unlink) its page files
DIRECT_STAGE_FUNCS: dict[str, Callable[..., dict]] = {
    "company_pay_statements": _run_company_pay_statements,
}

# derived from the registry above so a future direct stage cannot be added to
# one and forgotten in the other
DIRECT_STAGES: frozenset[str] = frozenset(DIRECT_STAGE_FUNCS)


def _run_direct_stage(
    name: str, *, progress: bool = False, db_path: str = "pipeline_metrics.sqlite"
) -> None:
    """Run a direct stage and record its own metric rows, then re-raise failures."""
    start = pendulum.now("UTC")
    try:
        summary = DIRECT_STAGE_FUNCS[name](progress=progress)
    except Exception as exc:
        elapsed = (pendulum.now("UTC") - start).total_seconds()
        try:
            save_metrics_to_sqlite(
                _pay_statement_metric_rows(
                    {"pages": 0, "rows": 0, "bytes": 0},
                    duration_sec=elapsed,
                    failed=True,
                    exception=str(exc),
                ),
                db_path=db_path,
            )
        except Exception:
            pass  # a metrics failure must never mask the upstream failure
        raise
    elapsed = (pendulum.now("UTC") - start).total_seconds()
    save_metrics_to_sqlite(
        _pay_statement_metric_rows(summary, duration_sec=elapsed),
        db_path=db_path,
    )


# ---------------------------------------------------------------------------
# stages 3 + 5
# ---------------------------------------------------------------------------


def _per_pay_date(path: str):
    """Shared body for register/deductions: one request per in-range pay date."""
    dates = _CACHE.get("pay_dates")
    if dates is None:
        raise RuntimeError("run stage paygroup_payperiods first")
    client = _client()

    def rows_for(pay_date: str) -> list[dict]:
        return list(_fetch_all(client, path, {"payDate": pay_date, "per_Page": PER_PAGE}))

    for item_rows in _map_concurrent(rows_for, dates):
        yield from item_rows


@dlt.resource(name="pay_register", write_disposition="replace")
def pay_register() -> Iterator[dict]:
    """Pay register, one request per in-range pay date; caches employee IDs."""
    employee_ids: set = _CACHE.get("employee_ids", set())
    for row in _per_pay_date("payroll/v1/pay-register"):
        eid = row.get("employeeId")
        if eid:
            employee_ids.add(eid)
        yield row
    _CACHE["employee_ids"] = employee_ids
    _CACHE["pay_register_ran"] = True


@dlt.resource(
    name="payroll_deductions_history",
    write_disposition="replace",
    # pin sparse/always-null UKG fields so the columns always materialize
    columns={
        "batch_id": {"data_type": "text"},
        "dependent_record_id": {"data_type": "text"},
    },
)
def payroll_deductions_history() -> Iterator[dict]:
    """Deduction history lines, one request per in-range pay date."""
    yield from _per_pay_date("payroll/v1/payroll-deductions-history")


# ---------------------------------------------------------------------------
# stages 6-9
# ---------------------------------------------------------------------------


def _per_employee(path: str, id_param: str):
    """Shared body: one request per unique employee ID from stage 3."""
    if not _CACHE.get("pay_register_ran"):
        raise RuntimeError("run stage pay_register first")
    employee_ids = _CACHE.get("employee_ids")
    if not employee_ids:
        # The register ran but the window holds no pay dates: the employee
        # stages legitimately have nothing to fetch — write empty outputs
        # instead of failing the run.
        print(f"{path}: no in-range employees, writing empty output")
        return
    client = _client()

    def rows_for(employee_id: str) -> list[dict]:
        return list(_fetch_all(client, path, {id_param: employee_id, "per_Page": PER_PAGE}))

    for item_rows in _map_concurrent(rows_for, sorted(employee_ids)):
        yield from item_rows


@dlt.resource(
    name="employee_employment_details",
    write_disposition="replace",
    # pin sparse/always-null UKG fields so the columns always materialize
    columns={
        "clock_code": {"data_type": "text"},
        "suspension_date": {"data_type": "date"},
    },
)
def employee_employment_details() -> Iterator[dict]:
    """Employment details per employee (employeeId param)."""
    yield from _per_employee("personnel/v1/employee-employment-details", "employeeId")


@dlt.resource(name="employee_job_history_details", write_disposition="replace")
def employee_job_history_details() -> Iterator[dict]:
    """Job history rows per employee (employeeId param casing)."""
    yield from _per_employee("personnel/v1/employee-job-history-details", "employeeId")


@dlt.resource(
    name="employee_compensation_details",
    write_disposition="replace",
    # pin sparse/always-null UKG field so the column always materializes
    columns={"currency_code": {"data_type": "text"}},
)
def employee_compensation_details() -> Iterator[dict]:
    """Compensation snapshot per employee (employeeId param casing)."""
    yield from _per_employee("personnel/v1/compensation-details", "employeeId")


@dlt.resource(
    name="person_details",
    write_disposition="replace",
    # pin sparse/always-null UKG fields so the columns always materialize
    columns={
        "additional_name1": {"data_type": "text"},
        "additional_name2": {"data_type": "text"},
        "chk_cashing_inst_code": {"data_type": "text"},
        "date_deceased": {"data_type": "date"},
        "date_of_cobra_export": {"data_type": "date"},
        "date_of_cobra_letter": {"data_type": "date"},
        "integration_user_key": {"data_type": "text"},
        "nationality2": {"data_type": "text"},
        "nationality3": {"data_type": "text"},
    },
)
def person_details() -> Iterator[dict]:
    """Person details per employee (employeeId param casing)."""
    yield from _per_employee("personnel/v1/person-details", "employeeId")


@dlt.resource(name="employee_demographic_details", write_disposition="replace")
def employee_demographic_details() -> Iterator[dict]:
    """Demographic details per employee (employeeId param)."""
    yield from _per_employee("personnel/v1/employee-demographic-details", "employeeId")


@dlt.resource(name="employee_education", write_disposition="replace")
def employee_education() -> Iterator[dict]:
    """Education history per employee (employeeId param)."""
    yield from _per_employee("personnel/v1/employee-education", "employeeId")


# ---------------------------------------------------------------------------
# consolidation post-step: one file per table
# ---------------------------------------------------------------------------

DATASET = "ukg_extracts"


def _extract_root() -> Path:
    return Path(
        str(dlt.config["destination.filesystem.bucket_url"]).replace("file://", "")
    )


def _consolidate_table(table: str, fmt: str) -> None:
    """Merge a table's part files into one <table>.<fmt>, then remove parts.

    CSV parts may carry different headers (columns discovered mid-extract),
    so the merged file uses the union of all parts' columns in order.
    """
    if table in DIRECT_STAGES:
        # direct stages keep their per-page files: the *.jsonl glob would
        # concatenate every page into one file and unlink the pages
        return
    table_dir = _extract_root() / DATASET / table
    parts = sorted(p for p in table_dir.glob(f"*.{fmt}") if p.name != f"{table}.{fmt}")
    if not parts:
        return
    merged = table_dir / f"{table}.{fmt}"
    if fmt == "csv":
        fieldnames: list = []
        seen: set = set()
        for part in parts:
            with part.open(newline="") as f:
                for name in next(csv.reader(f)):
                    if name not in seen:
                        seen.add(name)
                        fieldnames.append(name)
        with merged.open("w", newline="") as out:
            writer = csv.DictWriter(out, fieldnames=fieldnames)
            writer.writeheader()
            for part in parts:
                with part.open(newline="") as f:
                    for row in csv.DictReader(f):
                        writer.writerow({k: row.get(k) for k in fieldnames})
    else:  # jsonl — plain line concatenation
        with merged.open("w") as out:
            for part in parts:
                out.write(part.read_text())
    for part in parts:
        part.unlink()
    print(f"consolidated {table} -> {merged.name}", flush=True)


def consolidate_all(stages: Sequence[str] | None = None) -> None:
    """Consolidate existing part files (any past run) into one file per table."""
    for name, fmt in STAGES:
        if stages is None or name in stages:
            _consolidate_table(name, fmt)


# ---------------------------------------------------------------------------
# sequential loader
# ---------------------------------------------------------------------------

# (stage, file format) in required execution order
STAGES: Sequence[tuple] = (
    ("paygroup_payperiods", "csv"),
    ("company_pay_statements", "jsonl"),
    ("pay_register", "csv"),
    ("payroll_deductions_history", "csv"),
    ("employee_employment_details", "csv"),
    ("employee_job_history_details", "csv"),
    ("employee_compensation_details", "csv"),
    ("person_details", "csv"),
    ("employee_demographic_details", "csv"),
    ("employee_education", "csv"),
)

STAGE_FUNCS = {
    "paygroup_payperiods": paygroup_payperiods,
    "company_pay_statements": company_pay_statements,
    "pay_register": pay_register,
    "payroll_deductions_history": payroll_deductions_history,
    "employee_employment_details": employee_employment_details,
    "employee_job_history_details": employee_job_history_details,
    "employee_compensation_details": employee_compensation_details,
    "person_details": person_details,
    "employee_demographic_details": employee_demographic_details,
    "employee_education": employee_education,
}


def load_all(
    start_date: str | None = None,
    end_date: str | None = None,
    stages: Sequence[str] | None = None,
    progress: bool = False,
) -> None:
    """Run extract stages sequentially, writing CSV/JSONL to data_extracts/.

    Args:
        start_date: Override range start (ISO8601). Defaults to START_DATE secret.
        end_date: Override range end (ISO8601). Defaults to END_DATE secret.
        stages: Subset of stage names to run; must respect dependencies
            (paygroup_payperiods before fan-outs, pay_register before employees).
        progress: Show progress logs (useful for long runs).
    """
    if start_date or end_date:
        _RANGE["start"] = pendulum.parse(start_date or _secret_or_none("START_DATE"))
        _RANGE["end"] = pendulum.parse(end_date or _secret_or_none("END_DATE"))

    pipeline = dlt.pipeline(
        pipeline_name="ukg_extracts_pipeline",
        destination="filesystem",
        dataset_name=DATASET,
        progress="log" if progress else None,
    )

    selected = [(name, fmt) for name, fmt in STAGES if stages is None or name in stages]
    for name, fmt in selected:
        print(f"=== stage: {name} -> {fmt}", flush=True)
        if name in DIRECT_STAGES:
            # bypass pipeline.run() and the dlt-trace metrics entirely: the
            # runner writes its own pages and records its own metrics
            _run_direct_stage(name, progress=progress)
            continue
        info = None
        try:
            info = pipeline.run(STAGE_FUNCS[name](), loader_file_format=fmt)
            print(info, flush=True)
            _consolidate_table(name, fmt)
        finally:
            record_pipeline_metrics(pipeline, info, stage_name=name)


if __name__ == "__main__":
    load_all()
