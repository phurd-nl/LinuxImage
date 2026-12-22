#!/bin/bash
# pack-windows-layout.sh: build the Windows-style desktop bundle (windows-layout.tar.gz).
#
#   bash scripts/pack-windows-layout.sh [out.tar.gz]
#
# One windows-layout/ folder: the installer, its Python, the pinned extension zips, our
# penguin extension and the test-laptop README. late-install fetches it from the imaging
# host's extras; the same file goes to a test laptop by hand. Prints the SHA-256.
# Read-only on the repo; safe on the dev machine.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
out="${1:-$repo/build/windows-layout.tar.gz}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
d="$work/windows-layout"
mkdir -p "$d/extensions"
cp "$repo"/scripts/{windows-layout.sh,windows_layout.py,desktop_art.py,ubuntu_desktop.py} "$d/"
cp "$repo"/imaging/extensions/*.zip "$d/extensions/"
cp -r "$repo/imaging/extensions/nextlink-penguin@nextlink" "$d/extensions/"
cp "$repo/docs/windows-layout-test-laptop.md" "$d/README.md"
find "$d" -name __pycache__ -prune -exec rm -rf {} +
mkdir -p "$(dirname "$out")"
tar --owner=0 --group=0 --sort=name -czf "$out" -C "$work" windows-layout
sha256sum "$out"
