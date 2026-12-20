"""JSON API for the console SPA. Every route requires a verified Clerk
session (console/auth.py); errors are JSON `{"error": "<reason>"}` with 4xx
status — the frontend's apiFetch renders the reason inline."""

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


@api_router.post("/tenants/{slug}/settings")
def tenant_settings_update(
    request: Request, slug: str, display_name: str = Form(default=""),
    base_url: str = Form(default=""), api_key: str = Form(default=""),
    client_id: str = Form(default=""), username: str = Form(default=""),
    password: str = Form(default=""), contact_email: str = Form(default=""),
):
    tenant = _tenant_or_404(request, slug)
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    contact_email = contact_email.strip()
    if contact_email and "@" not in contact_email:
        raise HTTPException(status_code=422, detail={"error": "contact email must contain @"})
    try:
        secretsio.apply_settings_update(
            tenant_dir, base_url=base_url, api_key=api_key,
            client_id=client_id, username=username, password=password,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"error": str(e)})
    if display_name.strip():
        _set_display_name(tenant_dir, display_name)
    registry.set_contact_email(tenant_dir, contact_email)
    return {"ok": True}
