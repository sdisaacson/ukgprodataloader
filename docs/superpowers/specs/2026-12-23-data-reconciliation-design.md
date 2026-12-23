# Data Reconciliation improvements — design (2026-12-23)

## Intent

The tenant page's reconciliation block answers "do the exports agree with each
other?" Four changes, approved in conversation: name the block for what it is
(Data Reconciliation), make the pay-statements check read in the same order as
the other five, stop flagging recently-hired active employees as gaps when
their hire date explains the absence, and remember past runs so a fixed
problem stays visible instead of silently vanishing.

## Approaches considered

- **Label flip only vs direction flip (direction flip, chosen).** The
  "Missing on left / right" columns follow the data direction. Today the
  pay-statements check runs pay_statements→employment, so renaming the label
  alone would make the columns lie. The comparison direction in the backend
  flips with the label (`a` = Employment Details, `b` = Pay Statements) and
  the check id becomes `employment_details_vs_pay_statements`. All six checks
  then read "Employment Details ↔ X". No migration: delta history starts now.
- **Full history browser vs previous-run delta (delta, chosen).** The card
  compares against the previous run only — "2 new · 5 recurring · 3 fixed" —
  answering "did it get fixed?". Every run is still appended to an on-disk
  history (last 30 kept) for future digging. A history browser is deferred
  until wanted.
- **Separate recent-hire check vs annotation (annotation, chosen).** The
  expected-missing classification lives inside the
  `employment_details_vs_pay_statements` check: the same value set, one more
  sub-list. A separate check would duplicate the roster scan.

## Backend (console/reconcile.py)

- `CHECKS`: first tuple becomes
  `("employment_details_vs_pay_statements", EMPLOYMENT, "employee_number", PAGE_TABLE, "employeenumber")`.
- **Expected-missing classification.** For `only_in_a` values of that check
  (roster employees absent from Pay Statements): resolve status, hire dates,
  start dates, and paygroup (Employment Details row; paygroup from
  Pay Register when the roster lacks it). Expected iff the employee is ACTIVE
  and was not yet payable in the covered window. Payability anchors on the
  first present of `job_start_date` → `date_in_job` →
  `employee_status_start_date` (UKG exports today carry `date_in_job`, so
  that is the effective anchor; `job_start_date` is the first day reporting
  for the job and wins when UKG starts exporting it). With no start date at
  all the employee has not reported when they can start and cannot have been
  paid — expected, but only when `last_hire_date` is later than every covered
  pay date of their paygroup; an old employee with no start date is a data
  problem. The entry moves to a per-check `expected_in_a` list
  (`{value, name, hire_date, start_date, paygroup, note}`); it no longer
  fails the check. Terminated employees, employees with no start date and no
  recent rehire, and start dates older than coverage stay hard gaps in
  `only_in_a`. Column spellings verified against real exports at
  implementation time.
- **Roster row-count invariant.** `employee_employment_details` and
  `person_details` must agree on row count, not just on the value set: value
  sets can match while one side carries duplicate rows. The
  `employment_details_vs_person_details` check gains `a_rows`/`b_rows` and
  fails when they differ.
- **History + delta.** `reconciliation_history.json` beside
  `reconciliation.json`: one compact record per build (generated_at, files,
  per-check value lists, ok), last 30 kept. `build_reconciliation` computes a
  delta against the newest existing record before appending: per check, per
  side, `{new, recurring, fixed}` value lists (`fixed` = in previous run,
  absent now). The current report carries the delta; the UI shows it.

## Frontend (Tenant.jsx)

- Section heading `Data completeness` → `Data Reconciliation`.
- `CHECK_LABELS`: `employment_details_vs_pay_statements: "Employment Details ↔ Pay Statements"`.
- Under that check: expected-missing entries listed as expected (muted),
  distinct from gaps.
- Delta summary line above the checks: "vs last run (<date>): N new · M
  recurring · K fixed", with a Fixed-since-last-run list of the values.

## Non-goals

- No history browser page; no delta vs runs older than the previous one; no
  changes to the reconciliation API routes' shapes beyond additive fields.
  (Superseded amendment, recorded here because the non-goal named it: the
  original `original_hire_date`-only hire anchor was replaced by the
  start-date chain above per the user's UKG date semantics.)

## Left to the builder

- Exact CSV column names for paygroup/pay date in Pay Register and
  Employment Details (read from a real export; tests pin them).
- Where the expected-missing name enrichment reuses `_aid_index` vs a small
  roster index (either; keep streaming bounds).
