#!/bin/bash
# Install the TPM-sealed GNOME keyring helper. First sign-in creates a random
# password, seals it to PCR 7 with clevis encrypt tpm2, and unlocks gnome-keyring.
# The password is escrowed by serial and user. It is never written to the log.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "run as root"; exit 1; }
here="$(cd "$(dirname "$0")" && pwd)"
export DEBIAN_FRONTEND=noninteractive
apt-get install -y gnome-keyring clevis clevis-tpm2 tpm2-tools >/dev/null
install -d -m 700 /var/lib/nextlink-vault
install -m 755 "$here/vault_keyring.py" /usr/local/sbin/nextlink-vault
# PAM sign-in: optional so a vault failure does not block the desktop.
if ! grep -q 'nextlink-vault' /etc/pam.d/common-session; then
  echo "session optional pam_exec.so quiet /usr/local/sbin/nextlink-vault ensure" >> /etc/pam.d/common-session
fi
# GNOME starts the keyring after PAM, so unlock again once the desktop session is up.
install -d /etc/sudoers.d
printf '%s\n' 'ALL ALL=(root) NOPASSWD: /usr/local/sbin/nextlink-vault unlock-self' > /etc/sudoers.d/nextlink-vault
chmod 440 /etc/sudoers.d/nextlink-vault
visudo -cf /etc/sudoers.d/nextlink-vault >/dev/null
install -d /etc/xdg/autostart
cat > /etc/xdg/autostart/nextlink-vault.desktop << 'EOF'
[Desktop Entry]
Type=Application
Name=Nextlink vault
Exec=sudo -n /usr/local/sbin/nextlink-vault unlock-self
X-GNOME-Autostart-enabled=true
NoDisplay=true
EOF

# Kernel updates can change PCR 7. Reseal after a successful unseal, same as /home.
install -d /etc/kernel/postinst.d
cat > /etc/kernel/postinst.d/zz-nextlink-vault-reseal << 'HOOK'
#!/bin/sh
for jwe in /var/lib/nextlink-vault/*.jwe; do
  [ -f "$jwe" ] || continue
  user=$(basename "$jwe" .jwe)
  /usr/local/sbin/nextlink-vault reseal "$user" || true
done
HOOK
chmod 755 /etc/kernel/postinst.d/zz-nextlink-vault-reseal
echo "[vault] TPM-sealed keyring helper installed"
