#!/bin/bash
# Install the latest DisplayLink driver from Synaptics APT on Ubuntu 26.04.
# The driver lives in the non-free component. EVDI is installed for the generic
# kernel first, and evdi-dkms is installed before displaylink-driver so apt does
# not pick the OEM EVDI modules. Secure Boot needs the signed EVDI modules
# Ubuntu ships. Safe to re-run. Reversible: apt-get remove displaylink-driver.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 1; }
log() { echo "[displaylink] $*"; }
export DEBIAN_FRONTEND=noninteractive

KEYRING_URL="https://www.synaptics.com/sites/default/files/Ubuntu/pool/stable/main/all/synaptics-repository-keyring.deb"
KEYRING_DEB="/tmp/synaptics-repository-keyring.deb"
LIST="/etc/apt/sources.list.d/synaptics-displaylink.list"
KEYRING="/usr/share/keyrings/synaptics-repository-keyring.gpg"

curl -fsSL --retry 3 -o "$KEYRING_DEB" "$KEYRING_URL"
apt-get install -y "$KEYRING_DEB"
rm -f "$KEYRING_DEB"
# The keyring package drops its own source. Keep one Signed-By entry we control.
if [ -f /usr/share/keyrings/synaptics-repository-keyring.gpg ]; then
  KEYRING=/usr/share/keyrings/synaptics-repository-keyring.gpg
elif [ -f /usr/share/keyrings/synaptics-archive-keyring.gpg ]; then
  KEYRING=/usr/share/keyrings/synaptics-archive-keyring.gpg
fi
codename=$(. /etc/os-release; echo "${VERSION_CODENAME:-resolute}")
echo "deb [arch=amd64 signed-by=${KEYRING}] https://www.synaptics.com/sites/default/files/Ubuntu stable main non-free" > "$LIST"
# Launchpad PPA is the fallback if the vendor repo has no resolute pocket yet.
if ! apt-get update -qq; then
  log "Synaptics repo update failed; trying the Launchpad PPA"
  echo "deb [arch=amd64 signed-by=/usr/share/keyrings/synaptics-displaylink.gpg] https://ppa.launchpadcontent.net/synaptics-displaylink/displaylink-driver/ubuntu ${codename} main" > "$LIST"
  curl -fsSL "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x49DACF4ED855459361512D69458BF1CA196508D9" \
    | gpg --dearmor -o /usr/share/keyrings/synaptics-displaylink.gpg
  apt-get update -qq
fi

# Signed generic EVDI first. Then evdi-dkms so displaylink-driver's OR-depends
# are already satisfied and apt does not install the OEM flavour.
apt-get install -y linux-modules-evdi-generic libevdi1 || log "Ubuntu EVDI packages differed"
apt-get install -y evdi-dkms || log "evdi-dkms package name differed; displaylink-driver will pull its own"
apt-get install -y displaylink-driver
log "DisplayLink driver installed"
