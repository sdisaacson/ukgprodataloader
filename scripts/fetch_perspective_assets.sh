#!/usr/bin/env bash
# Fetch the pinned Perspective viewer assets into console/static/perspective/.
# Used by the Dockerfile at build time; run it once for host-side console use.
set -euo pipefail

VERSION="5.12.0"
DEST="$(cd "$(dirname "$0")/.." && pwd)/console/static/perspective"

for name in viewer viewer-datagrid; do
  tmp="$(mktemp -d)"
  curl -fsSL --retry 3 -o "$tmp/$name.tgz" \
    "https://registry.npmjs.org/@perspective-dev/${name}/-/${name}-${VERSION}.tgz"
  mkdir -p "$DEST/$name"
  tar xzf "$tmp/$name.tgz" -C "$tmp"
  rm -rf "$DEST/$name"
  mkdir -p "$DEST/$name"
  mv "$tmp/package/dist" "$DEST/$name/dist"
  rm -rf "$tmp"
done
echo "assets in $DEST"
