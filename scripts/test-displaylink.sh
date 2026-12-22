#!/bin/bash
# DisplayLink install plan: latest Synaptics APT driver, generic-kernel EVDI first.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
script="$here/install-displaylink.sh"
[ -f "$script" ] || { echo "missing $script"; exit 1; }
bash -n "$script"
text=$(cat "$script")
echo "$text" | grep -q 'displaylink-driver'
echo "$text" | grep -q 'linux-modules-evdi-generic'
echo "$text" | grep -q 'evdi-dkms'
echo "$text" | grep -q 'non-free'
echo "$text" | grep -q 'synaptics-repository-keyring\|ppa:synaptics-displaylink/displaylink-driver'
# Must not switch the laptop onto the OEM kernel just to get EVDI.
echo "$text" | grep -vq 'linux-modules-evdi-oem'
echo "$text" | grep -q 'signed-by'
# The driver package must see evdi-dkms already installed, or apt picks the OEM kernel.
awk '/evdi-dkms/{dkms=NR} /apt-get install -y displaylink-driver/{drv=NR} END{exit !(dkms && drv && dkms < drv)}' "$script"
echo ok
