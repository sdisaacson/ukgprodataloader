"""Per-tenant dlt secrets.toml I/O: read, merge-write with 0600, settings updates."""

import json
import os
import tomllib
from pathlib import Path

SECRET_KEYS = ("UKG_BASE_URL", "UKG_API_KEY", "UKG_CLIENT_ID", "UKG_USERNAME", "UKG_PASSWORD")


def secrets_path(tenant_dir: Path) -> Path:
    return Path(tenant_dir) / ".dlt" / "secrets.toml"


def read_secrets(tenant_dir: Path) -> dict[str, str]:
    """Parse secrets.toml with tomllib; a missing file yields {}."""
    p = secrets_path(tenant_dir)
    try:
        with p.open("rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        return {}


def write_secrets(tenant_dir: Path, values: dict[str, str]) -> None:
    """Merge values over existing secrets, quoted with json.dumps; file chmod 0600 via os.open.

    Pre-existing top-level entries outside SECRET_KEYS are preserved. Non-string
    entries or [tables] (which this writer cannot serialize) abort the write with
    ValueError instead of being silently dropped.
    """
    merged = read_secrets(tenant_dir)
    merged.update(values)
    unsupported = sorted(k for k, v in merged.items() if not isinstance(v, str))
    if unsupported:
        raise ValueError(
            "secrets.toml holds non-string value(s) that would be lost on write,"
            " refusing to overwrite: " + ", ".join(unsupported)
        )
    ordered = [k for k in SECRET_KEYS if k in merged]
    ordered += sorted(k for k in merged if k not in SECRET_KEYS)
    body = "".join(f"{key} = {json.dumps(merged[key])}\n" for key in ordered)
    d = secrets_path(tenant_dir).parent
    d.mkdir(parents=True, exist_ok=True)
    fd = os.open(d / "secrets.toml", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)  # O_CREAT mode is skipped for pre-existing files; enforce 0600 always
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(body)


def apply_settings_update(
    tenant_dir: Path,
    *,
    base_url: str,
    api_key: str | None,
    client_id: str | None,
    username: str | None,
    password: str | None,
) -> None:
    """Write base_url always; "" or None for the others keeps the existing value."""
    if not base_url.strip():
        raise ValueError("base_url must be non-empty")
    values: dict[str, str] = {"UKG_BASE_URL": base_url.strip()}  # store the validated, stripped URL
    for key, provided in (
        ("UKG_API_KEY", api_key),
        ("UKG_CLIENT_ID", client_id),
        ("UKG_USERNAME", username),
        ("UKG_PASSWORD", password),
    ):
        if provided:
            values[key] = provided
    write_secrets(tenant_dir, values)
