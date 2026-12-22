#!/bin/bash
# Work desktop, OneDrive, and ongoing OS and driver updates.
# Safe to re-run. A missing package is logged and does not stop the image.
set -u
export DEBIAN_FRONTEND=noninteractive
log() { echo "[ubuntu-desktop] $*"; }

here="$(cd "$(dirname "$0")" && pwd)"
apps="$here"

apt-get update -qq || log "apt update failed"
# The browser is Chromium, a snap: snapd is not running here, so install-chromium.sh adds it at first boot.
apt-get install -y unattended-upgrades ubuntu-drivers-common fwupd nautilus \
  || apt-get install -y unattended-upgrades ubuntu-drivers-common fwupd || log "base packages incomplete"
apt-get install -y nautilus || log "Files was not installed"
apt-get install -y onedrive || log "OneDrive package is not in this Ubuntu archive"
# The OneDrive icon shows its sign-in code with zenity and copies it with wl-copy.
apt-get install -y zenity wl-clipboard libnotify-bin || log "zenity / wl-clipboard did not install"
# Remmina replaces MobaXterm. FileZilla replaces WinSCP. Neither has a Linux build.
apt-get install -y remmina filezilla || log "Remmina or FileZilla did not install"

install -d /usr/share/icons/hicolor/256x256/apps
icon_base="http://192.168.26.106:8090/nocloud/extras/icons"
for name in teams-pwa outlook-pwa; do
  curl -fsSL "${icon_base}/${name}.png" -o "/usr/share/icons/hicolor/256x256/apps/${name}.png" \
    || log "icon ${name} was not downloaded"
done

python3 - "$here" << 'PY'
import pathlib, sys
sys.path.insert(0, sys.argv[1])
from ubuntu_desktop import (
    BROWSER_POLICY, OUTLOOK_ICON, OUTLOOK_URL, TEAMS_ICON, TEAMS_URL,
    browser_managed_policy, default_browser_mimeapps, desktop_file,
    firefox_policy, install_onedrive,
    session_defaults, skip_new_laptop_questions, update_policy,
)

root = pathlib.Path("/")
apps = root / "usr/share/applications"
apps.mkdir(parents=True, exist_ok=True)
(apps / "teams-pwa.desktop").write_text(desktop_file("Microsoft Teams", TEAMS_URL, "teams-pwa", TEAMS_ICON))
(apps / "outlook-pwa.desktop").write_text(desktop_file("Outlook", OUTLOOK_URL, "outlook-pwa", OUTLOOK_ICON))
install_onedrive(root)

db = root / "etc/dconf/db/local.d"
db.mkdir(parents=True, exist_ok=True)
(db / "01-nextlink-dock").write_text(session_defaults())
profile = root / "etc/dconf/profile"
profile.mkdir(parents=True, exist_ok=True)
(profile / "user").write_text("user-db:user\nsystem-db:local\n")

policy = root / BROWSER_POLICY.lstrip("/")
policy.parent.mkdir(parents=True, exist_ok=True)
policy.write_text(browser_managed_policy())
mime = root / "etc/xdg/mimeapps.list"
mime.write_text(default_browser_mimeapps(mime.read_text() if mime.is_file() else ""))
firefox = root / "etc/firefox/policies"
firefox.mkdir(parents=True, exist_ok=True)
(firefox / "policies.json").write_text(firefox_policy())
skip_new_laptop_questions(root)

codename = "resolute"
osrel = pathlib.Path("/etc/os-release")
if osrel.is_file():
    for line in osrel.read_text().splitlines():
        if line.startswith("VERSION_CODENAME="):
            codename = line.split("=", 1)[1].strip().strip('"')
conf = root / "etc/apt/apt.conf.d"
conf.mkdir(parents=True, exist_ok=True)
(conf / "20auto-upgrades").write_text(
    'APT::Periodic::Update-Package-Lists "1";\n'
    'APT::Periodic::Unattended-Upgrade "1";\n'
    'APT::Periodic::AutocleanInterval "7";\n'
)
(conf / "52nextlink-unattended").write_text(update_policy(codename))
PY

dconf update || log "dconf update failed"
systemctl --global enable nextlink-onedrive-unstick.timer || log "OneDrive unstick timer not enabled"
systemctl enable --now fwupd-refresh.timer 2>/dev/null || log "fwupd timer not enabled"

cat > /etc/systemd/system/nextlink-driver-update.service << 'EOF'
[Unit]
Description=Install updated Ubuntu drivers and refresh firmware metadata
After=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/bin/ubuntu-drivers install
ExecStart=/usr/bin/fwupdmgr refresh
EOF
cat > /etc/systemd/system/nextlink-driver-update.timer << 'EOF'
[Unit]
Description=Weekly driver and firmware refresh

[Timer]
OnCalendar=weekly
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload
systemctl enable --now nextlink-driver-update.timer || log "driver timer not enabled"
ubuntu-drivers install || log "no extra drivers installed on this pass"

echo "== DisplayLink =="
if [ -f "$here/install-displaylink.sh" ]; then
  bash "$here/install-displaylink.sh" || log "DisplayLink driver did not install"
else
  curl -fsSL "http://192.168.26.106:8090/nocloud/extras/install-displaylink.sh" -o /tmp/install-displaylink.sh \
    && bash /tmp/install-displaylink.sh || log "DisplayLink driver did not install"
  rm -f /tmp/install-displaylink.sh
fi

echo "== TPM-sealed keyring =="
if [ -f "$here/install-vault-keyring.sh" ] && [ -f "$here/vault_keyring.py" ]; then
  bash "$here/install-vault-keyring.sh" || log "vault helper did not install"
else
  curl -fsSL "http://192.168.26.106:8090/nocloud/extras/vault_keyring.py" -o "$here/vault_keyring.py" || true
  curl -fsSL "http://192.168.26.106:8090/nocloud/extras/install-vault-keyring.sh" -o "$here/install-vault-keyring.sh" \
    && bash "$here/install-vault-keyring.sh" || log "vault helper did not install"
fi

echo "== Teams chat pop-out =="
install -d /usr/share/nextlink/nextlink-extensions
pop_tar=$(mktemp)
if curl -fsSL "http://192.168.26.106:8090/nocloud/extras/teams-popout.tar.gz" -o "$pop_tar"; then
  tar -xzf "$pop_tar" -C /usr/share/nextlink
fi
rm -f "$pop_tar"
curl -fsSL "http://192.168.26.106:8090/nocloud/extras/teams-chat-popout.crx" \
  -o /usr/share/nextlink/nextlink-extensions/teams-chat-popout.crx || log "Teams pop-out CRX missing"
curl -fsSL "http://192.168.26.106:8090/nocloud/extras/updates.xml" \
  -o /usr/share/nextlink/nextlink-extensions/updates.xml || log "Teams pop-out update file missing"

cat > /etc/systemd/system/nextlink-vendor-update.service << 'EOF'
[Unit]
Description=Refresh vendor apps that apt does not update
After=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/nextlink-vendor-update
EOF
cat > /etc/systemd/system/nextlink-vendor-update.timer << 'EOF'
[Unit]
Description=Monthly vendor app refresh

[Timer]
OnCalendar=monthly
Persistent=true

[Install]
WantedBy=timers.target
EOF
if [ -f "$here/vendor-app-update.sh" ]; then
  install -m 755 "$here/vendor-app-update.sh" /usr/local/sbin/nextlink-vendor-update
else
  curl -fsSL "http://192.168.26.106:8090/nocloud/extras/vendor-app-update.sh" -o /usr/local/sbin/nextlink-vendor-update \
    && chmod 755 /usr/local/sbin/nextlink-vendor-update || log "vendor update script missing"
fi
systemctl daemon-reload
systemctl enable --now nextlink-vendor-update.timer || log "vendor update timer not enabled"
log "desktop ready"
