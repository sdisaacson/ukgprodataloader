"""JSON API for the console SPA. Every route requires a verified Clerk
session (console/auth.py); errors are JSON `{"error": "<reason>"}` with 4xx
status — the frontend's apiFetch renders the reason inline."""

import itertools
import json
import shutil
import threading
from pathlib import Path

import pyarrow as pa
import pyarrow.csv  # noqa: F401 — binds pa.csv
import pyarrow.json  # noqa: F401 — binds pa.json
import pyarrow.ipc
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from console import appsettings, auth, compress, config, extractfiles, joindata, reconcile, registry, roles, runner, runprogress, secretsio, sftpupload

api_router = APIRouter(prefix="/api", dependencies=[Depends(auth.require_auth)])


def _tenants_root(request: Request) -> Path:
    return request.app.state.tenants_root


def _settings_file(request: Request) -> Path:
    return request.app.state.settings_file


def _set_display_name(tenant_dir: Path, display_name: str) -> None:
    f = tenant_dir / registry.TENANT_FILE
    data = json.loads(f.read_text(encoding="utf-8"))
    data["display_name"] = display_name
    f.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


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
    doc = roles.load(Path(request.app.state.roles_file))
    role = roles.resolve(doc, request.state.user_id)
    tenants = registry.list_tenants(_tenants_root(request))
    out = []
    for tenant in tenants:
        if role != "admin" and role != ("user", tenant.slug):
            continue
        status = runner.effective_status(registry.tenant_dir(_tenants_root(request), tenant.slug))
        out.append({
            "slug": tenant.slug,
            "display_name": tenant.display_name,
            "contact_email": tenant.contact_email,
            "status": _status_payload(status),
        })
    return out


@api_router.get("/me")
def me(request: Request):
    """The signed-in user's role — what the SPA hides, the backend enforces."""
    doc = roles.load(Path(request.app.state.roles_file))
    role = roles.resolve(doc, getattr(request.state, "user_id", None))
    if role == "admin":
        return {"role": "admin"}
    if isinstance(role, tuple):
        return {"role": "user", "tenant": role[1]}
    return {"role": "none"}


# --- Access management (admins only) ---------------------------------------

class AccessAdminRequest(BaseModel):
    user_id: str
    add: bool


class AccessAssignmentRequest(BaseModel):
    user_id: str
    tenant_slug: str | None = None


def _clerk_user_payload(u) -> dict:
    addrs = getattr(u, "email_addresses", None) or []
    primary = getattr(u, "primary_email_address_id", None)
    email = next((getattr(a, "email_address", "") for a in addrs
                  if getattr(a, "id", None) == primary), "")
    if not email and addrs:
        email = getattr(addrs[0], "email_address", "") or ""
    name = " ".join(x for x in (getattr(u, "first_name", None),
                                getattr(u, "last_name", None)) if x)
    return {"id": str(getattr(u, "id", "")), "email": email, "name": name}


def _clerk_emails(user_ids: list[str]) -> dict[str, str]:
    """Clerk id → primary email, so the Access UI shows people not ids.
    Best-effort decoration: any failure returns {} and the rows keep their
    bare ids — revocation must never depend on Clerk being reachable."""
    ids = [i for i in user_ids if i]
    if not ids:
        return {}
    try:
        from clerk_backend_api.models import GetUserListRequest

        # The field is `user_id` (a list) despite the singular name; passing
        # any other spelling is silently dropped by the pydantic model.
        page = auth.clerk_sdk().users.list(
            request=GetUserListRequest(user_id=ids, limit=len(ids)))
        found = page if isinstance(page, list) else getattr(page, "data", [])
    except Exception:  # noqa: BLE001 — decoration only, same deal as the picker
        return {}
    return {u["id"]: u["email"] for u in map(_clerk_user_payload, found)
            if u["id"] and u["email"]}


def _clerk_users(q: str) -> tuple[list[dict], str | None]:
    """Clerk directory lookup for the assignment picker. Degrades gracefully:
    an outage returns an empty list plus the error — revocation of existing
    admins/assignments must never depend on Clerk being reachable."""
    try:
        # The SDK accepts ONLY users.list(request=GetUserListRequest(...));
        # the return is a plain list or a cursor page depending on pagination.
        from clerk_backend_api.models import GetUserListRequest

        page = auth.clerk_sdk().users.list(
            request=GetUserListRequest(query=q or None, limit=20))
        found = page if isinstance(page, list) else getattr(page, "data", [])
    except Exception as exc:  # noqa: BLE001 — any SDK failure degrades the picker
        return [], f"{type(exc).__name__}: {exc}"
    return [_clerk_user_payload(u) for u in found], None


@api_router.get("/access", dependencies=[Depends(roles.require_admin)])
def access_overview(request: Request, q: str = ""):
    doc = roles.load(Path(request.app.state.roles_file))
    env = set(roles.env_admins())
    admins = [{"user_id": a, "source": "env"} for a in sorted(env)]
    admins += [{"user_id": a, "source": "file"} for a in sorted(doc["admins"])
               if a not in env]
    assignments = [{"user_id": k, "tenant_slug": v}
                   for k, v in sorted(doc["assignments"].items())]
    emails = _clerk_emails([a["user_id"] for a in admins]
                           + [a["user_id"] for a in assignments])
    for a in admins:
        a["email"] = emails.get(a["user_id"], "")
    for a in assignments:
        a["email"] = emails.get(a["user_id"], "")
    users, clerk_error = _clerk_users(q)
    return {"admins": admins, "assignments": assignments,
            "users": users, "clerk_error": clerk_error}


@api_router.post("/access/admins", dependencies=[Depends(roles.require_admin)])
def access_admins_update(request: Request, body: AccessAdminRequest):
    doc = roles.load(Path(request.app.state.roles_file))
    user_id = body.user_id.strip()
    if not user_id:
        raise HTTPException(status_code=422, detail={"error": "user_id must be non-empty"})
    admins = list(doc["admins"])
    if body.add:
        if user_id not in admins:
            admins.append(user_id)
    else:
        remaining = {a for a in admins if a != user_id}
        if not remaining | set(roles.env_admins()):
            raise HTTPException(status_code=409,
                                detail={"error": "cannot remove the last admin"})
        admins = sorted(remaining)
    roles.save(Path(request.app.state.roles_file), {**doc, "admins": admins})
    return {"ok": True}


@api_router.post("/access/assignments", dependencies=[Depends(roles.require_admin)])
def access_assignments_update(request: Request, body: AccessAssignmentRequest):
    doc = roles.load(Path(request.app.state.roles_file))
    user_id = body.user_id.strip()
    if not user_id:
        raise HTTPException(status_code=422, detail={"error": "user_id must be non-empty"})
    assignments = dict(doc["assignments"])
    if body.tenant_slug is None:
        assignments.pop(user_id, None)
    else:
        try:
            registry.get_tenant(_tenants_root(request), body.tenant_slug)
        except KeyError:
            raise HTTPException(
                status_code=404,
                detail={"error": f"unknown tenant {body.tenant_slug}"})
        assignments[user_id] = body.tenant_slug
    roles.save(Path(request.app.state.roles_file), {**doc, "assignments": assignments})
    return {"ok": True}


class NewTenantRequest(BaseModel):
    display_name: str = ""
    base_url: str = ""
    api_key: str = ""
    client_id: str = ""
    username: str = ""
    password: str = ""


@api_router.post("/tenants", status_code=201, dependencies=[Depends(roles.require_admin)])
def tenant_create(request: Request, body: NewTenantRequest = NewTenantRequest()):
    # validate before create_tenant: a failed apply after a successful create
    # would leave a tenant directory without settings
    if not body.base_url.strip():
        raise HTTPException(status_code=422, detail={"error": "base_url must be non-empty"})
    missing = [
        field for field in ("api_key", "client_id", "username", "password")
        if not getattr(body, field).strip()
    ]
    if missing:
        raise HTTPException(
            status_code=422,
            detail={"error": "missing required credential(s): " + ", ".join(missing)},
        )
    try:
        slug = registry.create_tenant(_tenants_root(request), body.display_name)
    except ValueError as e:
        raise HTTPException(status_code=422, detail={"error": str(e)})
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    try:
        secretsio.apply_settings_update(
            tenant_dir, base_url=body.base_url, api_key=body.api_key,
            client_id=body.client_id, username=body.username, password=body.password,
        )
    except ValueError as e:
        shutil.rmtree(tenant_dir, ignore_errors=True)  # never orphan a half-made tenant
        raise HTTPException(status_code=422, detail={"error": str(e)}) from None
    return {"slug": slug}


def _tenant_or_404(request: Request, slug: str):
    try:
        return registry.get_tenant(_tenants_root(request), slug)
    except KeyError:
        raise HTTPException(status_code=404, detail={"error": f"unknown tenant {slug}"})


@api_router.get("/tenants/{slug}", dependencies=[Depends(roles.guard_tenant)])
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
        "row_counts": _tenant_row_counts(request, slug),
        "reconciliation": _tenant_reconciliation(request, slug),
        "sftp": _tenant_sftp(tenant_dir),
        "sftp_upload": sftpupload.read_state(tenant_dir),
        "secrets_set": {name: f"UKG_{name.upper()}" in secrets
                        for name in ("api_key", "client_id", "username", "password")},
    }


@api_router.get("/tenants/{slug}/runs", dependencies=[Depends(roles.guard_tenant)])
def tenant_runs(request: Request, slug: str):
    """Current run with live per-stage progress, plus finished-run history
    (runs.jsonl, newest first). Progress comes from run.log request lines,
    metrics facts, and the window-matched estimate — never from the pipeline
    process itself."""
    _tenant_or_404(request, slug)
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    status = runner.effective_status(tenant_dir)
    return {
        "current": {**_status_payload(status),
                    "progress": runprogress.build_progress(tenant_dir, status)},
        "history": runner.read_runs(tenant_dir),
    }


def _tenant_row_counts(request: Request, slug: str) -> dict | None:
    """Read-only: serve the persisted row-count manifest. Counting runs in
    the background only — after a successful run or via the rowcounts
    trigger — so a page load never pays for scanning a big tenant's files."""
    tables_dir = extractfiles.extract_tables_dir(_extracts_root(request), slug)
    return extractfiles.read_row_counts(tables_dir)


ROWCOUNTING: set[str] = set()


def _rowcounts_worker(extracts_root: Path, slug: str) -> None:
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    try:
        # a re-count is a cheap byte scan, so always run it when asked
        extractfiles.write_row_counts(tables_dir)
    except Exception:
        pass  # advisory totals; a failure just leaves the last manifest
    finally:
        ROWCOUNTING.discard(slug)


@api_router.post("/tenants/{slug}/rowcounts", status_code=202, dependencies=[Depends(roles.guard_tenant)])
def trigger_rowcounts(request: Request, slug: str):
    """Re-count rows in the background; repeat calls while one is in flight
    are idempotent."""
    _tenant_or_404(request, slug)
    if slug not in ROWCOUNTING:
        ROWCOUNTING.add(slug)
        threading.Thread(
            target=_rowcounts_worker,
            args=(_extracts_root(request), slug),
            daemon=True,
            name=f"rowcounts-{slug}",
        ).start()
    return {"ok": True, "running": True}


def _tenant_reconciliation(request: Request, slug: str) -> dict | None:
    """Read-only: serve the last persisted reconciliation report. Computing
    one parses every pay-statement page (minutes on large tenants), so it is
    never done inside a request — only after a run or via the trigger."""
    tables_dir = extractfiles.extract_tables_dir(_extracts_root(request), slug)
    return reconcile.read_reconciliation(tables_dir)


RECONCILING: set[str] = set()


def _reconciliation_worker(extracts_root: Path, slug: str) -> None:
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    try:
        # an explicit trigger always recomputes, fresh manifest or not — the
        # staleness guard belongs to the post-run hook, not to a user request
        reconcile.write_reconciliation(tables_dir)
    except Exception:
        pass  # advisory report; a failure just leaves the last manifest
    finally:
        RECONCILING.discard(slug)


@api_router.post("/tenants/{slug}/reconciliation", status_code=202, dependencies=[Depends(roles.guard_tenant)])
def trigger_reconciliation(request: Request, slug: str):
    """Recompute the cross-file reconciliation on a background thread; repeat
    calls while one is in flight are idempotent."""
    _tenant_or_404(request, slug)
    if slug not in RECONCILING:
        RECONCILING.add(slug)
        threading.Thread(
            target=_reconciliation_worker,
            args=(_extracts_root(request), slug),
            daemon=True,
            name=f"reconcile-{slug}",
        ).start()
    return {"ok": True, "running": True}


class SftpSettingsRequest(BaseModel):
    url: str = ""
    username: str = ""
    password: str = ""  # blank keeps the stored secret
    key: str = ""  # blank keeps the stored secret
    key_name: str = ""  # display-only filename for the saved key


def _tenant_sftp(tenant_dir: Path) -> dict:
    secrets = secretsio.read_secrets(tenant_dir)
    return {
        "url": secrets.get("SFTP_URL", ""),
        "username": secrets.get("SFTP_USERNAME", ""),
        "password_set": bool(secrets.get("SFTP_PASSWORD")),
        "key_set": bool(secrets.get("SFTP_KEY")),
        "key_name": secrets.get("SFTP_KEY_NAME", ""),
    }


@api_router.post("/tenants/{slug}/sftp", dependencies=[Depends(roles.guard_tenant)])
def tenant_sftp_update(request: Request, slug: str, body: SftpSettingsRequest):
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    _tenant_or_404(request, slug)
    if not body.url.strip() or not body.username.strip():
        raise HTTPException(status_code=422, detail={"error": "sftp url and username are required"})
    values: dict[str, str] = {"SFTP_URL": body.url.strip(), "SFTP_USERNAME": body.username.strip()}
    if body.password:
        values["SFTP_PASSWORD"] = body.password
    if body.key:
        values["SFTP_KEY"] = body.key
        values["SFTP_KEY_NAME"] = body.key_name.strip()
    secretsio.write_secrets(tenant_dir, values)
    return {"ok": True}


SFTP_UPLOADING: set[str] = set()

NOT_EXPORTED = "Nothing has been exported yet — run an extract before uploading."


def _sftp_worker(tenant_dir: Path, batch: tuple[Path, list] | None) -> None:
    try:
        secrets = secretsio.read_secrets(tenant_dir)  # secrets stay out of logs
        if batch is None:
            sftpupload.wait_and_send(
                tenant_dir, secrets.get("SFTP_URL", ""),
                secrets.get("SFTP_USERNAME", ""), secrets.get("SFTP_PASSWORD", ""),
                secrets.get("SFTP_KEY"))
        else:
            batch_dir, _zips = batch
            sftpupload.send_zips(sorted(batch_dir.glob("*.zip")), tenant_dir,
                                 secrets.get("SFTP_URL", ""),
                                 secrets.get("SFTP_USERNAME", ""),
                                 secrets.get("SFTP_PASSWORD", ""),
                                 secrets.get("SFTP_KEY"))
    except Exception:
        pass  # send/wait helpers record failures in the state file
    finally:
        SFTP_UPLOADING.discard(tenant_dir.name)


@api_router.post("/tenants/{slug}/sftp/upload", status_code=202, dependencies=[Depends(roles.guard_tenant)])
def trigger_sftp_upload(request: Request, slug: str):
    """Deliver the tenant's exports over SFTP: start the compress job
    (AES-256 zips per table, passphrase emailed to the contact — the Extract
    Files flow), then upload the resulting .zip archives in the background."""
    tenant_dir = registry.tenant_dir(_tenants_root(request), slug)
    _tenant_or_404(request, slug)
    sftp = _tenant_sftp(tenant_dir)
    if not sftp["url"]:
        raise HTTPException(status_code=422, detail={"error": "sftp is not configured for this tenant"})
    settings = appsettings.load_settings(_settings_file(request))
    tables_dir = extractfiles.extract_tables_dir(settings.extracts_root, slug)
    tables = sorted({e["table"] for e in extractfiles.discover_files(tables_dir)})
    batch = None
    if not tables:
        # no plaintext extracts (archived-and-deleted, or from another box):
        # deliver the newest existing encrypted batch instead
        batch = sftpupload.latest_batch(settings.extracts_root, slug)
        if batch is None:
            raise HTTPException(status_code=409, detail={"error": NOT_EXPORTED})
    else:
        try:
            compress.start_compress(
                tenants_root=_tenants_root(request), slug=slug,
                extracts_root=settings.extracts_root, tables=tables,
                settings_loader=lambda: appsettings.load_settings(_settings_file(request)),
                contact_loader=lambda: registry.get_tenant(_tenants_root(request), slug).contact_email,
                smtp_password_loader=lambda: appsettings.load_smtp_password(_settings_file(request)))
        except compress.CompressError as e:
            code = 422 if e.reason in ("no-tables", "no-files") else 409
            raise HTTPException(status_code=code, detail={"error": e.reason})
    if slug not in SFTP_UPLOADING:
        SFTP_UPLOADING.add(slug)
        threading.Thread(
            target=_sftp_worker,
            args=(tenant_dir, batch),
            daemon=True,
            name=f"sftp-{slug}",
        ).start()
    return {"ok": True, "running": True}


class RunRequest(BaseModel):
    start_date: str = ""
    end_date: str = ""


@api_router.post("/tenants/{slug}/run", dependencies=[Depends(roles.guard_tenant)])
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
    except ValueError:  # malformed start/end date; start_run validates before any state change
        raise HTTPException(status_code=422, detail={"error": "invalid dates"}) from None
    return {"state": running.state}


@api_router.post("/tenants/{slug}/cancel", dependencies=[Depends(roles.guard_tenant)])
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


@api_router.post("/tenants/{slug}/settings", dependencies=[Depends(roles.guard_tenant)])
def tenant_settings_update(request: Request, slug: str, body: TenantSettingsRequest = TenantSettingsRequest()):
    _tenant_or_404(request, slug)  # 404 when the tenant does not exist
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


def _extracts_root(request: Request):
    return appsettings.load_settings(_settings_file(request)).extracts_root


def _smtp_ready(settings) -> bool:
    return bool(settings.smtp_host and settings.smtp_port and settings.smtp_from)


@api_router.get("/tenants/{slug}/files", dependencies=[Depends(roles.guard_tenant)])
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
    sftp_state = sftpupload.read_state(registry.tenant_dir(_tenants_root(request), slug))
    files = extractfiles.discover_files(tables_dir)
    if (sftp_state or {}).get("state") == "done" and batches:
        # Delivered: the encrypted archives replace the raw listing — but only
        # while the newest archive batch is newer than every raw extract file.
        # A newer run's files are undelivered data (hiding them made a fresh
        # extract look missing), and a bare "done" with no batches hid files
        # behind an empty page.
        newest_batch = max(
            (_extracts_root(request) / slug / "encrypted" / b["batch_id"]).stat().st_mtime
            for b in batches
        )
        newest_raw = max(
            (tables_dir / f["rel"]).stat().st_mtime for f in files
        ) if files else 0.0
        if newest_batch >= newest_raw:
            files = []
    return {
        "files": files,
        "sftp_upload": sftp_state,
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


@api_router.post("/tenants/{slug}/compress", status_code=202, dependencies=[Depends(roles.guard_tenant)])
def tenant_compress_api(request: Request, slug: str, body: CompressRequest = CompressRequest()):
    _tenant_or_404(request, slug)  # 404 when the tenant does not exist
    settings = appsettings.load_settings(_settings_file(request))
    try:
        started = compress.start_compress(
            tenants_root=_tenants_root(request), slug=slug,
            extracts_root=settings.extracts_root, tables=body.tables,
            settings_loader=lambda: appsettings.load_settings(_settings_file(request)),
            contact_loader=lambda: registry.get_tenant(
                _tenants_root(request), slug).contact_email,
            smtp_password_loader=lambda: appsettings.load_smtp_password(_settings_file(request)),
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


@api_router.post("/tenants/{slug}/compressed/delete", dependencies=[Depends(roles.guard_tenant)])
def tenant_compressed_delete_api(request: Request, slug: str):
    import shutil
    _tenant_or_404(request, slug)
    settings = appsettings.load_settings(_settings_file(request))
    status = compress.effective_status(registry.tenant_dir(_tenants_root(request), slug))
    if status.state == "running":
        raise HTTPException(status_code=409, detail={"error": "compress-active"})
    shutil.rmtree(compress.encrypted_root(settings.extracts_root, slug), ignore_errors=True)
    return {"ok": True}


@api_router.get("/tenants/{slug}/files/download", dependencies=[Depends(roles.guard_tenant)])
def tenant_file_download_api(request: Request, slug: str,
                             batch: str = Query(default=""), name: str = Query(default="")):
    _tenant_or_404(request, slug)
    extracts_root = _extracts_root(request)
    path = compress.resolve_archive(compress.encrypted_root(extracts_root, slug), batch, name)
    if path is None:
        raise HTTPException(status_code=404, detail={"error": "not found"})
    return FileResponse(path, filename=name)


@api_router.get("/tenants/{slug}/files/view-meta", dependencies=[Depends(roles.guard_tenant)])
def tenant_file_view_meta(request: Request, slug: str, file: str = Query(default="")):
    _tenant_or_404(request, slug)
    tables_dir = extractfiles.extract_tables_dir(_extracts_root(request), slug)
    path = extractfiles.resolve_extract_file(tables_dir, file)
    if path is None:
        raise HTTPException(status_code=404, detail={"error": f"unknown extract file: {file}"})
    return {"columns": _numeric_columns_config(path)}


def _serve_raw_concat(extracts_root, slug: str, tables_dir, table: str,
                      renames: dict):
    """Serve every part of one multi-part raw table from its concat cache —
    refresh first, validate bytes, force-rebuild a corrupt cache (mirrors
    the joined-table endpoint)."""
    try:
        joindata.refresh_raw(extracts_root, slug, table)
    except Exception:  # noqa: BLE001 — fall through to whatever is cached
        pass
    cache = joindata.raw_cache_path(extracts_root, slug, table)
    if cache is None or not cache.is_file():
        raise HTTPException(
            status_code=404, detail={"error": f"unknown table: {table}"})
    content = cache.read_bytes()
    try:
        pa.ipc.open_file(pa.BufferReader(content)).schema
    except Exception:  # noqa: BLE001 — corrupt cache newer than its sources
        if not joindata.rebuild_raw(extracts_root, slug, table):
            raise HTTPException(
                status_code=400, detail={"error": f"cannot parse {table}"}
            ) from None
        content = cache.read_bytes()
    if renames:
        content = _renamed_ipc(content, renames)
    return Response(content=content, media_type="application/vnd.apache.arrow.file")


@api_router.get("/tenants/{slug}/files/data", dependencies=[Depends(roles.guard_tenant)])
def tenant_file_data_api(request: Request, slug: str, file: str = Query(default=""),
                         table: str = Query(default=""), rename: str = Query(default="")):
    _tenant_or_404(request, slug)
    extracts_root = _extracts_root(request)
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    renames = _parse_rename(rename)
    if table:
        # grouped raw table: every part of one extract table as one Arrow
        # table. Single-part groups serve the one file directly; multi-part
        # groups go through the concat cache (built once per extract state).
        parts = joindata.raw_parts(tables_dir, table)
        if parts is None:
            raise HTTPException(
                status_code=404, detail={"error": f"unknown table: {table}"})
        if len(parts) == 1:
            path = parts[0]
        else:
            return _serve_raw_concat(extracts_root, slug, tables_dir, table, renames)
    else:
        path = extractfiles.resolve_extract_file(tables_dir, file)
        if path is None:
            raise HTTPException(
                status_code=404, detail={"error": f"unknown extract file: {file}"})
    try:
        if path.suffix == ".jsonl":
            table_obj = extractfiles.stringify_nested(pa.json.read_json(path))
        else:
            # The DBAs' contract: values display exactly as written. Read every
            # CSV column as a string so inference can't rewrite "4500.00" to 4500.
            schema = pa.csv.read_csv(path).schema
            convert = pa.csv.ConvertOptions(column_types={f.name: pa.string() for f in schema})
            table_obj = pa.csv.read_csv(path, convert_options=convert)
    except (pa.ArrowInvalid, pa.ArrowIOError, OSError) as exc:
        # partially-written or corrupt files are reachable from the listing;
        # a parse failure is a client-visible 4xx, never a 500
        raise HTTPException(
            status_code=400, detail={"error": f"cannot parse {file}: {str(exc)[:200]}"}
        ) from None
    if renames:
        table_obj = _apply_rename(table_obj, renames)
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, table_obj.schema) as writer:
        writer.write_table(table_obj)
    return Response(
        content=sink.getvalue().to_pybytes(),
        media_type="application/vnd.apache.arrow.file",
    )


# --- workspaces (joined tables + panel sources) ---


def _parse_rename(raw: str) -> dict[str, str]:
    """`rename=old:new,old:new` → dict. A malformed pair is a client 400,
    never a silent drop: the join builder computed these, and a dropped
    rename would join on the wrong column."""
    if not raw:
        return {}
    pairs = raw.split(",")
    if len(pairs) > 4000:
        raise HTTPException(
            status_code=400, detail={"error": "too many rename pairs"})
    renames: dict[str, str] = {}
    for pair in pairs:
        old, sep, new = pair.partition(":")
        if not sep or not old or not new or old in renames or new in renames.values():
            raise HTTPException(
                status_code=400, detail={"error": f"bad rename pair: {pair[:80]}"})
        renames[old] = new
    return renames


def _apply_rename(table: pa.Table, renames: dict[str, str]) -> pa.Table:
    """Rename Arrow columns for the workspaces join builder; unknown sources
    or targets that collide with surviving names are client 400s, not 500s."""
    missing = [old for old in renames if old not in table.column_names]
    if missing:
        raise HTTPException(
            status_code=400, detail={"error": f"unknown column: {missing[0]}"})
    names = [renames.get(f.name, f.name) for f in table.schema]
    if len(set(names)) != len(names):
        raise HTTPException(
            status_code=400, detail={"error": "rename collides with existing column"})
    return table.rename_columns(names)


def _renamed_ipc(content: bytes, renames: dict[str, str]) -> bytes:
    """Rename columns while streaming record batches through — read_all()
    materialized the 251k-row pay cache at ~1.28 GB peak (review finding);
    batch-at-a-time keeps the peak at one batch. Same 400s as _apply_rename."""
    reader = pa.ipc.open_file(pa.BufferReader(content))
    missing = [old for old in renames if old not in reader.schema.names]
    if missing:
        raise HTTPException(
            status_code=400, detail={"error": f"unknown column: {missing[0]}"})
    names = [renames.get(f.name, f.name) for f in reader.schema]
    if len(set(names)) != len(names):
        raise HTTPException(
            status_code=400, detail={"error": "rename collides with existing column"})
    sink = pa.BufferOutputStream()
    with pa.ipc.new_file(sink, pa.schema([pa.field(names[i], f.type) for i, f in enumerate(reader.schema)])) as writer:
        for i in range(reader.num_record_batches):
            writer.write_batch(reader.get_batch(i).rename_columns(names))
    return sink.getvalue().to_pybytes()


def _csv_columns(path: Path) -> list[str]:
    """Header field names, parsed from the first line only — the listing
    endpoint must not parse 200k-row CSVs just to count columns."""
    import csv as _csv

    try:
        with path.open(newline="", encoding="utf-8-sig") as fh:
            try:
                return next(_csv.reader(fh))
            except StopIteration:
                return []
    except (OSError, UnicodeDecodeError, _csv.Error):
        return []


@api_router.get("/tenants/{slug}/workspaces/tables", dependencies=[Depends(roles.guard_tenant)])
def tenant_workspaces_tables_api(request: Request, slug: str):
    _tenant_or_404(request, slug)
    extracts_root = _extracts_root(request)
    tables_dir = extractfiles.extract_tables_dir(extracts_root, slug)
    try:
        joined = joindata.refresh(extracts_root, slug)
    except Exception:  # noqa: BLE001 — the raw listing must survive a join failure
        joined = []
    tables = [{**entry, "kind": "joined"} for entry in joined]
    counts = (extractfiles.read_row_counts(tables_dir) or {}).get("files", {})
    # one sidebar entry per extract table, not per part file: picking
    # company_pay_statements loads all of its parts as one table
    groups: dict[str, list[dict]] = {}
    for f in extractfiles.discover_files(tables_dir):
        groups.setdefault(f["table"], []).append(f)
    for name, files in sorted(groups.items()):
        rels = [f["rel"] for f in files]
        rows = sum(counts.get(rel) or 0 for rel in rels) or None
        # jsonl has no header line: parsing its first line as csv yields
        # garbage names — only csv parts contribute cols/columns until the
        # concat cache provides the real ones
        csv_rels = [rel for rel in rels if rel.endswith(".csv")]
        cols = max((len(_csv_columns(tables_dir / rel)) for rel in csv_rels), default=None)
        columns = (_csv_columns(tables_dir / rels[0])
                   if len(files) == 1 and csv_rels else [])
        if len(files) > 1:
            # multi-part groups: exact columns only once the concat is built
            cache = joindata.raw_cache_path(extracts_root, slug, name)
            if cache is not None and cache.is_file():
                meta = joindata.refresh_raw(extracts_root, slug, name)
                if meta:
                    cols, columns = meta["cols"], meta.get("columns", [])
        tables.append({
            "name": name,
            "kind": "rawtable",
            "rows": rows,
            "cols": cols,
            "columns": columns,
            "parts": len(files),
            "built_at": None,
            "stale": None,
        })
    return {"tables": tables}


@api_router.get("/tenants/{slug}/workspaces/data", dependencies=[Depends(roles.guard_tenant)])
def tenant_workspaces_data_api(request: Request, slug: str, table: str = Query(default=""),
                               rename: str = Query(default="")):
    _tenant_or_404(request, slug)
    extracts_root = _extracts_root(request)
    # cache_path is the allowlist: only employees/pay_events ever become a
    # path, and only inside the tenant's joined cache dir.
    path = joindata.cache_path(extracts_root, slug, table)
    if path is None:
        raise HTTPException(status_code=404, detail={"error": "unknown table"})
    renames = _parse_rename(rename)
    try:
        joindata.refresh(extracts_root, slug)  # first build + staleness catch-up
    except Exception:  # noqa: BLE001 — fall through to whatever is cached
        pass
    if not path.is_file():
        raise HTTPException(status_code=404, detail={"error": "unknown table"})
    content = path.read_bytes()
    try:
        reader = pa.ipc.open_file(pa.BufferReader(content))
        reader.schema  # metadata-only validation  # noqa: B018
    except Exception:  # noqa: BLE001 — corrupt cache newer than its sources
        if not joindata.rebuild(extracts_root, slug, table):
            raise HTTPException(
                status_code=400, detail={"error": f"cannot parse {table}"}
            ) from None
        content = path.read_bytes()
        reader = pa.ipc.open_file(pa.BufferReader(content))
    if renames:
        content = _renamed_ipc(content, renames)
    return Response(
        content=content,
        media_type="application/vnd.apache.arrow.file",
    )


# --- settings (Task 3) ---

from console.appsettings import TLS_MODES, AppSettings  # noqa: E402


@api_router.get("/settings", dependencies=[Depends(roles.require_admin)])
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
        "smtp_password_set": bool(appsettings.load_smtp_password(_settings_file(request))),
    }


class AppSettingsRequest(BaseModel):
    extracts_root: str = ""
    concurrency_cap: int = 2
    smtp_host: str = ""
    smtp_port: int = 0
    smtp_from: str = ""
    smtp_user: str = ""
    smtp_tls: str = "starttls"
    smtp_password: str = ""  # write-only: blank keeps the saved value


@api_router.post("/settings", dependencies=[Depends(roles.require_admin)])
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
    if body.smtp_password.strip():
        appsettings.save_smtp_password(_settings_file(request), body.smtp_password)
    return {"ok": True}
