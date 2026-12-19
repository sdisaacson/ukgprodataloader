"""Filesystem tenant registry: slug handling, tenant directories, tenant.json lookup."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")

TENANT_FILE = "tenant.json"


@dataclass
class Tenant:
    slug: str
    display_name: str
    contact_email: str = ""


def slugify(display_name: str) -> str:
    """Derive a directory-safe slug; ValueError when nothing valid remains."""
    slug = re.sub(r"[^a-z0-9]+", "-", display_name.lower()).strip("-")
    if not SLUG_RE.fullmatch(slug):
        raise ValueError(f"cannot derive a valid slug from {display_name!r}")
    return slug


def tenant_dir(tenants_root: Path, slug: str) -> Path:
    return tenants_root / slug


def create_tenant(tenants_root: Path, display_name: str) -> str:
    """Create <slug>/, <slug>/.dlt/ and tenant.json; ValueError on invalid slug or existing dir."""
    slug = slugify(display_name)
    d = tenant_dir(tenants_root, slug)
    if d.exists():
        raise ValueError(f"tenant directory already exists: {d}")
    (d / ".dlt").mkdir(parents=True)
    (d / TENANT_FILE).write_text(
        json.dumps({"display_name": display_name}, indent=2) + "\n",
        encoding="utf-8",
    )
    return slug


def get_tenant(tenants_root: Path, slug: str) -> Tenant:
    try:
        data = json.loads((tenant_dir(tenants_root, slug) / TENANT_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise KeyError(slug) from None
    return Tenant(slug=slug, display_name=data["display_name"], contact_email=data.get("contact_email", ""))


def set_contact_email(tenant_dir: Path, email: str) -> None:
    """Store/clear contact_email in tenant.json ("" clears)."""
    f = Path(tenant_dir) / TENANT_FILE
    data = json.loads(f.read_text(encoding="utf-8"))
    data["contact_email"] = email
    f.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def list_tenants(tenants_root: Path) -> list[Tenant]:
    """All tenants sorted by slug; non-directory entries are skipped."""
    if not tenants_root.is_dir():
        return []
    tenants = [get_tenant(tenants_root, e.name) for e in tenants_root.iterdir() if e.is_dir()]
    return sorted(tenants, key=lambda t: t.slug)
