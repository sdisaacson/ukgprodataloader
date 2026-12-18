"""HTTP routes for the UKG extracts console: tenant list, tenant pages, runs, settings."""

import itertools
import json
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.csv  # noqa: F401 — binds pa.csv
import pyarrow.json  # noqa: F401 — binds pa.json
import pyarrow.ipc
from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

from console import appsettings, config, estimate, extractfiles, registry, runner, secretsio

router = APIRouter()

PLACEHOLDER = "saved · leave blank to keep"

# form field name -> secrets.toml key, for the four secret inputs
SECRET_FIELDS = (
    ("api_key", "UKG_API_KEY"),
    ("client_id", "UKG_CLIENT_ID"),
    ("username", "UKG_USERNAME"),
    ("password", "UKG_PASSWORD"),
)


def _templates(request: Request):
    return request.app.state.templates


def _tenants_root(request: Request) -> Path:
    return request.app.state.tenants_root


def _settings_file(request: Request) -> Path:
    return request.app.state.settings_file


def _tenant_or_404(request: Request, slug: str) -> registry.Tenant:
    """Resolve a tenant or 404; callers must do this before any mutating call so a
    bad slug can never materialize a tenant directory (e.g. via start_run)."""
    try:
        return registry.get_tenant(_tenants_root(request), slug)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"unknown tenant: {slug}") from None


def _redirect(url: str, error: str | None = None) -> RedirectResponse:
    if error:
        url += ("&" if "?" in url else "?") + "error=" + urllib.parse.quote(error)
    return RedirectResponse(url, status_code=302)


def _set_display_name(tenant_dir: Path, display_name: str) -> None:
    f = tenant_dir / registry.TENANT_FILE
    data = json.loads(f.read_text(encoding="utf-8"))
    data["display_name"] = display_name
    f.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


@router.get("/")
def tenant_list(request: Request):
    tenants_root = _tenants_root(request)
    tenants = [
        {
            "slug": t.slug,
            "display_name": t.display_name,
            "state": runner.effective_status(
                registry.tenant_dir(tenants_root, t.slug)
            ).state,
        }
        for t in registry.list_tenants(tenants_root)
    ]
    return _templates(request).TemplateResponse(
        request, "tenants.html", {"tenants": tenants}
    )


@router.get("/tenants/new")
def new_tenant_form(request: Request, error: str = ""):
    return _templates(request).TemplateResponse(
        request,
        "new_tenant.html",
        {"error": error, "default_base_url": config.DEFAULT_BASE_URL},
    )


@router.post("/tenants/new")
def new_tenant_submit(
    request: Request,
    display_name: str = Form(default=""),
    base_url: str = Form(default=""),
    api_key: str = Form(default=""),
    client_id: str = Form(default=""),
    username: str = Form(default=""),
    password: str = Form(default=""),
):
    # validate base_url before create_tenant: a failed apply after a successful
    # create would leave a tenant directory without settings
    if not base_url.strip():
        return _templates(request).TemplateResponse(
            request, "new_tenant.html", {"error": "base_url must be non-empty"}
        )
    try:
        slug = registry.create_tenant(_tenants_root(request), display_name)
    except ValueError as e:
        return _templates(request).TemplateResponse(
            request, "new_tenant.html", {"error": str(e)}
        )
    secretsio.apply_settings_update(
        registry.tenant_dir(_tenants_root(request), slug),
        base_url=base_url,
        api_key=api_key,
        client_id=client_id,
        username=username,
        password=password,
    )
    return _redirect(f"/tenants/{slug}")


@router.get("/tenants/{slug}")
def tenant_page(request: Request, slug: str, error: str = ""):
    tenant = _tenant_or_404(request, slug)
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    saved = secretsio.read_secrets(tenant_dir)
    # UTC day, matching the runner's no-date defaults
    today = datetime.now(timezone.utc).date()
    status = runner.effective_status(tenant_dir)
    return _templates(request).TemplateResponse(
        request,
        "tenant.html",
        {
            "tenant": tenant,
            "error": error,
            "base_url": saved.get("UKG_BASE_URL", ""),
            "saved": {field: key in saved for field, key in SECRET_FIELDS},
            "placeholder": PLACEHOLDER,
            "status": status,
            "milestones": runner.read_milestones(tenant_dir, status.started),
            "default_start": (today - timedelta(days=30)).isoformat(),
            "default_end": today.isoformat(),
        },
    )


@router.post("/tenants/{slug}/settings")
def tenant_settings(
    request: Request,
    slug: str,
    display_name: str = Form(default=""),
    base_url: str = Form(default=""),
    api_key: str = Form(default=""),
    client_id: str = Form(default=""),
    username: str = Form(default=""),
    password: str = Form(default=""),
):
    _tenant_or_404(request, slug)  # guard before mutating anything
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    try:
        secretsio.apply_settings_update(
            tenant_dir,
            base_url=base_url,
            api_key=api_key,
            client_id=client_id,
            username=username,
            password=password,
        )
    except ValueError as e:
        return _redirect(f"/tenants/{slug}", str(e))
    if display_name.strip():
        _set_display_name(tenant_dir, display_name)
    return _redirect(f"/tenants/{slug}")


@router.post("/tenants/{slug}/run")
def tenant_run(
    request: Request,
    slug: str,
    start_date: str = Form(default=""),
    end_date: str = Form(default=""),
):
    _tenant_or_404(request, slug)  # guard before start_run (orphan-dir ruling)
    settings = appsettings.load_settings(_settings_file(request))
    try:
        runner.start_run(
            tenants_root=_tenants_root(request),
            slug=slug,
            repo_root=config.REPO_ROOT,  # absolute: the child resolves paths against it
            venv_python=config.VENV_PYTHON,
            extracts_root=settings.extracts_root,
            start_date=start_date or None,
            end_date=end_date or None,
            cap=settings.concurrency_cap,
        )
    except runner.RunError as e:
        return _redirect(f"/tenants/{slug}", e.reason)
    except ValueError:  # malformed start/end date; start_run validates before any state change
        return _redirect(f"/tenants/{slug}", "invalid dates")
    return _redirect(f"/tenants/{slug}")


@router.post("/tenants/{slug}/estimate")
def tenant_estimate(
    request: Request,
    slug: str,
    start_date: str = Form(default=""),
    end_date: str = Form(default=""),
):
    _tenant_or_404(request, slug)  # guard before start_estimate (orphan-dir ruling)
    try:
        estimate.start_estimate(
            tenants_root=_tenants_root(request),
            slug=slug,
            repo_root=config.REPO_ROOT,  # absolute: the child resolves paths against it
            venv_python=config.VENV_PYTHON,
            start_date=start_date or None,
            end_date=end_date or None,
        )
    except estimate.EstError as e:
        return _redirect(f"/tenants/{slug}", e.reason)
    except ValueError:  # malformed start/end date; start_estimate validates before any state change
        return _redirect(f"/tenants/{slug}", "invalid dates")
    return _redirect(f"/tenants/{slug}/estimate")


@router.get("/tenants/{slug}/estimate")
def tenant_estimate_page(request: Request, slug: str, error: str = ""):
    tenant = _tenant_or_404(request, slug)
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    return _templates(request).TemplateResponse(
        request,
        "estimate.html",
        {
            "tenant": tenant,
            "error": error,
            "status": estimate.effective_status(tenant_dir),
            "report": estimate.read_report(tenant_dir),
        },
    )


@router.post("/tenants/{slug}/cancel")
def tenant_cancel(request: Request, slug: str):
    _tenant_or_404(request, slug)  # guard before cancel_run
    try:
        runner.cancel_run(tenants_root=_tenants_root(request), slug=slug)
    except runner.RunError as e:
        return _redirect(f"/tenants/{slug}", e.reason)
    return _redirect(f"/tenants/{slug}")


@router.get("/tenants/{slug}/files")
def tenant_files(request: Request, slug: str):
    tenant = _tenant_or_404(request, slug)
    extracts_root = appsettings.load_settings(_settings_file(request)).extracts_root
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    return _templates(request).TemplateResponse(
        request,
        "files.html",
        {"tenant": tenant, "files": extractfiles.discover_files(tables_dir)},
    )


@router.get("/tenants/{slug}/files/view")
def tenant_file_view(request: Request, slug: str, file: str = Query(default="")):
    tenant = _tenant_or_404(request, slug)
    extracts_root = appsettings.load_settings(_settings_file(request)).extracts_root
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    path = extractfiles.resolve_extract_file(tables_dir, file)
    if path is None:
        raise HTTPException(status_code=404, detail=f"unknown extract file: {file}")
    numeric_columns = _numeric_columns_config(path)
    data_url = f"/tenants/{slug}/files/data?file={urllib.parse.quote(file, safe='')}"
    return _templates(request).TemplateResponse(
        request,
        "viewer.html",
        {
            "tenant": tenant,
            "file": file,
            "data_url": data_url,
            "numeric_columns": numeric_columns,
        },
    )


_NUMERIC_SAMPLE_ROWS = 1000

# light blue for numeric columns in the file viewer
_NUM_TINT = "#60a5fa"


def _numeric_columns_config(path: Path) -> dict[str, dict[str, str]]:
    """`columns_config` for the viewer's restore(): light-blue text per numeric
    column. The fg_color grammar follows the engine type of the column:
    `.jsonl` columns keep real numeric types and take sign-split gradient
    stops (first negative, last positive — equal stops make every value read
    the same light blue), while `.csv` columns ship as strings and take a
    single hex color.
    """
    names = _numeric_jsonl_columns(path) if path.suffix == ".jsonl" else _numeric_csv_columns(path)
    if path.suffix == ".jsonl":
        fg_color = f"linear-gradient(to right, {_NUM_TINT} 0%, {_NUM_TINT} 100%)"
    else:
        fg_color = _NUM_TINT
    return {name: {"fg_mode": "color", "fg_color": fg_color} for name in names}


def _floatish(value: str) -> bool:
    """True when a cell reads as a plain number; thousands commas allowed."""
    v = value.strip()
    if not v:
        return False
    for candidate in (v, v.replace(",", "")):
        if candidate.lower().lstrip("-+").rstrip(".") in {"nan", "inf", "infinity"}:
            continue
        try:
            float(candidate)
            return True
        except ValueError:
            continue
    return False


def _numeric_csv_columns(path: Path) -> list[str]:
    """Column names whose sampled values all parse as numbers.

    Extract CSVs are served as all-string columns (values must display exactly
    as written), so the viewer cannot tell numeric columns from their Arrow
    type; this content check is what lets the page tint them.
    """
    import csv as _csv

    numeric: dict[int, bool] = {}
    seen: dict[int, bool] = {}
    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            reader = _csv.reader(fh)
            try:
                header = next(reader)
            except StopIteration:
                return []
            for row in itertools.islice(reader, _NUMERIC_SAMPLE_ROWS):
                for i, cell in enumerate(row[: len(header)]):
                    if not cell.strip():
                        continue
                    seen[i] = True
                    if not _floatish(cell):
                        numeric[i] = False
                    elif i not in numeric:
                        numeric[i] = True
    except (OSError, UnicodeDecodeError, _csv.Error):
        return []
    return [header[i] for i in range(len(header)) if numeric.get(i) and seen.get(i)]


def _numeric_jsonl_columns(path: Path) -> list[str]:
    """Column names whose sampled values are all JSON numbers (bools excluded)."""
    is_num: dict[str, bool] = {}
    seen: dict[str, bool] = {}
    try:
        with path.open(encoding="utf-8") as fh:
            lines = (ln for ln in fh if ln.strip())
            for line in itertools.islice(lines, _NUMERIC_SAMPLE_ROWS):
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(row, dict):
                    continue
                for key, value in row.items():
                    if value is None:
                        continue
                    seen[key] = True
                    if not isinstance(value, (int, float)) or isinstance(value, bool):
                        is_num[key] = False
                    elif key not in is_num:
                        is_num[key] = True
    except (OSError, UnicodeDecodeError):
        return []
    return [k for k, n in is_num.items() if n and seen.get(k)]


def _stringify_nested(table: pa.Table) -> pa.Table:
    """Replace list/struct/map columns with their JSON text.

    Perspective's engine aborts on ragged list columns (e.g. a row whose
    deductions array holds 5 entries next to earnings holding 3); nested
    values ship as readable JSON strings instead, top-level columns as-is.
    """
    import json as _json

    for i, field in enumerate(table.schema):
        t = field.type
        if (
            pa.types.is_list(t)
            or pa.types.is_large_list(t)
            or pa.types.is_struct(t)
            or pa.types.is_map(t)
        ):
            col = table.column(i)
            as_str = pa.array(
                [None if v is None else _json.dumps(v, default=str) for v in col.to_pylist()]
            )
            table = table.set_column(i, field.with_type(pa.string()), as_str)
    return table


@router.get("/tenants/{slug}/files/data")
def tenant_file_data(request: Request, slug: str, file: str = Query(...)):
    _tenant_or_404(request, slug)
    extracts_root = appsettings.load_settings(_settings_file(request)).extracts_root
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    path = extractfiles.resolve_extract_file(tables_dir, file)
    if path is None:
        raise HTTPException(status_code=404, detail=f"unknown extract file: {file}")
    try:
        if path.suffix == ".jsonl":
            table = _stringify_nested(pa.json.read_json(path))
        else:
            # The DBAs' contract: values display exactly as written. Read every
            # CSV column as a string so inference can't rewrite "4500.00" to 4500.
            schema = pa.csv.read_csv(path).schema
            convert = pa.csv.ConvertOptions(column_types={f.name: pa.string() for f in schema})
            table = pa.csv.read_csv(path, convert_options=convert)
    except (pa.ArrowInvalid, pa.ArrowIOError, OSError) as exc:
        # partially-written or corrupt files are reachable from the listing;
        # a parse failure is a client-visible 4xx, never a 500
        raise HTTPException(
            status_code=400, detail=f"cannot parse {file}: {str(exc)[:200]}"
        ) from None
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, table.schema) as writer:
        writer.write_table(table)
    return Response(
        content=sink.getvalue().to_pybytes(),
        media_type="application/vnd.apache.arrow.file",
    )


@router.get("/files-static/{name:path}")
def files_static(name: str):
    root = (config.CONSOLE_DIR / "static" / "perspective").resolve()
    candidate = (root / name).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(candidate)


@router.get("/brand-static/{name:path}")
def brand_static(name: str):
    root = (config.CONSOLE_DIR / "static" / "brand").resolve()
    candidate = (root / name).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        raise HTTPException(status_code=404)
    return FileResponse(candidate)


@router.get("/settings")
def app_settings_form(request: Request, error: str = ""):
    s = appsettings.load_settings(_settings_file(request))
    return _templates(request).TemplateResponse(
        request,
        "settings.html",
        {
            "error": error,
            "extracts_root": str(s.extracts_root),
            "concurrency_cap": s.concurrency_cap,
        },
    )


@router.post("/settings")
def app_settings_submit(
    request: Request,
    extracts_root: str = Form(default=""),
    concurrency_cap: str = Form(default=""),
):
    try:
        cap = int(concurrency_cap)
    except ValueError:
        return _redirect("/settings", "concurrency_cap must be an integer")
    if cap < 1:
        return _redirect("/settings", "concurrency_cap must be at least 1")
    if not extracts_root.strip():
        return _redirect("/settings", "extracts_root must be non-empty")
    appsettings.save_settings(
        _settings_file(request),
        appsettings.AppSettings(extracts_root=Path(extracts_root), concurrency_cap=cap),
    )
    return _redirect("/settings")
