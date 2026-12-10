#!/usr/bin/env python3
"""Fetch the pinned Perspective viewer assets into console/static/perspective/.

Used by the Dockerfile at build time (the slim image has no curl/bash);
run `uv run python scripts/fetch_perspective_assets.py` once for host use.
"""

import tarfile
import tempfile
import urllib.request
from pathlib import Path

VERSION = "5.12.0"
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
            __import__("shutil").rmtree(target)
        src.rename(target)


def main() -> None:
    for name in ("viewer", "viewer-datagrid"):
        fetch(name)
        print(f"fetched {name} {VERSION}")
    print(f"assets in {DEST}")


if __name__ == "__main__":
    main()
