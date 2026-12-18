"""Row-estimate worker: read-only UKG API walk → estimate.json.

Spawned by console/estimate.py; run via `python -m console.estimate_worker`
with cwd + DLT_HOME = tenant dir.
"""

import urllib.parse
from collections.abc import Callable

DEFAULT_PER_PAGE = 500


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
