"""Set the extract root from the CUSTOMER secret.

Appends the CUSTOMER secret value as the last segment of
destination.filesystem.bucket_url in .dlt/config.toml, so each customer's
extracts land under data_extracts/<CUSTOMER>. Idempotent; never prints the
secret value.

Usage (from the project root):
    uv run python scripts/set_customer.py
"""

import sys
import tomllib
from pathlib import Path

import dlt


def _secret_or_none(key: str) -> str | None:
    try:
        return dlt.secrets[key]
    except Exception:
        return None


def apply_customer_to_config(text: str, customer: str) -> str:
    """Return config.toml text with bucket_url ending in /<customer>.

    Line-preserving edit (comments/sections survive). No-op if the customer
    segment is already the last one.
    """
    try:
        current = tomllib.loads(text)["destination"]["filesystem"]["bucket_url"]
    except KeyError as e:
        raise KeyError(
            "destination.filesystem.bucket_url not found in config text"
        ) from e
    if current.rstrip("/").endswith(f"/{customer}"):
        return text
    new_url = current.rstrip("/") + "/" + customer
    lines = []
    for line in text.splitlines():
        if line.strip().startswith("bucket_url"):
            lines.append(f'bucket_url = "{new_url}"')
        else:
            lines.append(line)
    return "\n".join(lines) + "\n"


def main() -> None:
    customer = _secret_or_none("CUSTOMER")
    if not customer:
        sys.exit("CUSTOMER is not set in secrets - nothing to do")
    cfg = Path(".dlt/config.toml")
    if not cfg.exists():
        sys.exit(f"{cfg} not found - run from the project root")

    updated = apply_customer_to_config(cfg.read_text(), customer)
    if updated == cfg.read_text():
        print("bucket_url already ends with the customer segment; no change")
        return
    cfg.write_text(updated)
    root = tomllib.loads(cfg.read_text())["destination"]["filesystem"]["bucket_url"]
    print("bucket_url updated:", root.replace(customer, "<CUSTOMER>"))


if __name__ == "__main__":
    main()
