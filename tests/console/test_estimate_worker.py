# tests/console/test_estimate_worker.py
"""Unit tests for the estimate worker's pagination math (no HTTP)."""
from console.estimate_worker import (
    binary_search_last_page,
    last_page_from_links,
    total_from_last_page,
)


def link_for(page: int) -> dict:
    return {"last": {"url": f"https://x/payroll?per_Page=500&page={page}&foo=bar"}}


def test_last_page_from_links_parses_page_param():
    assert last_page_from_links(link_for(7)) == 7


def test_last_page_from_links_absent_returns_none():
    assert last_page_from_links({}) is None                      # no rel=last
    assert last_page_from_links({"last": {"url": "https://x"}}) is None  # no page param
    assert last_page_from_links({"last": {"url": "https://x?page=abc"}}) is None


def test_total_from_last_page():
    assert total_from_last_page(312, 9) == 8 * 500 + 312
    assert total_from_last_page(500, 2) == 1000


def test_binary_search_short_single_page():
    fetch = make_pages([120])           # one partial page
    assert binary_search_last_page(fetch) == (1, 120)
    assert fetch.calls == [1]


def test_binary_search_partial_last():
    fetch = make_pages([500, 500, 120])
    assert binary_search_last_page(fetch) == (3, 120)


def test_binary_search_exact_multiple():
    fetch = make_pages([500, 500, 500, 500, 0])
    assert binary_search_last_page(fetch) == (4, 500)


def test_binary_search_empty():
    fetch = make_pages([0])
    assert binary_search_last_page(fetch) == (0, 0)
    assert fetch.calls == [1]


def test_binary_search_deep_is_log_requests():
    fetch = make_pages([500] * 500 + [0])   # 500 full pages
    pages, rows = binary_search_last_page(fetch)
    assert (pages, rows) == (500, 500)
    assert len(fetch.calls) <= 21           # ~2·log2(500)+1, not 501


def make_pages(sizes: list[int]):
    """fetch_page(n) -> rows list of sizes[n-1]; records call order.

    Pages past the fixture read as empty, like a real endpoint past the end.
    """
    state = {"calls": []}

    def fetch(page: int) -> list:
        state["calls"].append(page)
        return [object()] * (sizes[page - 1] if page - 1 < len(sizes) else 0)

    fetch.calls = state["calls"]
    return fetch
