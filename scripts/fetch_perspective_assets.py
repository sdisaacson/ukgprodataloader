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
import urllib.request
from pathlib import Path

VERSION = "5.12.0"
PACKAGES = ("viewer", "viewer-datagrid", "client", "server")
DEST = Path(__file__).resolve().parent.parent / "console" / "static" / "perspective"


def fetch(name: str) -> None:
    url = f"https://registry.npmjs.org/@perspective-dev/{name}/-/{name}-{VERSION}.tgz"
    target = DEST / name / "dist"
    with tempfile.TemporaryDirectory() as tmp:
        tgz = Path(tmp) / f"{name}.tgz"
        with urllib.request.urlopen(url, timeout=60) as resp, tgz.open("wb") as out:
            out.write(resp.read())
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


def main() -> None:
    if assets_current():
        print(f"perspective assets {VERSION} already present; skipping fetch")
        return
    for name in PACKAGES:
        fetch(name)
        print(f"fetched {name} {VERSION}")
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / ".version").write_text(f"{VERSION}\n", encoding="utf-8")
    print(f"assets in {DEST}")


if __name__ == "__main__":
    main()
