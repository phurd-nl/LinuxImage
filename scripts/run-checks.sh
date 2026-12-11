#!/bin/bash
# run-checks.sh — the repo's CI checks, run by the Foundation kit through package.json.
#   bash scripts/run-checks.sh lint   # syntax-check every shell and Python file
#   bash scripts/run-checks.sh test   # run the test scripts that are safe without root
# Safe on a dev machine: nothing here touches disks, keyslots or PAM. test-selfheal.sh
# is left out because it needs root and an interactive login (see its header).
set -euo pipefail
cd "$(dirname "$0")/.."

lint() {
  local f
  while IFS= read -r f; do bash -n "$f"; done < <(git ls-files '*.sh')
  git ls-files '*.py' | xargs python3 -m py_compile
  echo "lint: OK"
}

test_all() {
  local f
  for f in scripts/test-*.sh imaging/test-*.sh; do
    [ "$f" = scripts/test-selfheal.sh ] && continue
    echo "== $f"; bash "$f"
  done
  for f in scripts/test-*.py; do echo "== $f"; python3 "$f"; done
  echo "test: OK"
}

case "${1:-}" in
  lint) lint ;;
  test) test_all ;;
  *) echo "usage: $0 lint|test" >&2; exit 2 ;;
esac
