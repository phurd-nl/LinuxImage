#!/bin/bash
# preview-windows-layout.sh: screenshot the Windows-style layout without installing it.
#
#   bash scripts/preview-windows-layout.sh [out-dir] [1920x1080|3840x2160]
#
# Runs a headless GNOME Shell 50 in its own D-Bus session with a throwaway HOME, the
# pinned extensions and the generated dconf defaults. Takes screenshots of the desktop,
# the open Start menu, and the login screen (--mode=gdm, background and logo only; it
# has no GDM daemon behind it, so it is not a sign-in test). Safe on the dev machine:
# no root, nothing written outside a temp dir and out-dir, the real session untouched.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
out="${1:-$here/../build/windows-layout-preview}"
size="${2:-1920x1080}"
case "$size" in
  1920x1080|3840x2160) ;;
  *) echo "Expected 1920x1080 or 3840x2160" >&2; exit 2 ;;
esac
mkdir -p "$out"
out="$(cd "$out" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

python3 - "$here" "$work" << 'PY'
import json, subprocess, sys, zipfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import windows_layout as wl
work = Path(sys.argv[2])
vendor = Path(sys.argv[1]).parent / "imaging" / "extensions"
root = work / "root"
wl.write_files(root, vendor)
share = work / "share/gnome-shell/extensions"
for ext in wl.EXTENSIONS:
    with zipfile.ZipFile(vendor / ext["zip"]) as z:
        z.extractall(share / ext["uuid"])
    subprocess.run(["glib-compile-schemas", str(share / ext["uuid"] / "schemas")], check=True)
import shutil
shutil.copytree(root / "usr/share/icons", work / "share/icons")
own = share / wl.PENGUIN
shutil.copytree(vendor / wl.PENGUIN, own)
subprocess.run(["glib-compile-schemas", str(own / "schemas")], check=True)
# Point the absolute /usr/share paths at the temp copies.
for rel, name in ((f"etc/dconf/db/local.d/{wl.DCONF_NAME}", "local"), (f"etc/dconf/db/gdm.d/{wl.GDM_NAME}", "gdm")):
    text = (root / rel).read_text().replace(wl.ASSETS, str(root) + wl.ASSETS).replace(wl.START_ICON, str(root) + wl.START_ICON)
    src = work / f"{name}.d"
    src.mkdir()
    if name == "local":  # what ubuntu-desktop.sh already puts on the image
        from ubuntu_desktop import session_defaults
        (src / "01-nextlink-dock").write_text(session_defaults())
    (src / wl.DCONF_NAME).write_text(text)
    subprocess.run(["dconf", "compile", str(work / name), str(src)], check=True)
    (work / f"profile-{name}").write_text(f"user-db:user\nfile-db:{work / name}\n")
PY

# A test-only extension that saves screenshots, opens the Start menu, then quits.
shot="$work/share/gnome-shell/extensions/preview-shot@nextlink"
mkdir -p "$shot"
cat > "$shot/metadata.json" << 'EOF'
{"uuid": "preview-shot@nextlink", "name": "preview", "description": "test only",
 "shell-version": ["50"], "session-modes": ["user", "gdm"]}
EOF
cat > "$shot/extension.js" << 'EOF'
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

const wait = ms => new Promise(r => GLib.timeout_add(GLib.PRIORITY_DEFAULT, ms, () => { r(); return GLib.SOURCE_REMOVE; }));
async function save(name) {
    const file = Gio.File.new_for_path(`${GLib.getenv('PREVIEW_OUT')}/${name}.png`);
    const stream = file.replace(null, false, Gio.FileCreateFlags.NONE, null);
    await new Shell.Screenshot().screenshot(false, stream);
    stream.close(null);
}
function findStart(actor) {
    if (actor.has_style_class_name?.('arcmenu-menu-button')) {
        for (let a = actor; a; a = a.get_parent())
            if (typeof a.toggleMenu === 'function') return a;
    }
    for (const child of actor.get_children()) {
        const hit = findStart(child);
        if (hit) return hit;
    }
    return null;
}
export default class Preview {
    enable() {
        (async () => {
            await wait(7000);
            const mode = Main.sessionMode.currentMode;
            if (mode === 'gdm') {
                await save('login-screen');
            } else {
                Main.overview.hide();
                await wait(1500);
                await save('desktop');
                const start = findStart(global.stage);
                if (start) { start.toggleMenu(); await wait(2500); await save('start-menu'); start.toggleMenu(); }
                else console.log('PREVIEW: no Start button found');
                const penguin = Main.extensionManager.lookup('nextlink-penguin@nextlink');
                if (penguin?.stateObj) {
                    await wait(800);
                    penguin.stateObj.walk();
                    await wait(2000); await save('penguin-walk');
                    await wait(3000); await save('penguin-wave');
                } else console.log('PREVIEW: penguin extension not running');
            }
            GLib.file_set_contents(`${GLib.getenv('PREVIEW_OUT')}/${mode}.done`, 'ok');
        })().catch(e => console.log(`PREVIEW: ${e}`));
    }
    disable() {}
}
EOF

run_shell() {  # $1 mode, $2 dconf profile, $3 extra enabled extensions
  local mode="$1" profile="$2" home="$work/home-$1"
  mkdir -p "$home/Desktop" "$work/run-$1"
  chmod 700 "$work/run-$1"
  env -i PATH="$PATH" HOME="$home" XDG_RUNTIME_DIR="$work/run-$mode" \
    XDG_DATA_DIRS="$work/share:/usr/local/share:/usr/share" XDG_CURRENT_DESKTOP="ubuntu:GNOME" \
    PREVIEW_SIZE="$size" DCONF_PROFILE="$profile" PREVIEW_OUT="$out" LANG="${LANG:-en_US.UTF-8}" \
    dbus-run-session -- bash -c '
      gsettings set org.gnome.shell enabled-extensions "$(gsettings get org.gnome.shell enabled-extensions | sed "s/]$/, '"'"'preview-shot@nextlink'"'"']/; s/@as \[, /[/")"
      gsettings set org.gnome.shell disable-extension-version-validation false
      timeout 80 gnome-shell --headless --wayland --no-x11 --virtual-monitor "$PREVIEW_SIZE" --mode='"$mode"' >"'"$work"'/shell-'"$mode"'.log" 2>&1 &
      pid=$!
      for _ in $(seq 1 75); do [ -f "$PREVIEW_OUT/'"$([ "$mode" = gdm ] && echo gdm || echo ubuntu)"'.done" ] && break; sleep 1; done
      kill $pid 2>/dev/null; wait $pid 2>/dev/null || true' || true
  if [ ! -f "$out/$mode.done" ]; then
    echo "GNOME preview failed in $mode mode" >&2
    if [ -f "$work/shell-$mode.log" ]; then tail -30 "$work/shell-$mode.log" >&2; fi
    return 1
  fi
  grep -E "PREVIEW|JS ERROR|Extension .*(error|Error)" "$work/shell-$mode.log" | head -20 || true
}

rm -f "$out"/*.done
run_shell ubuntu "$work/profile-local"
run_shell gdm "$work/profile-gdm"
ls -la "$out"
