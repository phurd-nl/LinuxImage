#!/bin/bash
# windows-layout.sh: Windows-style taskbar, Start menu, wallpaper and login look (prototype).
#
#   sudo bash scripts/windows-layout.sh --install    # apply, then log out and back in
#   sudo bash scripts/windows-layout.sh --verify     # what is installed, and nothing in a sign-in path
#   sudo bash scripts/windows-layout.sh --rollback   # remove only what --install added
#
# Guards: refuses unless this is GNOME Shell 50 under GDM. Every extension archive must
# match its pinned SHA-256 and run only in the user session (never the login or lock
# screen). apt must not plan to remove anything. PAM, nsswitch, authd, the Entra broker,
# sshd, sudoers, polkit, GDM and the dconf profiles are snapshotted at the start of --install
# and --rollback and compared at the end of the same run; any difference fails it. The
# snapshot is not kept: other tools (Entra setup, the login banner) change those files later
# on purpose. Nothing is downloaded and GDM is never restarted.
# Reversible: --rollback deletes only the paths this code owns (windows_layout.owned_paths),
# never a list read from disk, and rebuilds dconf.
# It works from a TTY or SSH, with no desktop. See docs/windows-layout.md.
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "run as root: sudo bash $0 ${1:---install}"; exit 1; }
here="$(cd "$(dirname "$0")" && pwd)"
py="$here/windows_layout.py"
state_dir=/var/lib/nextlink-windows-layout
state="$state_dir/installed.json"
guard=""   # per run: set by start_guard, compared by check_guard
ext_root=/usr/share/gnome-shell/extensions
marker=.nextlink-owned
vendor="${VENDOR:-}"
for d in "$here/../imaging/extensions" "$here/extensions"; do
  [ -z "$vendor" ] && [ -d "$d" ] && vendor="$(cd "$d" && pwd)"
done

mkdir -p "$state_dir"
exec > >(tee -a /var/log/nextlink-windows-layout.log) 2>&1
log() { echo "[windows-layout] $*"; }
die() { log "STOP: $*"; exit 1; }

record_versions() {
  log "gnome-shell $(gnome-shell --version 2>/dev/null | awk '{print $3}')"
  for p in gdm3 authd gnome-shell-ubuntu-extensions; do
    log "$p $(dpkg-query -W -f='${Version}' "$p" 2>/dev/null || echo absent)"
  done
  log "authd-msentraid snap: $(snap list authd-msentraid 2>/dev/null | awk 'NR==2{print $2" rev "$3" "$4}' || true)"
}

preflight() {
  local major
  major="$(gnome-shell --version 2>/dev/null | awk '{print $3}' | cut -d. -f1)"
  [ "$major" = "50" ] || die "needs GNOME Shell 50, found '${major:-none}'"
  if [ -f /etc/X11/default-display-manager ]; then
    grep -q gdm3 /etc/X11/default-display-manager || die "display manager is not GDM; Entra login needs GDM"
  fi
  [ -n "$vendor" ] || die "no extension archives (imaging/extensions); set VENDOR="
  record_versions
}

verify_archives() {
  local tmp="$1" uuid zip sum
  while read -r uuid zip sum; do
    [ -f "$vendor/$zip" ] || die "missing $vendor/$zip"
    echo "$sum  $vendor/$zip" | sha256sum -c --quiet - || die "$zip does not match its pinned SHA-256"
    mkdir -p "$tmp/$uuid"
    python3 -I -c 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$vendor/$zip" "$tmp/$uuid"
    grep -q "\"$uuid\"" "$tmp/$uuid/metadata.json" || die "$zip is not $uuid"
    python3 "$py" user-only "$tmp/$uuid/metadata.json" || die "$uuid asks to run on the login or lock screen"
  done < <(python3 "$py" extensions)
  log "extension archives verified"
}

# The image already writes both profiles. On a stock VM they are missing, and without
# them GNOME ignores /etc/dconf/db/{local,gdm}.d. Same content as the image; only if absent.
ensure_profiles() {
  install -d /etc/dconf/profile
  if [ ! -f /etc/dconf/profile/user ]; then
    printf 'user-db:user\nsystem-db:local\n' > /etc/dconf/profile/user
    log "created /etc/dconf/profile/user (as the image does)"
  fi
  if [ ! -f /etc/dconf/profile/gdm ]; then
    printf 'user-db:user\nsystem-db:gdm\nfile-db:/usr/share/gdm/greeter-dconf-defaults\n' > /etc/dconf/profile/gdm
    log "created /etc/dconf/profile/gdm (as setup-entra-authd does)"
  fi
  grep -q '^system-db:local$' /etc/dconf/profile/user || die "/etc/dconf/profile/user does not read the local db"
  grep -q '^system-db:gdm$' /etc/dconf/profile/gdm || die "/etc/dconf/profile/gdm does not read the gdm db"
}

install_packages() {
  local pkgs sim
  pkgs="$(python3 "$py" packages)"
  # shellcheck disable=SC2086
  sim="$(apt-get -s install -y $pkgs)" || die "apt cannot plan: $pkgs"
  echo "$sim" | python3 "$py" apt-removals >/dev/null || die "apt would remove: $(echo "$sim" | python3 "$py" apt-removals)"
  # shellcheck disable=SC2086
  DEBIAN_FRONTEND=noninteractive apt-get install -y $pkgs
}

install_extensions() {
  local tmp="$1" uuid zip sum
  while read -r uuid zip sum; do
    if [ -d "$ext_root/$uuid" ] && [ ! -f "$ext_root/$uuid/$marker" ]; then
      die "$ext_root/$uuid was installed by something else; remove it first"
    fi
    rm -rf "${ext_root:?}/$uuid"
    cp -a "$tmp/$uuid" "$ext_root/$uuid"
    glib-compile-schemas "$ext_root/$uuid/schemas"
    echo "$zip $sum" > "$ext_root/$uuid/$marker"
    chmod -R u=rwX,go=rX "$ext_root/$uuid"
    log "installed $uuid"
  done < <(python3 "$py" extensions)
}

install_own_extensions() {
  local uuid
  for uuid in $(python3 "$py" own-extensions); do
    [ -d "$vendor/$uuid" ] || die "missing $vendor/$uuid"
    python3 "$py" check-own "$vendor/$uuid" || die "$uuid failed its safety check"
    if [ -d "$ext_root/$uuid" ] && [ ! -f "$ext_root/$uuid/$marker" ]; then
      die "$ext_root/$uuid was installed by something else; remove it first"
    fi
    rm -rf "${ext_root:?}/$uuid"
    cp -r "$vendor/$uuid" "$ext_root/$uuid"
    glib-compile-schemas "$ext_root/$uuid/schemas"
    echo "own" > "$ext_root/$uuid/$marker"
    chmod -R u=rwX,go=rX "$ext_root/$uuid"
    log "installed $uuid"
  done
}

warn_user_copies() {
  local uuid
  for uuid in $(python3 "$py" extensions | awk '{print $1}'); do
    for d in /home/*/.local/share/gnome-shell/extensions/"$uuid"; do
      [ -d "$d" ] && log "WARN: $d overrides the pinned version for that person"
    done
  done
  return 0
}

start_guard() {
  guard="$(mktemp)"
  python3 "$py" snapshot > "$guard"
  rm -f "$state_dir/guard-before.json"   # older builds kept it; it goes stale by design
}

check_guard() {
  if python3 "$py" compare "$guard"; then
    rm -f "$guard"
    log "guardrail: login, PAM, authd, sshd, sudo and polkit files unchanged"
  else
    die "guardrail: an authentication file changed (above). Investigate before logging out."
  fi
}

do_install() {
  preflight
  tmp="$(mktemp -d)"  # global: the EXIT trap runs after this function returns
  trap 'rm -rf "$tmp"' EXIT
  verify_archives "$tmp"
  ensure_profiles
  start_guard
  install_packages
  install_extensions "$tmp"
  install_own_extensions
  python3 - "$py" "$state" << 'PY'
import json, subprocess, sys
owned = json.loads(subprocess.run([sys.executable, sys.argv[1], "write", "/", "."],
                                  capture_output=True, text=True, check=True).stdout)
uuids = [l.split()[0] for l in subprocess.run([sys.executable, sys.argv[1], "extensions"],
         capture_output=True, text=True, check=True).stdout.splitlines()]
uuids += subprocess.run([sys.executable, sys.argv[1], "own-extensions"],
                        capture_output=True, text=True, check=True).stdout.split()
owned += [f"/usr/share/gnome-shell/extensions/{u}" for u in uuids]
open(sys.argv[2], "w").write(json.dumps({"owned": owned}, indent=2) + "\n")
PY
  dconf update
  warn_user_copies
  check_guard
  log "done. Log out and back in to see the new desktop. GDM was not restarted."
}

do_verify() {
  record_versions
  [ -f "$state" ] || die "not installed"
  local missing
  missing="$(python3 "$py" owned | while read -r p; do [ -e "$p" ] || echo "$p"; done)"
  [ -z "$missing" ] || die "missing: $missing"
  log "all layout files present"
  python3 "$py" owned-safe || die "a layout file sits inside a sign-in path"
  log "no layout file inside PAM, authd, GDM, sshd, sudo or polkit paths"
}

do_rollback() {
  [ -f "$state" ] || { log "nothing to roll back"; exit 0; }
  start_guard
  python3 "$py" owned > "$state_dir/rollback-list"
  python3 -I - "$state_dir/rollback-list" "$marker" << 'PY'
import os, shutil, sys
for path in open(sys.argv[1]).read().split():
    if os.path.isdir(path):
        if os.path.isfile(os.path.join(path, sys.argv[2])):
            shutil.rmtree(path)
            print(f"[windows-layout] removed {path}")
    elif os.path.lexists(path):
        os.unlink(path)
        print(f"[windows-layout] removed {path}")
for top in ("/usr/share/backgrounds/nextlink", "/usr/share/icons/Nextlink-Blue"):
    for dirpath, _dirs, _files in os.walk(top, topdown=False):
        if not os.listdir(dirpath):
            os.rmdir(dirpath)
PY
  rm -f "$state_dir/rollback-list"
  dconf update
  check_guard
  rm -f "$state"
  log "rolled back. Ubuntu Dock returns at the next login. Per-user taskbar tweaks stay in ~/.config/dconf but do nothing."
}

case "${1:---install}" in
  --install) do_install ;;
  --verify) do_verify ;;
  --rollback) do_rollback ;;
  *) echo "usage: $0 --install|--verify|--rollback"; exit 2 ;;
esac
