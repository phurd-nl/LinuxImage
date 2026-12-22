#!/bin/bash
# Pack the vendored Teams pop-out for the imaging extras tree.
set -euo pipefail
src="$(cd "$(dirname "$0")/teams-popout" && pwd)"
dest="${1:-/dev/stdout}"
tmp=$(mktemp)
tar -C "$src/.." -czf "$tmp" teams-popout
if [ "$dest" = /dev/stdout ]; then
  cat "$tmp"
else
  mv "$tmp" "$dest"
fi
rm -f "$tmp"
