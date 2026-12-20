"""JSON API for the console SPA. Every route requires a verified Clerk
session (console/auth.py); errors are JSON `{"error": "<reason>"}` with 4xx
status — the frontend's apiFetch renders the reason inline."""

from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from pydantic import BaseModel

from console import appsettings, auth, compress, config, extractfiles, registry, runner, secretsio
from console.routes import _set_display_name, _settings_file, _tenants_root

api_router = APIRouter(prefix="/api", dependencies=[Depends(auth.require_auth)])


def _status_payload(status) -> dict:
    return {
        "state": status.state,
        "pid": status.pid,
        "started": status.started,
        "ended": status.ended,
        "exit_code": status.exit_code,
        "reason": status.reason,
        "start_date": status.start_date,
        "end_date": status.end_date,
    }


@api_router.get("/tenants")
def tenants_list(request: Request):
    tenants = registry.list_tenants(_tenants_root(request))
    out = []
    for tenant in tenants:
        status = runner.effective_status(registry.tenant_dir(_tenants_root(request), tenant.slug))
        out.append({
            "slug": tenant.slug,
            "display_name": tenant.display_name,
            "contact_email": tenant.contact_email,
            "status": _status_payload(status),
        })
    return out


@api_router.post("/tenants", status_code=201)
def tenant_create(request: Request, display_name: str = Form(default=""),
                  base_url: str = Form(default=""), api_key: str = Form(default=""),
                  client_id: str = Form(default=""), username: str = Form(default=""),
                  password: str = Form(default="")):
    try:
        slug = registry.create_tenant(_tenants_root(request), display_name)
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"error": str(e)})
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    secretsio.apply_settings_update(
        tenant_dir, base_url=base_url, api_key=api_key,
        client_id=client_id, username=username, password=password,
    )
    return {"slug": slug}


def _tenant_or_404(request: Request, slug: str):
    try:
        return registry.get_tenant(_tenants_root(request), slug)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error": f"unknown tenant {slug}"})


@api_router.get("/tenants/{slug}")
def tenant_detail(request: Request, slug: str):
    tenant = _tenant_or_404(request, slug)
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    secrets = secretsio.read_secrets(tenant_dir)
    status = runner.effective_status(tenant_dir)
    milestones = runner.read_milestones(tenant_dir, status.started)
    return {
        "slug": tenant.slug,
        "display_name": tenant.display_name,
        "contact_email": tenant.contact_email,
        "base_url": secrets.get("UKG_BASE_URL", ""),
        "status": _status_payload(status),
        "milestones": milestones,
        "secrets_set": {name: f"UKG_{name.upper()}" in secrets
                        for name in ("api_key", "client_id", "username", "password")},
    }


class RunRequest(BaseModel):
    start_date: str = ""
    end_date: str = ""


@api_router.post("/tenants/{slug}/run")
def tenant_run(request: Request, slug: str, body: RunRequest = RunRequest()):
    _tenant_or_404(request, slug)
    settings = appsettings.load_settings(_settings_file(request))
    try:
        running = runner.start_run(
            tenants_root=_tenants_root(request), slug=slug,
            repo_root=config.REPO_ROOT, venv_python=config.VENV_PYTHON,
            extracts_root=settings.extracts_root,
            start_date=body.start_date or None, end_date=body.end_date or None,
            cap=settings.concurrency_cap,
        )
    except runner.RunError as e:
        code = 422 if e.reason in ("no-tables", "no-files") else 409
        raise HTTPException(status_code=code, detail={"error": e.reason})
    return {"state": running.state}


@api_router.post("/tenants/{slug}/cancel")
def tenant_cancel(request: Request, slug: str):
    _tenant_or_404(request, slug)
    try:
        runner.cancel_run(tenants_root=_tenants_root(request), slug=slug)
    except runner.RunError as e:
        raise HTTPException(status_code=409, detail={"error": e.reason})
    return {"state": runner.read_status(registry.tenant_dir(_tenants_root(request), slug)).state}


class TenantSettingsRequest(BaseModel):
    display_name: str = ""
    base_url: str = ""
    api_key: str = ""
    client_id: str = ""
    username: str = ""
    password: str = ""
    contact_email: str = ""


@api_router.post("/tenants/{slug}/settings")
def tenant_settings_update(request: Request, slug: str, body: TenantSettingsRequest = TenantSettingsRequest()):
    tenant = _tenant_or_404(request, slug)
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    contact_email = body.contact_email.strip()
    if contact_email and "@" not in contact_email:
        raise HTTPException(status_code=422, detail={"error": "contact email must contain @"})
    try:
        secretsio.apply_settings_update(
            tenant_dir, base_url=body.base_url, api_key=body.api_key,
            client_id=body.client_id, username=body.username, password=body.password,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"error": str(e)})
    if body.display_name.strip():
        _set_display_name(tenant_dir, body.display_name)
    registry.set_contact_email(tenant_dir, contact_email)
    return {"ok": True}


# --- extract files, compress, viewer (Task 2) ---

from fastapi.responses import FileResponse, Response  # noqa: E402
from fastapi import Query  # noqa: E402

from console.routes import _numeric_columns_config  # moved into api.py in Task 9


def _extracts_root(request: Request):
    return appsettings.load_settings(_settings_file(request)).extracts_root


def _smtp_ready(settings) -> bool:
    return bool(settings.smtp_host and settings.smtp_port and settings.smtp_from)


@api_router.get("/tenants/{slug}/files")
def tenant_files_api(request: Request, slug: str):
    tenant = _tenant_or_404(request, slug)
    extracts_root = _extracts_root(request)
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    status = compress.effective_status(registry.tenant_dir(_tenants_root(request), slug))
    enc_root = compress.encrypted_root(extracts_root, slug)
    batches = []
    if enc_root.is_dir():
        for batch_dir in sorted((d for d in enc_root.iterdir() if d.is_dir()), reverse=True):
            archives = [
                {"name": f.name, "bytes": f.stat().st_size}
                for f in sorted(batch_dir.iterdir(), key=lambda e: e.name)
                if f.is_file() and f.suffix == ".zip"
            ]
            manifest = compress.read_manifest(batch_dir) or {}
            batches.append({
                "batch_id": batch_dir.name,
                "created_at": manifest.get("created_at", ""),
                "archives": archives,
            })
    settings = appsettings.load_settings(_settings_file(request))
    return {
        "files": extractfiles.discover_files(tables_dir),
        "batches": batches,
        "compress": {
            "state": status.state, "batch_id": status.batch_id, "tables": status.tables,
            "emailed": status.emailed, "email_error": status.email_error,
            "reason": status.reason, "started": status.started,
        },
        "passphrase": compress.RESULTS.get(status.batch_id) if status.batch_id else None,
        "smtp_ready": _smtp_ready(settings),
        "contact_email": tenant.contact_email,
    }


class CompressRequest(BaseModel):
    tables: list[str] = []


@api_router.post("/tenants/{slug}/compress", status_code=202)
def tenant_compress_api(request: Request, slug: str, body: CompressRequest = CompressRequest()):
    tenant = _tenant_or_404(request, slug)
    settings = appsettings.load_settings(_settings_file(request))
    try:
        started = compress.start_compress(
            tenants_root=_tenants_root(request), slug=slug,
            extracts_root=settings.extracts_root, tables=body.tables,
            settings_loader=lambda: appsettings.load_settings(_settings_file(request)),
            contact_loader=lambda: registry.get_tenant(
                _tenants_root(request), slug).contact_email,
        )
    except compress.CompressError as e:
        if e.reason in ("compress-active", "run-active"):
            status_code = 409
        elif e.reason == "no-files":
            status_code = 404  # the table's originals are gone (already encrypted)
        else:
            status_code = 422
        raise HTTPException(status_code=status_code, detail={"error": e.reason})
    return {"state": started.state, "batch_id": started.batch_id}


@api_router.post("/tenants/{slug}/compressed/delete")
def tenant_compressed_delete_api(request: Request, slug: str):
    import shutil
    _tenant_or_404(request, slug)
    settings = appsettings.load_settings(_settings_file(request))
    status = compress.effective_status(registry.tenant_dir(_tenants_root(request), slug))
    if status.state == "running":
        raise HTTPException(status_code=409, detail={"error": "compress-active"})
    shutil.rmtree(compress.encrypted_root(settings.extracts_root, slug), ignore_errors=True)
    return {"ok": True}


@api_router.get("/tenants/{slug}/files/download")
def tenant_file_download_api(request: Request, slug: str,
                             batch: str = Query(default=""), name: str = Query(default="")):
    _tenant_or_404(request, slug)
    extracts_root = _extracts_root(request)
    path = compress.resolve_archive(compress.encrypted_root(extracts_root, slug), batch, name)
    if path is None:
        raise HTTPException(status_code=404, detail={"error": "not found"})
    return FileResponse(path, filename=name)


@api_router.get("/tenants/{slug}/files/view-meta")
def tenant_file_view_meta(request: Request, slug: str, file: str = Query(default="")):
    _tenant_or_404(request, slug)
    tables_dir = extractfiles.extract_tables_dir(_extracts_root(request), slug)
    path = extractfiles.resolve_extract_file(tables_dir, file)
    if path is None:
        raise HTTPException(status_code=404, detail={"error": f"unknown extract file: {file}"})
    return {"columns": _numeric_columns_config(path)}


@api_router.get("/tenants/{slug}/files/data")
def tenant_file_data_api(request: Request, slug: str, file: str = Query(default="")):
    _tenant_or_404(request, slug)
    extracts_root = _extracts_root(request)
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    path = extractfiles.resolve_extract_file(tables_dir, file)
    if path is None:
        raise HTTPException(status_code=404, detail={"error": f"unknown extract file: {file}"})
    from console.routes import tenant_file_data as _legacy_data  # reuse the Arrow builder
    response = _legacy_data(request, slug, file=file)
    return Response(
        content=response.body if hasattr(response, "body") else b"",
        media_type="application/vnd.apache.arrow.file",
    )


# --- settings (Task 3) ---

from console.appsettings import TLS_MODES, AppSettings  # noqa: E402


@api_router.get("/settings")
def app_settings_get(request: Request):
    s = appsettings.load_settings(_settings_file(request))
    return {
        "extracts_root": str(s.extracts_root),
        "concurrency_cap": s.concurrency_cap,
        "smtp_host": s.smtp_host,
        "smtp_port": s.smtp_port,
        "smtp_from": s.smtp_from,
        "smtp_user": s.smtp_user,
        "smtp_tls": s.smtp_tls,
    }


class AppSettingsRequest(BaseModel):
    extracts_root: str = ""
    concurrency_cap: int = 2
    smtp_host: str = ""
    smtp_port: int = 0
    smtp_from: str = ""
    smtp_user: str = ""
    smtp_tls: str = "starttls"


@api_router.post("/settings")
def app_settings_update(request: Request, body: AppSettingsRequest = AppSettingsRequest()):
    if not body.extracts_root.strip():
        raise HTTPException(status_code=422, detail={"error": "extracts_root must be non-empty"})
    if body.concurrency_cap < 1:
        raise HTTPException(status_code=422, detail={"error": "concurrency_cap must be at least 1"})
    if body.smtp_tls not in TLS_MODES:
        raise HTTPException(status_code=422, detail={"error": "smtp_tls must be one of starttls, ssl, none"})
    smtp_user = body.smtp_user.strip()
    appsettings.save_settings(
        _settings_file(request),
        AppSettings(
            extracts_root=Path(body.extracts_root), concurrency_cap=body.concurrency_cap,
            smtp_host=body.smtp_host.strip(), smtp_port=body.smtp_port,
            smtp_from=smtp_user, smtp_user=smtp_user, smtp_tls=body.smtp_tls,
        ),
    )
    return {"ok": True}
