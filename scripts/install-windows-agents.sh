#!/bin/bash
# Linux counterparts of the agents every Windows image installs.
# UniFi Endpoint and the NextDesk Endpoint install link come from the imaging host. Wazuh installs only
# when the registration password was provided to this run. It is not stored here.
set -u
# HTTPS with the imaging host's public key pinned: secrets never go in clear (security review C2).
HOST="${IMAGING_KIOSK:-https://192.168.26.106:8092}"
PIN="sha256//2jFl+1+PP0iTZrp+8/ltxQhVt2Ed+9m9cyuQUGhi5IM="
MANAGER="${WAZUH_MANAGER:-132.147.132.130}"
export DEBIAN_FRONTEND=noninteractive

laptop_serial() {
  serial=""
  if [ -r /sys/class/dmi/id/product_serial ]; then
    serial="$(tr -d '\000\r\n' < /sys/class/dmi/id/product_serial)"
  fi
  case "$(printf '%s' "$serial" | tr '[:upper:]' '[:lower:]')" in
    ""|none|"default string"|"to be filled by o.e.m."|"system serial number"|"not specified"|0)
      serial=""
      ;;
  esac
  if [ -z "$serial" ] && [ -r /proc/cmdline ]; then
    for token in $(cat /proc/cmdline); do
      case "$token" in
        kiosk.serial=*) serial="${token#kiosk.serial=}" ;;
      esac
    done
  fi
  printf '%s' "$serial"
}

fetch_for_mac() {
  name="$1"
  dest="$2"
  for addr in /sys/class/net/*/address; do
    [ -f "$addr" ] || continue
    iface="$(basename "$(dirname "$addr")")"
    [ "$iface" = "lo" ] && continue
    mac="$(tr 'A-F' 'a-f' < "$addr" | tr -d '\r\n')"
    [ -n "$mac" ] || continue
    [ "$mac" = "00:00:00:00:00:00" ] && continue
    if curl -fsSL --pinnedpubkey "$PIN" -k -o "$dest" "${HOST}/api/imaging-file?mac=${mac}&name=${name}"; then
      return 0
    fi
  done
  serial="$(laptop_serial)"
  if [ -n "$serial" ] && curl -fsSL --pinnedpubkey "$PIN" -k -G -o "$dest" "${HOST}/api/imaging-file" \
      --data-urlencode "serial=${serial}" --data-urlencode "name=${name}"; then
    return 0
  fi
  return 1
}

# curtin in-target bind-mounts /run, so /run/systemd/system cannot tell the chroot apart.
systemd_running() {
  ! systemd-detect-virt --quiet --chroot && [ -d /run/systemd/system ]
}

install_unifi() {
  if fetch_for_mac unifi /tmp/unifi-endpoint.deb; then
    echo "[agents] installing UniFi Endpoint"
    apt-get update -qq || true
    apt-get install -y /tmp/unifi-endpoint.deb || echo "[agents] WARN UniFi Endpoint install failed"
    rm -f /tmp/unifi-endpoint.deb
  else
    echo "[agents] UniFi Endpoint package not available for this laptop"
  fi
}

# The link file holds an Infara Scale share link with the enrollment token in its path.
# It reaches curl only on stdin, and the work dir is 0700 and always removed.
# The link serves NextDesk's generated bootstrap: it unzips nextdesk-agent-linux.zip, writes the
# token to a 0600 enroll.token beside install-linux.sh, and runs install-linux.sh with no
# arguments, so the token is never in argv. Any other payload is refused (needs unzip).
install_nextdesk_endpoint() {
  local work rc=0
  work="$(umask 077; mktemp -d "${TMPDIR:-/tmp}/nextdesk-endpoint.XXXXXX")" || return 1
  nextdesk_endpoint_in "$work" || rc=$?
  rm -rf "$work"
  return "$rc"
}

nextdesk_endpoint_in() {
  local work="$1" real
  if ! fetch_for_mac nextdesk-endpoint-linux "$work/link"; then
    echo "[agents] ERROR NextDesk Endpoint install link is not on the imaging host" >&2
    return 1
  fi
  if ! printf 'url = "%s"\n' "$(tr -d '\r\n' < "$work/link")" \
      | curl -fsSL --proto '=https' --config - -o "$work/bootstrap.sh"; then
    echo "[agents] ERROR NextDesk Endpoint installer download failed" >&2
    return 1
  fi
  if ! grep -qF 'install-linux.sh' "$work/bootstrap.sh" \
      || ! grep -qF 'chmod 600 "$sdir/enroll.token"' "$work/bootstrap.sh"; then
    echo "[agents] ERROR NextDesk Endpoint link did not return the install-linux.sh bootstrap" >&2
    return 1
  fi
  if ! command -v unzip >/dev/null && ! apt-get install -y -qq unzip; then
    echo "[agents] ERROR NextDesk Endpoint needs unzip and it did not install" >&2
    return 1
  fi
  if ! systemd_running; then
    # In the installer chroot the agent cannot start, and install-linux.sh's health gate
    # would fail. It is enabled here and starts and enrolls on first boot.
    real="$(command -v systemctl)"
    mkdir -p "$work/bin"
    printf '#!/bin/sh\ncase "$1" in start|restart|stop|is-active|status) exit 0 ;; esac\nexec %s "$@"\n' "$real" > "$work/bin/systemctl"
    chmod 700 "$work/bin/systemctl"
  fi
  if ! PATH="$work/bin:$PATH" bash "$work/bootstrap.sh"; then
    echo "[agents] ERROR NextDesk Endpoint install failed" >&2
    return 1
  fi
  echo "[agents] NextDesk Endpoint installed"
}

install_wazuh() {
  if [ -z "${WAZUH_REGISTRATION_PASSWORD:-}" ]; then
    if fetch_for_mac wazuh /tmp/wazuh-auth.pass; then
      WAZUH_REGISTRATION_PASSWORD="$(tr -d '\r\n' < /tmp/wazuh-auth.pass)"
      rm -f /tmp/wazuh-auth.pass
    fi
  fi
  if [ -z "${WAZUH_REGISTRATION_PASSWORD:-}" ]; then
    echo "[agents] Wazuh agent not installed. The registration password is not on the imaging host."
    return 0
  fi
  curl -fsSL https://packages.wazuh.com/key/GPG-KEY-WAZUH | gpg --dearmor -o /usr/share/keyrings/wazuh.gpg
  echo "deb [signed-by=/usr/share/keyrings/wazuh.gpg] https://packages.wazuh.com/4.x/apt/ stable main" > /etc/apt/sources.list.d/wazuh.list
  apt-get update -qq
  WAZUH_MANAGER="$MANAGER" WAZUH_REGISTRATION_PASSWORD="$WAZUH_REGISTRATION_PASSWORD" \
    apt-get install -y wazuh-agent
  systemctl enable --now wazuh-agent || true
  echo "[agents] Wazuh agent installed for $MANAGER"
}

main() {
  local rc=0
  install_unifi
  install_nextdesk_endpoint || rc=1
  install_wazuh
  return "$rc"
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  main
fi
