# Per-Request UKG API Logging Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every UKG API request made during an extraction run prints one line — method, path, status, elapsed ms — to the run's stdout (`run.log` when launched from the console).

**Architecture:** A single `requests` response hook attached to the `Session` inside `_client()` in the canonical pipeline module. All stages (and the estimate worker, as a free side effect) go through that client, so one hook covers everything; nothing estimate-specific is built.

**Tech Stack:** requests session hooks (dlt's `RESTClient` exposes its `requests.Session`), pytest with `capsys` — no HTTP in tests.

**Spec:** `docs/superpowers/specs/2026-12-18-request-logging-design.md`

## Global Constraints

- Never log secrets: headers and bodies are never printed; the line is only `METHOD path_url -> status (elapsed ms)` (`path_url` = path + non-secret query params).
- Always-on — no new env var or config key.
- Every log line ends with `flush=True` (child stdout is a file; without flush, `tail -f` is not live).
- Hook fires before `raise_for_status`, so failed statuses get their line and existing error behavior runs unchanged.
- Scope is extraction: no changes under `console/`.
- Run tests with `uv run pytest` from the repo root; the canonical module `ukg_extract_pipeline_dashboard.py` is the only pipeline file to edit (the `_nb` copy is deleted; tests guard the canonical module).

## Review Focus

1. **A 429/500 response** — expect its line printed like any other, then the existing error behavior unchanged. Pinned in Task 1 (`test_request_hook_prints_one_line` asserts a 429 line after the 200 line).
2. **Secret leakage** — the printed line must contain nothing but method, path+query, status, ms. Pinned by the exact full-output equality in `test_request_hook_prints_one_line`.
3. **Requests' hook protocol** — the hook must tolerate the extra positional/keyword args requests passes (`*args, **kwargs`) or every request would crash. Pinned by the hook's signature being exercised through the real call path in both tests.

---

### Task 1: Request log hook on the shared client

**Files:**
- Modify: `ukg_extract_pipeline_dashboard.py` (`_client()`, ~lines 218-241)
- Test: `tests/test_dashboard_standalone.py` (extend)

**Interfaces:**
- Consumes: existing `_client()` (builds `RESTClient` from dlt secrets); `Response` already imported at module top.
- Produces:
  - `_log_request_response(response, *args, **kwargs) -> None` — module-level requests response hook; prints exactly `f"{response.request.method} {response.request.path_url} -> {response.status_code} ({int(response.elapsed.total_seconds() * 1000)}ms)"` with `flush=True`.
  - `_client()` returns the RESTClient whose `session.hooks["response"]` is `[_log_request_response]` (assigned, not appended — each `_client()` call builds a fresh `Session`, so assignment is deterministic).

- [ ] **Step 1: Write the failing tests** (append to `tests/test_dashboard_standalone.py`, following the file's existing `monkeypatch.setenv` pattern)

```python
def test_request_hook_prints_one_line(capsys):
    """One line per response: method, path+query, status, elapsed ms — nothing else."""
    from datetime import timedelta

    import requests as rq

    from ukg_extract_pipeline_dashboard import _log_request_response

    req = rq.Request(
        method="GET",
        url="https://tenant.example.ultipro.com/payroll/v1/pay-register?payDate=2026-12-04&per_Page=500",
    ).prepare()
    resp = rq.Response()
    resp.status_code = 200
    resp.request = req
    resp.elapsed = timedelta(milliseconds=312)
    _log_request_response(resp)

    failing = rq.Response()
    failing.status_code = 429
    failing.request = req
    failing.elapsed = timedelta(milliseconds=88)
    _log_request_response(failing)

    assert capsys.readouterr().out == (
        "GET /payroll/v1/pay-register?payDate=2026-12-04&per_Page=500 -> 200 (312ms)\n"
        "GET /payroll/v1/pay-register?payDate=2026-12-04&per_Page=500 -> 429 (88ms)\n"
    )


def test_client_session_logs_every_request(monkeypatch):
    """The shared client's session carries the hook, so every stage logs."""
    monkeypatch.setenv("UKG_BASE_URL", "https://tenant.example.ultipro.com")
    client = _client()
    from ukg_extract_pipeline_dashboard import _log_request_response

    assert client.session.hooks["response"] == [_log_request_response]
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_dashboard_standalone.py::test_request_hook_prints_one_line tests/test_dashboard_standalone.py::test_client_session_logs_every_request -v`
Expected: FAIL — `ImportError: cannot import name '_log_request_response'`

- [ ] **Step 3: Implement the hook and attach it in `ukg_extract_pipeline_dashboard.py`**

Add `_log_request_response` (module level, near `_client()`, docstring noting headers/bodies are never logged) with the exact print from the Interfaces block, and change `_client()`'s tail to assign the hook before returning:

```python
    client = RESTClient(...)
    client.session.hooks["response"] = [_log_request_response]
    return client
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_dashboard_standalone.py -v`
Expected: PASS (all, including the pre-existing 7)

- [ ] **Step 5: Run the full suite and commit**

Run: `uv run pytest -q` → expect all pass.

```bash
git add ukg_extract_pipeline_dashboard.py tests/test_dashboard_standalone.py docs/superpowers/specs/2026-12-18-request-logging-design.md docs/superpowers/plans/2026-12-18-request-logging.md
git commit -m "feat: log one line per UKG API request in extraction runs

Co-Authored-By: Claude Code <noreply@anthropic.com>"
```
