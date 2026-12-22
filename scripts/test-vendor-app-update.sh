#!/bin/bash
# Monthly vendor-app refresh on the laptop: UniFi, DisplayLink, optional SecureCRT/Tabby.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
script="$here/vendor-app-update.sh"
[ -f "$script" ] || { echo "missing $script"; exit 1; }
bash -n "$script"
text=$(cat "$script")
echo "$text" | grep -q 'unifi-endpoint'
echo "$text" | grep -q 'displaylink-driver'
desktop=$(cat "$here/ubuntu-desktop.sh")
echo "$desktop" | grep -q 'OnCalendar=monthly'
echo "$desktop" | grep -q 'nextlink-vendor-update'
echo ok
