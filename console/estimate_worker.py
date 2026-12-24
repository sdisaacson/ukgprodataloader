"""Row-estimate worker: read-only UKG API walk → estimate.json.

Spawned by console/estimate.py; run via `python -m console.estimate_worker`
with cwd + DLT_HOME = tenant dir. Endpoints, auth, and pagination semantics
come from the canonical pipeline module — the estimate cannot drift from what
a run would actually request.
"""

import json
import os
import sys
import threading
import urllib.parse
from collections.abc import Callable
from pathlib import Path

from dlt.common.pendulum import pendulum
from dlt.sources.helpers.rest_client.paginators import HeaderLinkPaginator

from ukg_extract_pipeline_dashboard import UKG_DATE_FMT, _in_range, _map_concurrent

DEFAULT_PER_PAGE: int = 1000

# the per-employee stages (pipeline stage order); each reports a minimum
EMPLOYEE_FILE_STAGES = (
    "employee_employment_details",
    "employee_job_history_details",
    "employee_compensation_details",
    "person_details",
    "employee_demographic_details",
    "employee_education",
)


def last_page_from_links(links: dict) -> int | None:
    """Page number of the parsed Link header's rel="last" entry, or None.

    `links` follows requests' Response.links shape: {"last": {"url": ...}}.
    Anything absent, malformed, or unparsable reads as None so callers fall
    back to walking rel="next" pages.
    """
    url = (links.get("last") or {}).get("url")
    if not url:
        return None
    try:
        values = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("page")
        if not values:
            return None
        return int(values[0])
    except (TypeError, ValueError):
        return None


def total_from_last_page(rows_on_last: int, last_page: int, per_page: int = DEFAULT_PER_PAGE) -> int:
    """Full pages before the last, plus whatever the last page holds."""
    return (last_page - 1) * per_page + rows_on_last


def binary_search_last_page(
    fetch_page: Callable[[int], list], per_page: int = DEFAULT_PER_PAGE
) -> tuple[int, int]:
    """(pages, rows_on_last) for a paginated endpoint, in ~2·log2(pages) fetches.

    Predicate is monotone: pages run full (== per_page) up to the last page,
    which is partial-or-full, and everything past it is empty. Exponential
    doubling finds an empty page past the end; bisection finds the boundary.
    A partial page seen mid-search IS the last page.
    """
    first = fetch_page(1)
    if not first:
        return 0, 0
    if len(first) < per_page:
        return 1, len(first)
    lo, hi = 1, 2  # lo is full
    probe = fetch_page(hi)
    while len(probe) == per_page:  # exponential doubling
        lo, hi = hi, hi * 2
        probe = fetch_page(hi)
    if probe:  # partial non-empty page IS the last page
        return hi, len(probe)
    while hi - lo > 1:  # hi is empty; bisect for last full page
        mid = (lo + hi) // 2
        rows = fetch_page(mid)
        if not rows:
            hi = mid
        elif len(rows) < per_page:
            return mid, len(rows)  # partial page found during bisection
        else:
            lo = mid
    return lo, per_page


class CountingClient:
    """Wraps a dlt RESTClient, counting every API request it issues.

    Walks run concurrently, so the counter is lock-guarded: `api_requests`
    in the report is user-facing and must stay exact.
    """

    def __init__(self, rest):
        self.rest = rest
        self.count = 0
        self._lock = threading.Lock()

    def _bump(self) -> None:
        with self._lock:
            self.count += 1

    def paginate(self, path, params=None, paginator=None):
        for page in self.rest.paginate(path, params=params, paginator=paginator):
            self._bump()
            yield page

    def get(self, path, params=None):
        self._bump()
        return self.rest.get(path, params=params)

    def post(self, path, json=None):
        self._bump()
        return self.rest.post(path, json=json)


def _statement_fetch(client: CountingClient, body: dict, first_page: list):
    """fetch_page(n) for the pay-statements binary search; page 1 is memoized
    from the initial POST so the search's internal fetch(1) costs nothing."""
    memo: dict[int, list] = {1: first_page}

    def fetch_page(n: int) -> list:
        if n not in memo:
            memo[n] = client.post(
                "payroll/v1/companies/pay-statements", json={**body, "page": n}
            ).json()
        return memo[n]

    return fetch_page


def build_report(client, start, end) -> dict:
    """Walk the UKG API (read-only) and return the per-file row estimate.

    `start`/`end` are pendulum datetimes; `client` is a CountingClient (tests
    duck-type it). One print per stage — these land in estimate.log.
    """
    start_s, end_s = start.strftime(UKG_DATE_FMT), end.strftime(UKG_DATE_FMT)

    # stage 1: full calendar pull (not date-filtered — a run's CSV holds it all)
    groups_all: set = set()
    groups_in: set = set()
    dates_in: set = set()
    cal_rows = cal_pages = 0
    for page in client.paginate(
        "payroll/v1/paygroup-payperiods",
        params={"per_Page": DEFAULT_PER_PAGE, "page": 1},
        paginator=HeaderLinkPaginator(),
    ):
        cal_pages += 1
        cal_rows += len(page)
        for row in page:
            pg, pd = row.get("payGroup"), row.get("payDate")
            if pg:
                groups_all.add(pg)
            if pd and _in_range(pd, start, end):
                dates_in.add(pd)
                if pg:
                    groups_in.add(pg)
    print(
        f"estimate: calendar {cal_pages} pages, {cal_rows} rows, "
        f"{len(groups_all)} groups, {len(dates_in)} in-range pay dates",
        flush=True,
    )

    sorted_groups = sorted(groups_all)
    sorted_dates = sorted(dates_in)

    # stage 2: pay statements per calendar group (the run fans out on ALL of
    # them; the body's dates do the filtering — empties land in empty_groups)
    def stmt_worker(pay_group: str) -> dict | None:
        """First POST + binary search for one group; None marks it empty."""
        body = {
            "startDate": start_s,
            "endDate": end_s,
            "payGroup": pay_group,
            "page": 1,
            "per_Page": DEFAULT_PER_PAGE,
            "pagesCount": 1,
        }
        first = client.post("payroll/v1/companies/pay-statements", json=body).json()
        if not first:
            return None
        pages, rows_last = binary_search_last_page(
            _statement_fetch(client, body, first)
        )
        return {
            "pay_group": pay_group,
            "rows": total_from_last_page(rows_last, pages),
            "pages": pages,
        }

    stmt_groups: list[dict] = []
    stmt_empty: list[str] = []
    stmt_total = 0
    for pay_group, result in zip(
        sorted_groups, _map_concurrent(stmt_worker, sorted_groups)
    ):  # submission order == sorted_groups order
        if result is None:
            stmt_empty.append(pay_group)
        else:
            stmt_groups.append(result)
            stmt_total += result["rows"]
    print(
        f"estimate: pay statements {len(stmt_groups)} groups with rows, "
        f"{len(stmt_empty)} empty, {stmt_total} rows total",
        flush=True,
    )

    # stage 3: pay register walked fully (rows yield the unique employee set
    # that stages 6-9's minimum depends on), so its count is exact
    def register_worker(pay_date: str) -> tuple[int, int, list]:
        """Walk one pay date's register pages -> (pages, rows, employee_ids)."""
        pages = 0
        rows = 0
        eids: list = []
        for page in client.paginate(
            "payroll/v1/pay-register",
            params={"payDate": pay_date, "per_Page": DEFAULT_PER_PAGE, "page": 1},
            paginator=HeaderLinkPaginator(),
        ):
            pages += 1
            rows += len(page)
            eids.extend(
                row.get("employeeId") for row in page if row.get("employeeId")
            )
        return pages, rows, eids

    employee_ids: set = set()
    reg_rows = reg_pages = 0
    for pages, rows, eids in _map_concurrent(register_worker, sorted_dates):
        reg_pages += pages
        reg_rows += rows
        employee_ids.update(eids)
    print(
        f"estimate: pay register {reg_pages} pages, {reg_rows} rows, "
        f"{len(employee_ids)} unique employees",
        flush=True,
    )

    # stage 4: deductions via Link-header math (page 1 -> rel="last" -> last
    # page); no rel="last" means an exact rel="next" walk
    def deductions_worker(pay_date: str) -> int:
        """Row count for one pay date's deductions (header math or walk)."""
        params = {"payDate": pay_date, "per_Page": DEFAULT_PER_PAGE, "page": 1}
        resp = client.get("payroll/v1/payroll-deductions-history", params)
        last = last_page_from_links(resp.links)
        if last is None:
            rows = 0
            for page in client.paginate(
                "payroll/v1/payroll-deductions-history",
                params=params,
                paginator=HeaderLinkPaginator(),
            ):
                rows += len(page)
            return rows
        if last == 1:
            return len(resp.json())
        last_resp = client.get(
            "payroll/v1/payroll-deductions-history", {**params, "page": last}
        )
        return total_from_last_page(len(last_resp.json()), last)

    ded_rows = sum(_map_concurrent(deductions_worker, sorted_dates))
    print(f"estimate: payroll deductions {ded_rows} rows", flush=True)

    # stages 6-9: one GET per employee per endpoint in a real run, >= 1 row
    # each — reported as a minimum, costing the estimate zero requests
    print(
        f"estimate: employee files >= {len(employee_ids)} rows each "
        f"(minimum: one per unique employee), no requests",
        flush=True,
    )

    return {
        "generated_at": pendulum.now("UTC").isoformat(),
        "start": start_s,
        "end": end_s,
        "api_requests": client.count,
        "calendar": {
            "rows_total": cal_rows,
            "pages": cal_pages,
            "in_range_pay_dates": len(dates_in),
            "in_range_pay_groups": sorted(groups_in),
            "all_pay_groups": sorted_groups,
        },
        "pay_statements": {
            "groups": stmt_groups,
            "empty_groups": stmt_empty,
            "rows_total": stmt_total,
        },
        "pay_register": {
            "rows": reg_rows,
            "pages": reg_pages,
            "unique_employees": len(employee_ids),
        },
        "payroll_deductions": {"rows": ded_rows},
        "employee_files": {"minimum_rows": len(employee_ids), "files": list(EMPLOYEE_FILE_STAGES)},
    }


def _write_report(path: Path, report: dict) -> None:
    """Atomic write: a run or reader must never see a half-written report."""
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def main() -> int:
    # lazy imports: the worker process resolves tenant credentials and the
    # range exactly as a run does (DLT_HOME + START_DATE/END_DATE env), and
    # tests can patch both on the dashboard module
    from ukg_extract_pipeline_dashboard import _client, _range

    start, end = _range()
    report = build_report(CountingClient(_client()), start, end)
    # stamp the window so a later run can tell whether these totals apply to
    # its own Start/Stop dates (percent bars only trust a window match)
    report["start_date"] = start.date().isoformat()
    report["end_date"] = end.date().isoformat()
    _write_report(Path("estimate.json"), report)
    print(f"estimate done: {report['api_requests']} api requests -> estimate.json", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
