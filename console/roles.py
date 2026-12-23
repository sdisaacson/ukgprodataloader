"""Console-side role store: admins and per-user tenant assignments.

Clerk stays the identity provider; authorization lives here. The
ADMIN_USER_IDS env var is authoritative for its own ids and is never
persisted: effective admins = roles.json.admins ∪ env, computed at resolve
time — so removing an id from the Coolify env revokes it on the next boot,
and the Access UI cannot accidentally resurrect an env admin.
Spec: docs/superpowers/specs/2026-12-23-roles-and-access-design.md
"""

import json
import os
from pathlib import Path

from fastapi import HTTPException, Request


def env_admins() -> list[str]:
    raw = os.environ.get("ADMIN_USER_IDS", "")
    return [part.strip() for part in raw.split(",") if part.strip()]


def load(path: Path) -> dict:
    """Load the role doc, falling back to empty when missing or unparsable."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {
            "admins": [str(a) for a in data.get("admins", [])],
            "assignments": {
                str(user_id): str(slug)
                for user_id, slug in data.get("assignments", {}).items()
            },
        }
    except (FileNotFoundError, json.JSONDecodeError, OSError, AttributeError,
            TypeError, ValueError):
        return {"admins": [], "assignments": {}}


def save(path: Path, doc: dict) -> None:
    """Persist sorted, 0600 — ids and slugs only, never credentials."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {
            "admins": sorted(doc.get("admins", [])),
            "assignments": dict(sorted(doc.get("assignments", {}).items())),
        },
        indent=2,
    ) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)  # O_CREAT mode is skipped for pre-existing files; enforce 0600
        os.write(fd, payload.encode("utf-8"))
    finally:
        os.close(fd)


def effective_admins(doc: dict) -> set[str]:
    """File admins ∪ env admins — the union the lockout guard counts."""
    return {str(a) for a in doc.get("admins", [])} | set(env_admins())


def resolve(doc: dict, user_id: str | None) -> "str | tuple[str, str] | None":
    """'admin' | ('user', tenant_slug) | None; admin supersedes assignment."""
    if user_id and user_id in effective_admins(doc):
        return "admin"
    if user_id:
        slug = doc.get("assignments", {}).get(user_id)
        if slug:
            return ("user", str(slug))
    return None


def _role(request: Request):
    doc = load(Path(request.app.state.roles_file))
    return resolve(doc, getattr(request.state, "user_id", None))


def require_admin(request: Request) -> None:
    """403 unless the signed-in user is an effective admin."""
    if _role(request) != "admin":
        raise HTTPException(status_code=403, detail="admin role required")


def guard_tenant(request: Request, slug: str) -> None:
    """Tenant-scoped gate: admins anywhere, users only on their own slug.

    Every other case answers exactly what _tenant_or_404 answers for a
    missing tenant (404, same body) so real-but-forbidden slugs are
    indistinguishable from nonexistent ones.
    """
    role = _role(request)
    if role == "admin" or role == ("user", slug):
        return
    raise HTTPException(status_code=404, detail={"error": f"unknown tenant {slug}"})
