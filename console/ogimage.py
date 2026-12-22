"""OG share-image rotation for the console (see docs/superpowers/specs/
2026-12-21-og-image-rotation-design.md).

Deterministic: every instance, and every crawler within one interval,
resolves the same image. Sources: OG_IMAGE_URLS (comma-separated remote
URLs, public values only) else committed console/og/*.png. OG_ROTATE_HOURS
scales the rotation in hours (default 24); an invalid value must fail
loudly, never silently rotate at some other cadence.
"""

import math
import os
import time
from collections.abc import Sequence
from pathlib import Path

from console import config


def pick(now: float, interval_seconds: float, count: int) -> int:
    """Index of the active image; advances every interval and wraps."""
    return int(now // interval_seconds) % count


def _sources() -> Sequence[str | Path]:
    raw = os.environ.get("OG_IMAGE_URLS", "")
    urls = [u.strip() for u in raw.split(",") if u.strip()]
    if urls:
        return urls
    return sorted(config.OG_IMAGES_DIR.glob("*.png"))


def active_source(now: float | None = None) -> str | Path | None:
    """The day's share image: remote URL (redirect target) or local file."""
    # Validate before any early return: a broken OG_ROTATE_HOURS must be
    # loud even when no sources resolve (a 404 must never hide it).
    hours = float(os.environ.get("OG_ROTATE_HOURS", "24"))
    if not math.isfinite(hours) or hours <= 0:
        raise ValueError(
            "OG_ROTATE_HOURS must be a finite positive number of hours, "
            f"got {os.environ.get('OG_ROTATE_HOURS')!r}")
    if now is None:
        now = time.time()
    sources = _sources()
    if not sources:
        return None
    return sources[pick(now, hours * 3600.0, len(sources))]
