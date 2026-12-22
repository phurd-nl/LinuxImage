#!/bin/bash
# Monthly refresh of vendor apps that apt unattended-upgrades does not cover.
# DisplayLink comes from the Synaptics APT repo. UniFi and optional SecureCRT
# come from the imaging host copies, which the host refreshes every night.
set -u
export DEBIAN_FRONTEND=noninteractive
log() { echo "[vendor-update] $*"; }
apt-get update -qq || true
if dpkg -s displaylink-driver >/dev/null 2>&1; then
  apt-get install -y --only-upgrade displaylink-driver || log "DisplayLink upgrade skipped"
fi
fetch_deb() {
  name="$1"
  url="$2"
  dest="/tmp/${name}.deb"
  if curl -fsSL --retry 2 -o "$dest" "$url"; then
    apt-get install -y "$dest" || log "$name install failed"
    rm -f "$dest"
  else
    log "$name package not available"
  fi
}
if dpkg -s unifi-endpoint >/dev/null 2>&1; then
  fetch_deb unifi-endpoint "http://192.168.26.106:8090/apps/unifi/unifi-endpoint-latest.deb"
fi
if dpkg -s scrt >/dev/null 2>&1 || dpkg -s securecrt >/dev/null 2>&1; then
  fetch_deb securecrt "http://192.168.26.106:8090/apps/securecrt/securecrt-latest-ubuntu26-amd64.deb"
fi
if dpkg -s tabby >/dev/null 2>&1; then
  fetch_deb tabby "http://192.168.26.106:8090/apps/tabby/tabby-latest-linux-x64.deb"
fi
log "vendor update pass finished"
