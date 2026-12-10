# Console File Viewer (Perspective) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Per-tenant browsing of completed extract data (stage CSVs + pay-statement `.jsonl` pages) in a Perspective WASM data grid, embedded in the console behind its existing auth.

**Architecture:** Three ordinary FastAPI routes (no ASGI mounts → the existing auth dependency covers everything): a files-listing page, an Arrow-conversion endpoint (pyarrow), and a gated static route for the self-hosted viewer assets. File selection is a `<table>/<filename>` id resolved by a pure, unit-tested helper with strict containment. The WASM viewer runs fully client-side.

**Tech Stack:** FastAPI + Jinja2, pyarrow (csv/json readers + IPC), `@perspective-dev/viewer` + `viewer-datagrid` 5.12.0 npm tarballs (fetched at build, self-hosted), pytest.

**Spec:** `docs/superpowers/specs/2026-12-10-console-file-viewer-design.md`

## Global Constraints

- Only `console/extractfiles.py` (new), `console/routes.py`, `console/templates/*.html` (new `files.html`, `viewer.html`), `scripts/fetch_perspective_assets.sh` (new), `Dockerfile`, `.gitignore`, `tests/console/test_extractfiles.py` (new), `tests/console/test_routes_flow.py`, `docs/console-api.md` change.
- **No new Python dependencies.** pyarrow is already declared; perspective-python is forbidden (cp311-only).
- Pinned asset versions: `@perspective-dev/viewer` 5.12.0, `@perspective-dev/viewer-datagrid` 5.12.0 (tarball URLs `https://registry.npmjs.org/@perspective-dev/<name>/-/​<name>-5.12.0.tgz`).
- **Visibility rule ("just completed data"):** only `*.csv` directly inside a table dir, and `*.jsonl` only inside `company_pay_statements/`. Any dir starting with `_` and the dir `init` are never listed or served.
- **Path safety:** every file id is `<table>/<filename>` (exactly one `/`); resolve + `is_relative_to(tables_dir)`; unknown slug → 404 before any file access; traversal attempts → 404, never serve.
- Extract files live at `<extracts_root>/<slug>/data_extracts/ukg_extracts/<table>/<file>` where `extracts_root` comes from `appsettings.load_settings(app.state.settings_file).extracts_root` (same formula `dltconfig.regenerate_config` writes).
- All tests run with `uv run pytest`.

## Review Focus

Inputs and failure modes the spec implies but no single obvious test covers — each has its test in the task that owns the code:

1. `?file=` traversal attempts (`..%2F`, absolute paths, `_dlt_loads/…`, nested subdirs) — expect 404, never a file. (Task 2)
2. Unknown tenant slug on any files route — expect 404 before the filesystem is touched. (Task 3)
3. A tenant with no extracts at all (empty/missing tables dir) — the files page renders an empty state, no 500. (Task 3)
4. A `file` id whose table dir is fine but filename doesn't match the pattern (`table/sub/extra.csv`, `company_pay_statements/notes.csv` — csv under the jsonl-only dir) — expect 404. (Task 2)
5. Missing `?file=` on the data endpoint — expect FastAPI's 422 (pinned, not silently empty). (Task 3)

---

### Task 1: Asset fetch script + image wiring

**Files:**
- Create: `scripts/fetch_perspective_assets.sh`
- Modify: `Dockerfile` (one RUN line after `COPY . .`), `.gitignore` (add `console/static/`)

- [ ] **Step 1: Write the script**

```bash
#!/usr/bin/env bash
# Fetch the pinned Perspective viewer assets into console/static/perspective/.
# Used by the Dockerfile at build time; run it once for host-side console use.
set -euo pipefail

VERSION="5.12.0"
DEST="$(cd "$(dirname "$0")/.." && pwd)/console/static/perspective"

for name in viewer viewer-datagrid; do
  tmp="$(mktemp -d)"
  curl -fsSL --retry 3 -o "$tmp/$name.tgz" \
    "https://registry.npmjs.org/@perspective-dev/${name}/-/${name}-${VERSION}.tgz"
  mkdir -p "$DEST/$name"
  tar xzf "$tmp/$name.tgz" -C "$tmp"
  rm -rf "$DEST/$name"
  mv "$tmp/package/dist" "$DEST/$name/dist"
  rm -rf "$tmp"
done
echo "assets in $DEST"
```

- [ ] **Step 2: Run it and verify**

Run: `bash scripts/fetch_perspective_assets.sh && ls console/static/perspective/viewer/dist/cdn/perspective-viewer.js console/static/perspective/datagrid/dist/cdn/perspective-viewer-datagrid.js`
Expected: both files listed; `du -sh console/static/perspective` ≈ 4–8 MB.

- [ ] **Step 3: Ignore and bake**

Add `console/static/` to `.gitignore`. In `Dockerfile`, after `COPY . .` add:

```dockerfile
RUN bash scripts/fetch_perspective_assets.sh
```

- [ ] **Step 4: Commit**

```bash
git add scripts/fetch_perspective_assets.sh Dockerfile .gitignore
git commit -m "feat: fetch pinned perspective viewer assets"
```
(with body line: `Co-Authored-By: Claude Code <noreply@anthropic.com>`)

---

### Task 2: File discovery + safe resolution (pure helpers, TDD)

**Files:**
- Create: `console/extractfiles.py`
- Test: `tests/console/test_extractfiles.py` (create)

**Interfaces:**
- Produces:
  - `extract_tables_dir(extracts_root: Path, slug: str) -> Path` — `<extracts_root>/<slug>/data_extracts/ukg_extracts`
  - `discover_files(tables_dir: Path) -> list[dict]` — entries `{"table": str, "name": str, "rel": "<table>/<name>", "size": int}`, tables alphabetical, pages lexical within a table; only the visibility-rule files
  - `resolve_extract_file(tables_dir: Path, rel: str | None) -> Path | None` — the only function the data endpoint may trust

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_extractfiles.py
"""Extract-file discovery and the containment-checked resolver."""

from pathlib import Path

import pytest

from console.extractfiles import discover_files, extract_tables_dir, resolve_extract_file


@pytest.fixture()
def tables_dir(tmp_path):
    d = tmp_path / "data_extracts" / "ukg_extracts"
    (d / "paygroup_payperiods").mkdir(parents=True)
    (d / "paygroup_payperiods" / "paygroup_payperiods.csv").write_text("a,b\n1,2\n")
    (d / "company_pay_statements").mkdir(parents=True)
    (d / "company_pay_statements" / "company_pay_statements.00001.CABIWK.p0001.jsonl").write_text('{"a":1}\n')
    (d / "company_pay_statements" / "company_pay_statements.00002.CABIWK.p0002.jsonl").write_text('{"a":2}\n')
    # never-listed internals
    (d / "_dlt_loads").mkdir()
    (d / "_dlt_loads" / "ukg_extracts__1.0.jsonl").write_text("{}\n")
    (d / "init").mkdir()
    # a csv in a subdir — not a completed-data file
    (d / "company_pay_statements" / "notes.csv").write_text("x\n")
    return d


def test_tables_dir_formula(tmp_path):
    assert extract_tables_dir(tmp_path, "t1") == tmp_path / "t1" / "data_extracts" / "ukg_extracts"


def test_discover_lists_only_completed_data(tables_dir):
    files = discover_files(tables_dir)
    rels = [f["rel"] for f in files]
    assert "paygroup_payperiods/paygroup_payperiods.csv" in rels
    assert "company_pay_statements/company_pay_statements.00001.CABIWK.p0001.jsonl" in rels
    assert "company_pay_statements/company_pay_statements.00002.CABIWK.p0002.jsonl" in rels
    assert all(not r.startswith("_dlt") for r in rels)
    assert all(not r.startswith("init") for r in rels)
    assert "company_pay_statements/notes.csv" not in rels  # csv under the jsonl-only dir
    sizes = {f["rel"]: f["size"] for f in files}
    assert sizes["paygroup_payperiods/paygroup_payperiods.csv"] == 8


def test_discover_pages_sort_lexically(tables_dir):
    rels = [f["rel"] for f in discover_files(tables_dir)]
    pages = [r for r in rels if r.startswith("company_pay_statements/")]
    assert pages == sorted(pages)


def test_resolver_happy_path(tables_dir):
    p = resolve_extract_file(tables_dir, "paygroup_payperiods/paygroup_payperiods.csv")
    assert p is not None and p.name == "paygroup_payperiods.csv"


@pytest.mark.parametrize("bad", [
    None, "", "../secrets", "..%2Fsecrets", "paygroup_payperiods/../../x.csv",
    "_dlt_loads/ukg_extracts__1.0.jsonl", "init/x.jsonl",
    "company_pay_statements/notes.csv",
    "company_pay_statements/sub/dir/x.jsonl", "/etc/passwd",
    "company_pay_statements", "a/b/c.csv",
])
def test_resolver_rejects_everything_outside_the_rules(tables_dir, bad):
    assert resolve_extract_file(tables_dir, bad) is None


def test_resolver_missing_file_returns_none(tables_dir):
    assert resolve_extract_file(tables_dir, "paygroup_payperiods/nope.csv") is None
```

- [ ] **Step 2: Run to verify RED**

Run: `uv run pytest tests/console/test_extractfiles.py -q`
Expected: collection ImportError (`console.extractfiles` missing).

- [ ] **Step 3: Implement `console/extractfiles.py`**

```python
"""Discovery and safe resolution of completed extract files for viewing."""

import os

TABLES_SUBPATH = ("data_extracts", "ukg_extracts")
PAGE_TABLE = "company_pay_statements"


def extract_tables_dir(extracts_root, slug: str) -> Path:
    return Path(extracts_root) / slug / os.path.join(*TABLES_SUBPATH)


def _iter_tables(tables_dir: Path):
    if not tables_dir.is_dir():
        return
    for entry in sorted(tables_dir.iterdir(), key=lambda e: e.name):
        if entry.is_dir() and not entry.name.startswith("_") and entry.name != "init":
            yield entry


def discover_files(tables_dir: Path) -> list[dict]:
    files: list[dict] = []
    for table in _iter_tables(tables_dir):
        for f in sorted(table.iterdir(), key=lambda e: e.name):
            if not f.is_file():
                continue
            ok = f.name.endswith(".csv") or (table.name == PAGE_TABLE and f.name.endswith(".jsonl"))
            if ok:
                files.append({
                    "table": table.name,
                    "name": f.name,
                    "rel": f"{table.name}/{f.name}",
                    "size": f.stat().st_size,
                })
    return files


def resolve_extract_file(tables_dir: Path, rel: str | None) -> Path | None:
    if not isinstance(rel, str) or rel.count("/") != 1:
        return None
    table, _, name = rel.partition("/")
    if table.startswith("_") or table in ("init",) or not table or not name:
        return None
    allowed = name.endswith(".csv") or (table == PAGE_TABLE and name.endswith(".jsonl"))
    if not allowed or name != os.path.basename(name):
        return None
    candidate = (tables_dir / table / name).resolve()
    root = tables_dir.resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        return None
    return candidate
```

- [ ] **Step 4: Run to verify GREEN**

Run: `uv run pytest tests/console/test_extractfiles.py -q` → 9 passed.

- [ ] **Step 5: Commit**

```bash
git add console/extractfiles.py tests/console/test_extractfiles.py
git commit -m "feat: extract-file discovery with containment-checked resolution"
```

---

### Task 3: Routes, templates, route tests (TDD)

**Files:**
- Modify: `console/routes.py` (three routes), `console/templates/files.html` (new), `console/templates/viewer.html` (new), `console/templates/tenant.html` (one link line)
- Test: `tests/console/test_console_files.py` (create; reuse the `client` fixture pattern from `tests/console/test_routes_flow.py` — including its `settings_file` tmp path, which tests seed with `{"extracts_root": ..., "concurrency_cap": 1}`)

**Interfaces:**
- Consumes: Task 2 helpers; `appsettings.load_settings`; the auth-gated router.
- Produces: `GET /tenants/{slug}/files` (HTML), `GET /tenants/{slug}/files/view?file=<rel>` (HTML viewer page), `GET /tenants/{slug}/files/data?file=<rel>` (Arrow IPC bytes, `application/vnd.apache.arrow.file`), `GET /files-static/{name:path}` (gated static from `console/static/perspective/`).

- [ ] **Step 1: Write the failing tests**

```python
# tests/console/test_console_files.py
"""Files listing, Arrow data endpoint, gated static — auth, 404s, traversal."""

import json

import pyarrow as pa
import pyarrow.ipc as ipc
import pytest

from console.app import create_app


@pytest.fixture()
def seeded_client(client, tmp_path):
    extracts = tmp_path / "extracts"
    tables = extracts / "retail-department" / "data_extracts" / "ukg_extracts"
    (tables / "paygroup_payperiods").mkdir(parents=True)
    (tables / "paygroup_payperiods" / "paygroup_payperiods.csv").write_text("a,b\n1,2\n")
    (tables / "company_pay_statements").mkdir(parents=True)
    (tables / "company_pay_statements" / "company_pay_statements.00001.CABIWK.p0001.jsonl").write_text('{"a":1}\n')
    (tmp_path / "settings.json").write_text(json.dumps(
        {"extracts_root": str(extracts), "concurrency_cap": 1}))
    return client


def test_files_page_lists_completed_data(seeded_client):
    page = seeded_client.get("/tenants/retail-department/files")
    assert page.status_code == 200
    assert "paygroup_payperiods.csv" in page.text
    assert "company_pay_statements.00001.CABIWK.p0001.jsonl" in page.text


def test_files_page_empty_tenant_renders(client):
    assert client.get("/tenants/retail-department/files").status_code == 200


def test_unknown_slug_404(client):
    assert client.get("/tenants/nope/files").status_code == 404
    assert client.get("/tenants/nope/files/data", params={"file": "a/b.csv"}).status_code == 404


def test_data_endpoint_serves_arrow(seeded_client):
    r = seeded_client.get(
        "/tenants/retail-department/files/data",
        params={"file": "paygroup_payperiods/paygroup_payperiods.csv"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.apache.arrow.file")
    with pa.BufferReader(r.content) as buf:
        table = ipc.open_file(buf).read_all()
    assert table.column("a").to_pylist() == ["1"]


def test_data_endpoint_jsonl_page(seeded_client):
    r = seeded_client.get(
        "/tenants/retail-department/files/data",
        params={"file": "company_pay_statements/company_pay_statements.00001.CABIWK.p0001.jsonl"},
    )
    assert r.status_code == 200
    with pa.BufferReader(r.content) as buf:
        table = ipc.open_file(buf).read_all()
    assert table.column("a").to_pylist() == [1]


@pytest.mark.parametrize("bad", [
    "../../secrets", "_dlt_loads/x.jsonl", "company_pay_statements/notes.csv",
    "a/b/c.csv", "/etc/passwd", "company_pay_statements",
])
def test_data_endpoint_traversal_is_404(seeded_client, bad):
    assert seeded_client.get(
        "/tenants/retail-department/files/data", params={"file": bad}
    ).status_code == 404


def test_data_endpoint_missing_file_param_is_422(seeded_client):
    assert seeded_client.get("/tenants/retail-department/files/data").status_code == 422


def test_viewer_page_renders(seeded_client):
    r = seeded_client.get(
        "/tenants/retail-department/files/view",
        params={"file": "paygroup_payperiods/paygroup_payperiods.csv"},
    )
    assert r.status_code == 200
    assert "perspective-viewer" in r.text


def test_static_serves_perspective_assets_when_present(seeded_client, tmp_path, monkeypatch):
    import console.config as config
    static = config.CONSOLE_DIR / "static" / "perspective"
    probe = static / "probe.js"
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.write_text("console.log(1)\n")
    try:
        r = seeded_client.get("/files-static/probe.js")
        assert r.status_code == 200
        assert r.headers["content-type"].startswith(("text/javascript", "application/javascript"))
    finally:
        probe.unlink()


def test_static_traversal_is_404(seeded_client):
    assert seeded_client.get("/files-static/..%2F..%2Fsecrets.toml").status_code == 404
    assert seeded_client.get("/files-static/../pyproject.toml").status_code == 404
```

- [ ] **Step 2: Run to verify RED**

Run: `uv run pytest tests/console/test_console_files.py -q`
Expected: 404s on the new routes (no routes exist) — most tests fail.

- [ ] **Step 3: Implement**

`console/routes.py` — add imports (`from fastapi.responses import FileResponse, HTMLResponse`; `import pyarrow as pa`, `pyarrow.csv`, `pyarrow.json`, `pyarrow.ipc`; `from console import extractfiles`) and:

- `GET /tenants/{slug}/files` — `_tenant_or_404`; `tables_dir = extractfiles.extract_tables_dir(appsettings.load_settings(_settings_file(request)).extracts_root, slug)`; render `files.html` with `{"tenant": tenant, "files": extractfiles.discover_files(tables_dir)}`.
- `GET /tenants/{slug}/files/view` — same resolution; `file: str = Query(default="")`; render `viewer.html` with `{"tenant": tenant, "file": file, "data_url": f"/tenants/{slug}/files/data?file={urllib.parse.quote(file)}"}`; an id that fails `resolve_extract_file` → 404 (the page only renders for real files).
- `GET /tenants/{slug}/files/data` — `_tenant_or_404`; resolve; `None` → 404. CSV → `pa.Table.from_pylist(list(csv.DictReader(...)))` is NOT wanted — use `pyarrow.csv.read_csv(path)`; NDJSON → `pyarrow.json.read_json(path)`; write IPC file format to a `pa.BufferOutputStream`, respond `FileResponse`-style via `Response(content=sink.getvalue().to_pybytes(), media_type="application/vnd.apache.arrow.file")`.
- `GET /files-static/{name:path}` — resolve against `config.CONSOLE_DIR / "static" / "perspective"` with the same containment discipline (`Path(name)` has no `..` parts after `resolve()` + `is_relative_to`); missing/outside → 404; serve `FileResponse` with a JS/CSS/WASm-appropriate media type (starlette guesses via mimetypes — acceptable).

`console/templates/files.html` — extends `base.html`; groups `files` by `table` (Jinja `groupby`); each entry links to the viewer page. Empty group list → "No completed extracts yet."

`console/templates/viewer.html` — standalone minimal page: loads `/files-static/perspective/viewer/dist/cdn/perspective-viewer.js` and `/files-static/perspective/datagrid/dist/cdn/perspective-viewer-datagrid.js`, `<perspective-viewer id="viewer">`, fetches `{{ data_url }}` → `ArrayBuffer` → `viewer.load(...)`. Title shows the file name; a back-link to the files page.

`console/templates/tenant.html` — under the metrics link: `<p><a href="/tenants/{{ tenant.slug }}/files">📁 Extract files</a></p>`.

- [ ] **Step 4: Run to verify GREEN**

Run: `uv run pytest tests/console/test_console_files.py -q` → all passing; then `uv run pytest -q` full suite.

- [ ] **Step 5: Commit**

```bash
git add console/routes.py console/templates/files.html console/templates/viewer.html console/templates/tenant.html tests/console/test_console_files.py
git commit -m "feat: per-tenant extract file viewer routes with arrow data endpoint"
```

---

### Task 4: Docs, image build, live smoke

**Files:**
- Modify: `docs/console-api.md` (three route rows + a short section)

- [ ] **Step 1: Document** — add `/tenants/{slug}/files`, `/tenants/{slug}/files/view`, `/tenants/{slug}/files/data`, `/files-static/{name}` to the endpoint table and a paragraph under "Endpoints in detail" (scope rule, Arrow media type, asset fetching note).
- [ ] **Step 2: Build + smoke** — `podman build -t ukg-console:latest .` (build runs the asset fetch), run with mounts, login, and verify: `/tenants/testtenant/files` lists the real CSV + page files; `/tenants/testtenant/files/data?file=…` returns bytes starting with `ARROW1` (magic); `/files-static/perspective/viewer/dist/cdn/perspective-viewer.js` is 200; traversal attempt → 404.
- [ ] **Step 3: Commit**

```bash
git add docs/console-api.md
git commit -m "docs: file viewer routes in the console API contract"
```

## Notes for the executor

- `pyarrow.json.read_json` parses nested objects/arrays into struct/list columns — that is the accepted v1 shape (spec).
- The static route exists for viewer assets only; it must not become a general file server (containment + the single fixed root).
- `console/static/` is generated (gitignored). Host runs need `scripts/fetch_perspective_assets.sh` once; the Dockerfile runs it at build.
- If `pyarrow.csv.read_csv` chokes on any extract CSV quirk, fall back to `pyarrow.csv.open_csv` streaming loop — do not add pandas to the path.
