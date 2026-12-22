#!/bin/bash
# late-install-linux-encryption.sh — run INSIDE the installed system (curtin in-target).
# Fetches the image scripts from the imaging host and prepares the first boot.
set -euo pipefail

ARTIFACT=/opt/linux-encryption-setup.tar.gz
INSTALL_ROOT=/opt/linux-encryption-setup
URL="${LINUX_ENCRYPTION_ARTIFACT_URL:-}"

# The setup bundle is not unpacked any more: it carried the old seed (with the NextAdmin
# password), the home-encryption wizard and the web GUI (security review C1, M6). Every script
# the image uses is fetched on its own below. The autoinstall still copies the bundle; drop it.
rm -f "$ARTIFACT"
install -d -m 755 -o root -g root "$INSTALL_ROOT" "$INSTALL_ROOT/scripts"
mkdir -p /var/lib/linux-encryption-setup /tmp/kiosk-scripts
fetch_extra() {
  name="$1"
  dest="$2"
  tmp="$(mktemp)"
  if curl -fsSL "http://192.168.26.106:8090/nocloud/extras/${name}" -o "$tmp"; then
    mkdir -p "$(dirname "$dest")"
    cp "$tmp" "$dest"
    rm -f "$tmp"
    return 0
  fi
  rm -f "$tmp"
  echo "WARN: ${name} was not refreshed"
  return 1
}
fetch_extra ubuntu_apps.py /tmp/kiosk-scripts/ubuntu_apps.py || true
if [ -f /tmp/kiosk-scripts/ubuntu_apps.py ]; then
  echo "== Saving the kiosk software list while the imaging cable is up =="
  python3 /tmp/kiosk-scripts/ubuntu_apps.py --save /var/lib/linux-encryption-setup/kiosk-selection.json || echo "WARN: kiosk list not saved"
fi
# Disk encryption is done by the installer (TPM-backed full disk). Nothing to fetch here.

# One name per laptop, from its serial: every image was "ubuntu-laptop", which collides in
# Wazuh, DHCP and logs (review H2). Set before the agents register.
serial=$(tr -cd 'A-Za-z0-9-' < /sys/class/dmi/id/product_serial 2>/dev/null)
if [ -n "$serial" ]; then
  echo "NL-$serial" > /etc/hostname
  if grep -q '^127.0.1.1' /etc/hosts; then sed -i "s/^127.0.1.1.*/127.0.1.1\tNL-$serial/" /etc/hosts
  else printf '127.0.1.1\tNL-%s\n' "$serial" >> /etc/hosts; fi
  hostname "NL-$serial" 2>/dev/null || true
fi

# The employee signs in with Entra. Do not open the password kiosk.
rm -f /etc/xdg/autostart/linux-encryption-wizard.desktop
rm -f /etc/systemd/system/multi-user.target.wants/linux-encryption-wizard.service
# Hide nextadmin before the first login. The Entra snap itself waits until
# the real boot, because snapd is not running in this installer.
install -d /etc/dconf/profile /etc/dconf/db/gdm.d /var/lib/AccountsService/users
if [ ! -f /etc/dconf/profile/gdm ]; then
  printf 'user-db:user\nsystem-db:gdm\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n' > /etc/dconf/profile/gdm
fi
cat > /etc/dconf/db/gdm.d/01-entra-login << 'EOF'
[org/gnome/login-screen]
disable-user-list=true
EOF
cat > /var/lib/AccountsService/users/nextadmin << 'EOF'
[User]
SystemAccount=true
EOF
dconf update || true
echo "== Office Wi-Fi =="
if fetch_extra setup-wifi.sh "$INSTALL_ROOT/scripts/setup-wifi.sh"; then
  bash "$INSTALL_ROOT/scripts/setup-wifi.sh" || echo "WARN: Wi-Fi not configured"
fi
fetch_extra imaging-firstboot.sh "$INSTALL_ROOT/scripts/imaging-firstboot.sh" || true
chmod 755 "$INSTALL_ROOT/scripts/imaging-firstboot.sh" 2>/dev/null || true
cat > /etc/systemd/system/imaging-firstboot.service << 'UNIT'
[Unit]
Description=File the disk recovery key and send the imaging report
# Not After= the agents: an agent ordered after graphical.target made a cycle and
# systemd dropped this job (11 Nov). imaging-firstboot.sh waits up to 3 minutes for them instead.
After=network-online.target snapd.seeded.service nextlink-entra-authd.service
Wants=network-online.target
ConditionPathExists=!/var/lib/linux-encryption-setup/report-sent
StartLimitIntervalSec=0

[Service]
# simple, not oneshot: a oneshot in multi-user.target holds the target until it exits, and
# units after graphical.target then cannot start while the report waits for them (11 Nov).
Type=simple
ExecStart=/opt/linux-encryption-setup/scripts/imaging-firstboot.sh
Restart=on-failure
RestartSec=120

[Install]
WantedBy=multi-user.target
UNIT
mkdir -p /etc/systemd/system/multi-user.target.wants
ln -sfn /etc/systemd/system/imaging-firstboot.service /etc/systemd/system/multi-user.target.wants/imaging-firstboot.service

echo "== Applying laptop baseline (firewall, no discovery listeners, Timeshift) =="
for extra in harden-image-baseline.sh setup-timeshift.sh; do
  curl -fsSL "http://192.168.26.106:8090/nocloud/extras/$extra" -o "$INSTALL_ROOT/scripts/$extra" || true
done
chmod 755 "$INSTALL_ROOT/scripts/harden-image-baseline.sh" "$INSTALL_ROOT/scripts/setup-timeshift.sh" 2>/dev/null || true
IMAGE_HARDEN_CONFIRM=1 bash "$INSTALL_ROOT/scripts/harden-image-baseline.sh" --apply || echo "WARN: laptop baseline did not finish"

# UbuntuOauth public client. No client secret. Override with the env vars.
export ENTRA_TENANT_ID="${ENTRA_TENANT_ID:-143673a5-ff46-4d23-8255-b4ef07861814}"
export ENTRA_CLIENT_ID="${ENTRA_CLIENT_ID:-699c85ff-50ac-4b83-bfbc-3cc270cd306c}"

if [ -n "${ENTRA_TENANT_ID:-}" ] && [ -n "${ENTRA_CLIENT_ID:-}" ]; then
  echo "== Enabling Entra ID login (authd) =="
  fetch_extra setup-entra-authd.sh "$INSTALL_ROOT/scripts/setup-entra-authd.sh" || true
  chmod 755 "$INSTALL_ROOT/scripts/setup-entra-authd.sh" || true
  if [ ! -f "$INSTALL_ROOT/scripts/setup-entra-authd.sh" ]; then
    echo "WARN: Entra login script was not downloaded"
  else
  # snapd is not running in the installer chroot. Installing the broker
  # here aborts the image. The first real boot runs it once snapd is up.
  cat > /etc/systemd/system/nextlink-entra-authd.service <<EOF
[Unit]
Description=Install Entra login
After=snapd.seeded.service network-online.target linux-encryption-unattended.service
Wants=snapd.seeded.service network-online.target
ConditionPathExists=!/var/lib/linux-encryption-setup/entra-authd-installed
StartLimitIntervalSec=0

[Service]
# simple, not oneshot: the store retries can take 10 minutes and must not hold up the boot.
Type=simple
Environment=IMAGE_HARDEN_CONFIRM=1
Environment=ENTRA_TENANT_ID=$ENTRA_TENANT_ID
Environment=ENTRA_CLIENT_ID=$ENTRA_CLIENT_ID
ExecStartPre=/bin/sh -c 'echo "Installing sign-in." >/dev/console'
ExecStart=/bin/sh -c '/opt/linux-encryption-setup/scripts/setup-entra-authd.sh --apply && touch /var/lib/linux-encryption-setup/entra-authd-installed'
# The script retries the store for up to 10 minutes; if it still fails, try again later.
Restart=on-failure
RestartSec=120
StandardOutput=journal+console
StandardError=journal+console

[Install]
WantedBy=multi-user.target
EOF
  mkdir -p /etc/systemd/system/multi-user.target.wants
  ln -sfn /etc/systemd/system/nextlink-entra-authd.service /etc/systemd/system/multi-user.target.wants/nextlink-entra-authd.service
  rm -f /etc/systemd/system/gdm.service.d/wait-for-entra.conf
  echo "Entra login does not hold the sign-in screen"
  fi
else
  echo "== Entra login skipped (set ENTRA_TENANT_ID and ENTRA_CLIENT_ID to enable) =="
fi

# Optional Ansible recovery passphrase server (edit URL for your environment)
if [ -n "${ANSIBLE_API_URL:-}" ]; then
  mkdir -p /etc/systemd/system/linux-encryption-wizard.service.d
  cat > /etc/systemd/system/linux-encryption-wizard.service.d/ansible.conf <<EOF
[Service]
Environment=ANSIBLE_API_URL=${ANSIBLE_API_URL}
Environment=ANSIBLE_PUSH_URL=${ANSIBLE_PUSH_URL:-${ANSIBLE_API_URL}}
EOF
  systemctl daemon-reload
fi

echo "== Installing the software checked on the kiosk =="
mkdir -p "$INSTALL_ROOT/scripts"
for extra in ubuntu_apps.py ubuntu-desktop.sh ubuntu_desktop.py install-windows-agents.sh install-displaylink.sh install-vault-keyring.sh vault_keyring.py vendor-app-update.sh; do
  fetch_extra "$extra" "$INSTALL_ROOT/scripts/$extra" || true
done
chmod 755 "$INSTALL_ROOT/scripts/ubuntu-desktop.sh" "$INSTALL_ROOT/scripts/install-windows-agents.sh" \
  "$INSTALL_ROOT/scripts/install-displaylink.sh" "$INSTALL_ROOT/scripts/install-vault-keyring.sh" \
  "$INSTALL_ROOT/scripts/vendor-app-update.sh" 2>/dev/null || true
APP_PY="$INSTALL_ROOT/scripts/ubuntu_apps.py"
if [ ! -f "$APP_PY" ] && [ -f /tmp/kiosk-scripts/ubuntu_apps.py ]; then
  APP_PY=/tmp/kiosk-scripts/ubuntu_apps.py
fi
if [ -f "$APP_PY" ]; then
  if [ -f /var/lib/linux-encryption-setup/kiosk-selection.json ]; then
    python3 "$APP_PY" --apply --from-file /var/lib/linux-encryption-setup/kiosk-selection.json || echo "WARN: one or more Ubuntu apps did not install"
  else
    python3 "$APP_PY" --apply || echo "WARN: one or more Ubuntu apps did not install"
  fi
else
  echo "WARN: ubuntu_apps.py missing"
fi

install -d /usr/share/nextlink/nextlink-extensions
fetch_extra teams-chat-popout.crx /usr/share/nextlink/nextlink-extensions/teams-chat-popout.crx || true
fetch_extra updates.xml /usr/share/nextlink/nextlink-extensions/updates.xml || true

echo "== Work desktop, OneDrive, OS updates, and driver updates =="
if [ -f "$INSTALL_ROOT/scripts/ubuntu-desktop.sh" ]; then
  bash "$INSTALL_ROOT/scripts/ubuntu-desktop.sh" || echo "WARN: desktop setup did not finish"
fi

echo "== Chromium (first boot: snapd is not running in the installer) =="
if fetch_extra install-chromium.sh "$INSTALL_ROOT/scripts/install-chromium.sh"; then
  chmod 755 "$INSTALL_ROOT/scripts/install-chromium.sh"
  cat > /etc/systemd/system/nextlink-chromium.service <<'EOF'
[Unit]
Description=Install Chromium and connect it to the vault
After=snapd.seeded.service network-online.target
Wants=snapd.seeded.service network-online.target
ConditionPathExists=!/var/lib/linux-encryption-setup/chromium-installed
StartLimitIntervalSec=0

[Service]
Type=simple
ExecStart=/bin/sh -c '/opt/linux-encryption-setup/scripts/install-chromium.sh && mkdir -p /var/lib/linux-encryption-setup && touch /var/lib/linux-encryption-setup/chromium-installed'
Restart=on-failure
RestartSec=120

[Install]
WantedBy=multi-user.target
EOF
  mkdir -p /etc/systemd/system/multi-user.target.wants
  ln -sfn /etc/systemd/system/nextlink-chromium.service /etc/systemd/system/multi-user.target.wants/nextlink-chromium.service
fi

echo "== Windows-style desktop (taskbar, Start menu, NextDesk wallpaper, shortcuts) =="
# Its own guardrail checks that sign-in files (PAM, authd, GDM, sudo, polkit) are untouched.
wl_tar="$(mktemp)"
if fetch_extra windows-layout.tar.gz "$wl_tar"; then
  # Kept outside $INSTALL_ROOT (first boot deletes that) so --verify and --rollback stay available.
  wl_new="$(mktemp -d /usr/local/lib/.nextlink-windows-layout.XXXXXX)"
  if tar -xzf "$wl_tar" -C "$wl_new" --strip-components=1 && [ -f "$wl_new/windows-layout.sh" ]; then
    chmod 755 "$wl_new"
    rm -rf /usr/local/lib/nextlink-windows-layout
    mv "$wl_new" /usr/local/lib/nextlink-windows-layout
  else
    rm -rf "$wl_new"
  fi
  [ -f /usr/local/lib/nextlink-windows-layout/windows-layout.sh ] \
    && bash /usr/local/lib/nextlink-windows-layout/windows-layout.sh --install \
    || echo "WARN: Windows-style desktop did not install; the laptop keeps the stock Ubuntu desktop"
fi
rm -f "$wl_tar"
if ! python3 - << 'PY'
import json, pathlib, sys
sys.path.insert(0, "/opt/linux-encryption-setup/scripts")
try:
    from ubuntu_desktop import login_banner
except Exception:
    raise SystemExit(0)
saved = pathlib.Path("/var/lib/linux-encryption-setup/kiosk-selection.json")
employee = ""
try:
    employee = json.loads(saved.read_text()).get("employee") or ""
except Exception:
    pass
issue = login_banner("").replace("\\n", "\n")
pathlib.Path("/etc/issue").write_text(issue + "\n\n")
pathlib.Path("/etc/issue.net").write_text(issue + "\n")
legal = login_banner("")
welcome = login_banner(employee)
dconf = pathlib.Path("/etc/dconf/db/gdm.d/01-entra-login")
lines = dconf.read_text().splitlines() if dconf.is_file() else ["[org/gnome/login-screen]", "disable-user-list=true"]
lines = [line for line in lines if not line.startswith("banner-message-")]
if not any(line.startswith("[org/gnome/login-screen]") for line in lines):
    lines.insert(0, "[org/gnome/login-screen]")
lines.append("banner-message-enable=true")
lines.append("banner-message-text='%s'" % welcome)
dconf.parent.mkdir(parents=True, exist_ok=True)
dconf.write_text("\n".join(lines) + "\n")
post = pathlib.Path("/etc/gdm3/PostLogin")
post.mkdir(parents=True, exist_ok=True)
(post / "Default").write_text("""#!/bin/bash
name="${1:-${USER:-}}"
if [ -z "$name" ] || [ "$name" = "nextadmin" ]; then
  exit 0
fi
# The welcome line goes after the employee's first sign-in; the legal notice stays.
file=/etc/dconf/db/gdm.d/01-entra-login
if [ -f "$file" ] && ! grep -q "^banner-message-text='%s'$" "$file"; then
  sed -i "s/^banner-message-text=.*/banner-message-text='%s'/" "$file"
  dconf update || true
fi
exit 0
""" % (legal, legal))
(post / "Default").chmod(0o755)
PY
then
  echo "WARN: welcome line was not written"
fi
dconf update || true
if [ -f "$INSTALL_ROOT/scripts/install-windows-agents.sh" ]; then
  bash "$INSTALL_ROOT/scripts/install-windows-agents.sh" || echo "WARN: agent setup did not finish"
fi

# Panel self-refresh off on the Iris Xe panels. Do not add i915.modeset=0:
# it leaves GNOME on the firmware framebuffer with no acceleration or backlight.
install -d /etc/default/grub.d
cat > /etc/default/grub.d/99-nextlink-panel.cfg << 'EOF'
for flag in i915.enable_psr=0; do
  case " $GRUB_CMDLINE_LINUX_DEFAULT " in
    *" $flag "*) ;;
    *) GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT $flag" ;;
  esac
done
EOF
update-grub || echo "WARN: the installed boot line was not updated"

# GNOME Shell 50 (Ubuntu 26.04) is Wayland-only. WaylandEnable=false leaves GDM
# with no way to draw the sign-in screen, so the panel goes blank. Leave it on.

# The temporary journal uploader (nextlink-boot-log, every 2 minutes to :5514) is gone
# (security review C2). Remove it if an older image left it behind.
rm -f /etc/systemd/system/timers.target.wants/nextlink-boot-log.timer /etc/systemd/system/nextlink-boot-log.timer \
  /etc/systemd/system/nextlink-boot-log.service /usr/local/sbin/nextlink-boot-log

# Up to date before handoff (review H5). snapd is refreshed at first boot, when it runs.
DEBIAN_FRONTEND=noninteractive apt-get -y -o Dpkg::Options::=--force-confold upgrade || echo "WARN: apt upgrade did not finish"

# Anything a root unit runs must be root-owned and not group-writable (review C1).
chown -R root:root "$INSTALL_ROOT"
chmod -R go-w "$INSTALL_ROOT"
mkdir -p /var/lib/linux-encryption-setup
echo "pending" > /var/lib/linux-encryption-setup/image-prepared

# This script holds the imaging-host URL. It has already run. Do not ship it.
rm -f /opt/late-install-linux-encryption.sh

echo "== Laptop prepared for first boot =="