# Company Pay Statements → one NDJSON file per API page

**Date:** 2026-12-10
**Status:** approved 2026-12-10

## Intent

Stage 2 (`company_pay_statements`) is the largest extract by far — 345 MB locally against
101 MB for the next-largest table (`payroll_deductions_history`), and ~6 GB on a production
tenant. It currently takes a very long time to finish. The DBAs who ingest this output accept
JSON and would rather have multiple files than one enormous one.

**Goal:** stage 2 writes one newline-delimited JSON file per API page, with filenames that sort
into the original request order.

**Non-goals:** changing any other stage's output format; changing the UKG API request shape;
building a new ingest loader.

**Anti-goals:** silently losing stage 2's metrics; leaving two competing copies of the pay
statement data on disk; changing the *types* the DBAs already parse.

## Why it is slow today

Three costs stack on the current path:

1. **Written twice.** dlt writes part files, then `_consolidate_table` concatenates them into
   `company_pay_statements.jsonl`. The jsonl branch (`:493-496`) does `part.read_text()` then
   `out.write()`, so every byte is also held in memory as a Python string.
2. **Nested data flattened into escaped strings.** `_flatten_for_file` (`:252`) turns the
   earnings / deductions / taxes / accruals arrays into JSON-in-a-JSON-string. Inflates the file
   and costs a `json.dumps` per nested field per row.
3. **Every row rebuilt recursively** by `decimalize_money` (`:181`), whose only purpose is
   making dlt infer `decimal` instead of `double` — a goal that disappears once we write the
   JSON ourselves.

## Current row contract (verified on a real record)

```json
{"grosswagescurrent":"5026.2", "netpaycurrent":"3724.83", "payrate":"0.0",
 "accruals":"[{\"amountcurrent\": 5.76, ...}]", "pretax": false,
 "_dlt_id":"...", "_dlt_load_id":"..."}
```

- Top-level money is a JSON **string**, because dlt's encoder always renders `Decimal` as a
  string. `_flatten_for_file`'s float cast (`:248`) only reaches money *inside* nested
  structures, which are then embedded as escaped strings.
- Nested array money is a JSON **number**.
- dlt adds `_dlt_id` and `_dlt_load_id` per row.

## Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| Tune dlt instead: `file_max_items` / `file_max_bytes` | dlt *can* split output into bounded files (default `buffer_max_items` 5000), so this needs no code. But filenames stay `{load_id}.{file_id}.jsonl` — dlt's layout placeholders are load-package level, so request order and provenance cannot be encoded. | Rejected — fails the "filename denotes an order" requirement |
| One JSON array per page | Valid single-document JSON, but requires buffering the page to close the array | Rejected |
| One `.json` per pay group | Fewest files, but individual files stay huge and lose the bounded-write property | Rejected — reintroduces the 6 GB problem |
| **One NDJSON file per page** | Cheapest to stream, bounded file size, filenames carry order | **Chosen** |

## Design

### Writer, not a dlt stage

Stage 2 stops going through `pipeline.run()`. It becomes a plain function that drives the same
`RESTClient` + `JsonBodyPagePaginator` loop it uses now and writes each page itself. This is
forced by dlt: every filesystem layout placeholder is load-package level, so dlt cannot name one
file per API request.

`load_all` gains a `DIRECT_STAGES` branch: listed stages are called directly, everything else
still runs through `pipeline.run`. Stage 1 still populates `_CACHE["pay_groups"]` in the same
process, so stage 2's dependency is unchanged, and `sorted()` at `:304` keeps request order
reproducible across runs.

### File names

```
<bucket>/ukg_extracts/company_pay_statements/
    company_pay_statements.00001.SALW.p0001.jsonl
    company_pay_statements.00002.SALW.p0002.jsonl
    company_pay_statements.00003.RETAIL.p0001.jsonl
```

Directory formula is unchanged and must be reused verbatim: `_extract_root() / DATASET / table`
(`:472`), which resolves to `<bucket>/ukg_extracts/company_pay_statements` because `_extract_root()`
already returns the bucket path ending in `/ukg_extracts` and `DATASET` is `"ukg_extracts"`.

- The 5-digit sequence is global across the run, zero-padded so lexical sort equals request
  order. That is the "filename denotes an order" requirement. Local data implies ~4,000 pages
  for 6 GB, so the ceiling holds with margin; past 100,000 pages lexical order would break.
- The counter advances **only when a file is written**, so names stay gapless and monotone.
- Pay group is a provenance slug: case preserved, anything outside `[A-Za-z0-9._-]` becomes `_`.
  Slug collisions are harmless — the global sequence still makes every name unique and ordered.
- Empty pages write no file. The paginator probes one page past the end (only when a group's
  rows are an exact multiple of 500, `update_state` `:88`) and yields `[]`.

### Row shape — decided: keep today's types

Rows stay **structurally nested** (real arrays, not escaped strings), while the *value types*
the DBAs already parse are preserved: top-level money as JSON strings, nested money as JSON
numbers. `_dlt_id` / `_dlt_load_id` disappear, which the user accepted.

This needs care, because one `json.dumps` call cannot render the same `Decimal` differently by
depth. The implementation is therefore a shallow transform, not an encoder hook:

- Do **not** call `decimalize_money` for this stage. Raw values already give nested money as
  numbers — exactly today's output — and skipping the recursive walk is the CPU saving.
- Stringify only the **top-level** keys in `MONEY_FIELDS`:
  `{k: str(v) if k in MONEY_FIELDS and isinstance(v, (int, float)) else v for k, v in row.items()}`.
  `str()` on a JSON-parsed number reproduces dlt's `Decimal`-as-string digits (`5026.2`, never
  `5026.20`), so no padding and no normalization.
- Serialize with `separators=(",", ":")` and `ensure_ascii=False`. The default separators would
  inflate every record and defeat the size motivation.

`decimalize_money` and `_flatten_for_file` **stay** as-is for the CSV stages — CSV cannot hold
nested structures, so its flattening is deliberate. Only stage 2 gets the new path.

### Rerun behaviour

Before writing, delete existing page files in the directory, and also the legacy consolidated
`company_pay_statements.jsonl`. Two notes:

- The glob `company_pay_statements.*.jsonl` does **not** match the legacy
  `company_pay_statements.jsonl` (it needs the extra `.`), so the legacy name is deleted
  explicitly. Without this the old 345 MB file survives and the anti-goal is breached.
- Deleting is destructive of existing extract data, matching today's `write_disposition="replace"`
  semantics. A shorter rerun must not leave stale pages behind.

### Partial runs — decided: write in place, no marker

No staging directory and no completion marker. Page files are written directly into the final
location, and the previous run's files are deleted before writing starts.

**Accepted risk, stated plainly:** a cancelled run (the console sends SIGTERM, escalating to
SIGKILL after 10s) or a mid-run failure leaves a truncated set of files with the previous good
set already gone, and nothing distinguishes truncated from complete. This is the user's explicit
choice; it is recorded here so it is not rediscovered as a bug later.

### Metrics

`record_pipeline_metrics` reads `pipeline.last_trace`, which after a direct stage would be
*stage 1's* trace — silently mislabelling stage 1's steps as stage 2. Stage 2 instead calls
`save_metrics_to_sqlite` with rows it builds itself.

Constraints from `metrics_logger.py` and `metrics_dashboard.py`:

- The INSERT binds all 15 columns by name (`:99-109`), so every key must be present —
  a partial dict raises `sqlite3.ProgrammingError`. Supply `None` for unused keys.
- `metrics_dashboard.py:133-140` sums `total_rows` only where `step == "extract"` and sums
  `file_size_bytes` only where `step` starts with `"load_job:"`. One row cannot satisfy both.
- `total_loads` is `df["load_id"].nunique()`, so a per-stage `load_id` would inflate it.

Decision: emit **two** rows per run — `step="extract"` (rows in `total_rows`, duration) and
`step="load_job:company_pay_statements"` with `job_state="loaded"` (bytes in `file_size_bytes`).
Set `load_id=None`. Set `has_exception=1` on failure so the "Failures Only" filter still works.
There is no page-count column; pages go in `job_count`.

### Loader plumbing

- `_consolidate_table` must skip stage 2, and `consolidate_all()` (`:502-506`) iterates every
  stage by default, so the skip must live in both. Blast radius if missed: the `*.jsonl` glob
  would concatenate the page files into one giant file **and unlink the pages** (`:497-498`).
- `load_all`'s `finally: record_pipeline_metrics(...)` (`:567-572`) and `print(info, ...)` (`:569`)
  both run unconditionally; `info` would be `None` for a direct stage. Branch both on
  `DIRECT_STAGES`.
- Print per-pay-group / per-page progress. Today `pipeline.run(progress="log")` supplies this,
  and the console surfaces a log tail.

### Sequencing

Per page: accumulate rows → write one file → discard. Peak memory is one page (≤ 500 rows),
which bounds both file size and the memory peak. Lowering `per_Page` shrinks both.

## Tests

`tests/` currently has no coverage of stage 2. Add a unit test that drives a fake 2-page
paginator and asserts:

- the filename set and its lexical order,
- that a shorter rerun leaves no stale page files behind,
- that top-level money serializes as a string and nested money as a number.

## What is left to the builder

- Whether `save_metrics_to_sqlite` gets a small shared helper or stage 2 builds its row dicts inline.
- Whether `datachecks/validate_paydates_and_paygroups.py` grows a glob/directory mode. Note it
  recurses into nested dict/list (`:60-75`), so with real nesting it will now inspect fields it
  previously could not see inside escaped strings — worth re-checking rather than assuming it
  still passes unchanged. It keeps working as-is, so this is optional follow-up.

## Out of scope / notes

- `ukg_extract_pipeline_dashboard_nb.py` is a stale marimo copy with no references anywhere. It
  holds an identical stage 2. Left untouched by explicit instruction; worth deleting separately.
- Only the module docstring (`:6`, `:14`) describes the file format; README describes tenant
  paths only and needs no change.
- `console/dltconfig.py` regenerates tenant configs against the same
  `<extracts_root>/<slug>/data_extracts` root, so the console path needs no change.
