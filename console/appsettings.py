"""App-level settings (extracts root, concurrency cap) persisted as JSON."""

import json
from pathlib import Path
from typing import NamedTuple

from console.config import CONSOLE_DIR

DEFAULT_EXTRACTS_ROOT = CONSOLE_DIR / "extracts"
DEFAULT_CONCURRENCY_CAP = 2


class AppSettings(NamedTuple):
    extracts_root: Path
    concurrency_cap: int


def load_settings(settings_file: Path) -> AppSettings:
    """Load settings, falling back to defaults when the file is missing or unparsable."""
    try:
        data = json.loads(settings_file.read_text(encoding="utf-8"))
        return AppSettings(
            extracts_root=Path(data["extracts_root"]),
            concurrency_cap=int(data["concurrency_cap"]),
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
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
