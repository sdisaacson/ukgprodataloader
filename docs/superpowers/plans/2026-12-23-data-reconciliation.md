# Data Reconciliation Improvements Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Truthful check ordering, expected-missing recent hires, and a previous-run delta so fixed reconciliation problems stay visible.

**Architecture:** All logic in `console/reconcile.py` (streaming, bounded by headcount); the report shape grows additive fields (`expected_in_a`, `delta`); a per-tenant `reconciliation_history.json` (last 30) feeds the delta. The Tenant page renders the renamed heading, flipped label, expected list, and delta line.

**Tech Stack:** Python/FastAPI backend, pytest; React SPA (no FE test infra — oxlint + build gate).

**Spec:** `docs/superpowers/specs/2026-12-23-data-reconciliation-design.md`

## Global Constraints

- Every export file is STREAMED; memory bounded by headcount, not record count (module docstring contract).
- The report is computed only in the background, never inside a page request.
- Check ids are stable keys for the delta; no id renames after Task 1.
- Expected-missing entries never fail a check; hard gaps always do.

## Review Focus

- A pay register whose pay_date column is absent or empty: every roster gap must stay a HARD gap (never silently "expected"). Pinned in Task 2.
- An employee whose paygroup has covered pay dates after their hire: hard gap, not expected. Pinned in Task 2.
- History file unreadable/corrupt: delta degrades to "no previous run", build still succeeds. Pinned in Task 3.
- A check id renamed between runs: old id's values must not leak into new id's delta. Pinned in Task 3.

---

### Task 1: Flip the pay-statements check direction and id

**Files:**
- Modify: `console/reconcile.py:35-48` (CHECKS tuple)
- Modify: `frontend/src/pages/Tenant.jsx` (CHECK_LABELS, section heading)
- Test: `tests/console/test_reconcile.py`

**Interfaces:**
- Produces: check id `employment_details_vs_pay_statements` with `a` = Employment Details roster side, `b` = Pay Statements; consumed by Tasks 2–3 and the frontend label map.

- [ ] **Step 1: RED test** — in the seeded reconcile fixture, assert the check id exists, `a_label` contains `employee_employment_details`, `b_label` contains `company_pay_statements`, and roster-only values land in `only_in_a_values` (pay-statement-only in `only_in_b_values`).
- [ ] **Step 2: Watch it fail** (`uv run pytest tests/console/test_reconcile.py -q`).
- [ ] **Step 3: Flip** the first CHECKS tuple and rename the id; update every `pay_statements_vs_employment_details` reference (frontend label map becomes "Employment Details ↔ Pay Statements"; heading → "Data Reconciliation").
- [ ] **Step 4: GREEN** — reconcile tests + full suite pass; `npm run build` clean.
- [ ] **Step 5: Commit** `refactor: reconciliation checks read Employment Details first`.

### Task 2: Expected-missing classification for recent hires

**Files:**
- Modify: `console/reconcile.py` (build_reconciliation + a roster/paydate scan helper)
- Test: `tests/console/test_reconcile.py`

**Interfaces:**
- Consumes: Task 1's check id; Employment Details columns `employee_number`, `employee_status_code`, `original_hire_date`, paygroup column (verified against a real export); Pay Register `pay_date` + paygroup column.
- Produces: per-check additive field `expected_in_a: [{value, name, hire_date, paygroup, note}]`; `only_in_a_values` holds only hard gaps; `ok` ignores expected entries.

- [ ] **Step 1: RED tests** — five cases, all on the Employment ↔ Pay Statements check: (a) active employee hired after every covered pay date of their paygroup → in `expected_in_a`, not in `only_in_a_values`, check `ok` stays true; (b) hire date before a covered paygroup pay date → hard gap; (c) terminated employee never paid → hard gap; (d) unknown hire date → hard gap; (e) pay register with no usable pay dates → everything stays a hard gap.
- [ ] **Step 2: Watch them fail.**
- [ ] **Step 3: Implement** the roster scan (stream Employment Details + Pay Register once; per-paygroup covered pay-date sets; classify as specced; names via the existing person index).
- [ ] **Step 4: GREEN** — task tests + full suite.
- [ ] **Step 5: Commit** `feat: recently-hired employees reported as expected, not gaps`.

### Task 3: Run history + previous-run delta

**Files:**
- Modify: `console/reconcile.py` (history append/trim + delta computation; write_reconciliation)
- Test: `tests/console/test_reconcile.py`

**Interfaces:**
- Consumes: check ids fixed in Task 1.
- Produces: report field `delta: {<check>: {only_in_a: {new, recurring, fixed}, only_in_b: {...}}}`, `delta_against: <previous generated_at or null>`; `reconciliation_history.json` (last 30 records).

- [ ] **Step 1: RED tests** — (a) two consecutive builds with one gap removed → delta shows that value in `fixed`, a new value in `new`, unchanged in `recurring`; (b) first-ever build → `delta_against` null, empty delta lists; (c) corrupt history file → build succeeds, delta degrades to null; (d) 31 builds → history holds 30.
- [ ] **Step 2: Watch them fail.**
- [ ] **Step 3: Implement** history read/append/trim + delta; `write_reconciliation` persists history atomically with the manifest.
- [ ] **Step 4: GREEN** — full suite.
- [ ] **Step 5: Commit** `feat: reconciliation remembers runs — previous-run delta of fixed/new/recurring`.

### Task 4: SPA — heading, expected list, delta line

**Files:**
- Modify: `frontend/src/pages/Tenant.jsx` (ReconciliationCard section)

**Interfaces:**
- Consumes: Tasks 1–3 report fields verbatim.

- [ ] **Step 1: Render** expected entries under the Employment ↔ Pay Statements check as muted "expected" rows; delta summary line above the checks ("vs last run (<date>): N new · M recurring · K fixed") with a Fixed list; keep gaps styled as today.
- [ ] **Step 2: Verify** `npx oxlint` clean (only pre-existing warnings) and `npm run build` succeeds.
- [ ] **Step 3: Commit** `feat: reconciliation card shows expected hires and run delta`.

### Task 5: Docs + dev stack for testing

**Files:**
- Modify: `docs/console-api.md` (reconciliation shape additions, if the endpoint contract is documented there)
- Modify: `dev-compose.yaml` (no change expected — backend rebuild only)

- [ ] **Step 1:** grep docs/console-api.md for reconciliation fields; add `expected_in_a`/`delta` lines if the shape is documented.
- [ ] **Step 2:** `git add -f docs/...`; commit docs.
- [ ] **Step 3:** Rebuild + restart the dev stack (backend + frontend) and verify health (frontend 200, proxy 401 signed-out).
