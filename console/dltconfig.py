"""Regenerate a tenant's .dlt/config.toml from the current extracts root."""

from pathlib import Path

CONFIG_TEMPLATE = """\
[destination.filesystem]
bucket_url = "{bucket_url}"

[data_writer]
disable_compression = true

[runtime]
request_max_attempts = 10
request_backoff_factor = 1.5
request_timeout = 120
request_max_retry_delay = 60
"""


def regenerate_config(tenant_dir: Path, extracts_root: Path) -> None:
    """Write <tenant_dir>/.dlt/config.toml pointing at the tenant's extracts bucket."""
    tenant_dir = Path(tenant_dir)
    dlt_dir = tenant_dir / ".dlt"
    dlt_dir.mkdir(parents=True, exist_ok=True)
    bucket_url = f"file://{extracts_root}/{tenant_dir.name}/data_extracts"
    (dlt_dir / "config.toml").write_text(
        CONFIG_TEMPLATE.format(bucket_url=bucket_url), encoding="utf-8"
    )
