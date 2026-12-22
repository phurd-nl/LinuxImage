#!/bin/bash
# install-chromium.sh: install the Chromium snap at first boot and connect it to the vault.
#
#   sudo bash scripts/install-chromium.sh
#
# snapd does not run in the installer chroot, so late-install adds a first-boot unit that runs
# this until it succeeds (Firefox, which Ubuntu ships, covers the gap). Chromium must use the
# GNOME vault through password-manager-service: without it the snap stores saved passwords in
# plain text ("basic" store). Policies are read from /etc/chromium-browser/policies/managed.
# Safe to re-run. Reversible: snap remove chromium.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 1; }
log() { echo "[chromium] $*"; }

snap wait system seed.loaded 2>/dev/null || true
# Force-installed Teams pop-out is read from the snap's own common directory.
install -d /var/snap/chromium/common/nextlink-extensions
if [ -f /usr/share/nextlink/nextlink-extensions/teams-chat-popout.crx ]; then
  cp -a /usr/share/nextlink/nextlink-extensions/. /var/snap/chromium/common/nextlink-extensions/
fi
if ! snap list chromium >/dev/null 2>&1; then
  for attempt in 1 2 3 4 5; do
    snap install chromium && break
    log "store not reachable (attempt $attempt); retrying in 60 s"
    sleep 60
  done
fi
snap list chromium >/dev/null 2>&1 || { log "ERROR: Chromium is not installed"; exit 1; }
snap connect chromium:password-manager-service
# Columns: Interface Plug Slot Notes. A disconnected plug shows Slot "-".
snap connections chromium 2>/dev/null | awk '$1=="password-manager-service" && $3==":password-manager-service"' | grep -q . \
  || { log "ERROR: Chromium is not connected to the vault"; exit 1; }
log "Chromium installed and connected to the vault"
