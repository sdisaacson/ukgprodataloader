#!/usr/bin/env python3
"""Fetch the pinned Perspective viewer assets into console/static/perspective/.

Used by the Dockerfile at build time (the slim image has no curl/bash);
run `uv run python scripts/fetch_perspective_assets.py` once for host use.

The viewer element needs the client+server engine to build a Table from
raw Arrow bytes (viewer.load takes a Table, not bytes) — hence four
packages, not two.
"""

import shutil
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

VERSION = "5.12.0"
PACKAGES = ("viewer", "viewer-datagrid", "viewer-charts", "client", "server")
DEST = Path(__file__).resolve().parent.parent / "console" / "static" / "perspective"


def _read(url: str, attempts: int = 3) -> bytes:
    """Fetch a URL with retries; the npm registry routinely resets
    connections under load, and a build should survive one bad minute."""
    last: Exception = RuntimeError("unreachable")
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                return resp.read()
        except OSError as exc:  # URLError, timeouts, resets
            last = exc
            if attempt < attempts - 1:
                time.sleep(2 * (attempt + 1))
    # Registry exhausted — the jsDelivr CDN mirrors npm tarballs verbatim.
    if "registry.npmjs.org" in url:
        mirror = url.replace("https://registry.npmjs.org", "https://cdn.jsdelivr.net/npm")
        try:
            with urllib.request.urlopen(mirror, timeout=60) as resp:
                return resp.read()
        except OSError:
            pass
    raise last


def fetch(name: str) -> None:
    url = f"https://registry.npmjs.org/@perspective-dev/{name}/-/{name}-{VERSION}.tgz"
    target = DEST / name / "dist"
    with tempfile.TemporaryDirectory() as tmp:
        tgz = Path(tmp) / f"{name}.tgz"
        tgz.write_bytes(_read(url))
        extract_dir = Path(tmp) / "pkg"
        with tarfile.open(tgz) as tf:
            tf.extractall(extract_dir, filter="data")
        src = extract_dir / "package" / "dist"
        if not src.is_dir():
            raise RuntimeError(f"{name}: no package/dist in tarball")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(src), str(target))


def assets_current() -> bool:
    """True when the pinned assets are already in place (version stamp matches
    and every package has its dist) — the Dockerfile context normally carries
    them, so builds stay offline and never hang on a slow registry."""
    stamp = DEST / ".version"
    try:
        return (stamp.read_text(encoding="utf-8").strip() == VERSION
                and all((DEST / n / "dist").is_dir() for n in PACKAGES))
    except OSError:
        return False


def stamp_matches() -> bool:
    try:
        return (DEST / ".version").read_text(encoding="utf-8").strip() == VERSION
    except OSError:
        return False


def main() -> None:
    if assets_current():
        print(f"perspective assets {VERSION} already present; skipping fetch")
        return
    have_stamp = stamp_matches()
    for name in PACKAGES:
        if have_stamp and (DEST / name / "dist").is_dir():
            print(f"{name} {VERSION} already present; skipping")
            continue
        fetch(name)
        print(f"fetched {name} {VERSION}")
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / ".version").write_text(f"{VERSION}\n", encoding="utf-8")
    print(f"assets in {DEST}")


if __name__ == "__main__":
    main()
