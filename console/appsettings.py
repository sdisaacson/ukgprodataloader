"""App-level settings (extracts root, concurrency cap, SMTP) persisted as JSON."""

import json
import os
from pathlib import Path
from typing import NamedTuple

from console.config import CONSOLE_DIR

DEFAULT_EXTRACTS_ROOT = CONSOLE_DIR / "extracts"
DEFAULT_CONCURRENCY_CAP = 2
TLS_MODES = ("starttls", "ssl", "none")


class AppSettings(NamedTuple):
    extracts_root: Path
    concurrency_cap: int
    # SMTP for the passphrase email; the password never lives here — it comes
    # from the SMTP_PASSWORD environment variable at send time.
    smtp_host: str = ""
    smtp_port: int = 0
    smtp_from: str = ""
    smtp_user: str = ""
    smtp_tls: str = "starttls"


def load_settings(settings_file: Path) -> AppSettings:
    """Load settings, falling back to defaults when the file is missing or unparsable."""
    try:
        data = json.loads(settings_file.read_text(encoding="utf-8"))
        return AppSettings(
            extracts_root=Path(data["extracts_root"]),
            concurrency_cap=int(data["concurrency_cap"]),
            smtp_host=str(data.get("smtp_host", "")),
            smtp_port=int(data.get("smtp_port", 0) or 0),
            smtp_from=str(data.get("smtp_from", "")),
            smtp_user=str(data.get("smtp_user", "")),
            smtp_tls=str(data.get("smtp_tls", "starttls")),
        )
    except (FileNotFoundError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return AppSettings(
            extracts_root=DEFAULT_EXTRACTS_ROOT,
            concurrency_cap=DEFAULT_CONCURRENCY_CAP,
        )


def save_settings(settings_file: Path, s: AppSettings) -> None:
    settings_file.parent.mkdir(parents=True, exist_ok=True)
    settings_file.write_text(
        json.dumps(
            {
                "extracts_root": str(s.extracts_root),
                "concurrency_cap": s.concurrency_cap,
                "smtp_host": s.smtp_host,
                "smtp_port": s.smtp_port,
                "smtp_from": s.smtp_from,
                "smtp_user": s.smtp_user,
                "smtp_tls": s.smtp_tls,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def smtp_secrets_file(settings_file: Path) -> Path:
    """The SMTP password lives beside settings.json, never inside it: the
    settings file is plaintext JSON, the secrets file is 0600 + gitignored."""
    return settings_file.parent / "smtp.secrets.json"


def load_smtp_password(settings_file: Path) -> str:
    """The saved SMTP password; empty when unset or unreadable."""
    try:
        data = json.loads(smtp_secrets_file(settings_file).read_text(encoding="utf-8"))
        return str(data.get("smtp_password", ""))
    except (FileNotFoundError, json.JSONDecodeError, OSError, TypeError, ValueError):
        return ""


def save_smtp_password(settings_file: Path, password: str) -> None:
    f = smtp_secrets_file(settings_file)
    f.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)  # O_CREAT mode is skipped for pre-existing files; enforce 0600
        os.write(fd, (json.dumps({"smtp_password": password}, indent=2) + "\n").encode("utf-8"))
    finally:
        os.close(fd)
