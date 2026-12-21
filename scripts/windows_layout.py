#!/usr/bin/env python3
"""Windows-style layout for the Ubuntu 26.04 image (prototype).

Bottom taskbar (Dash to Panel) with a left-aligned Start menu (ArcMenu "windows" layout),
Wi-Fi/sound/battery and the clock at the bottom right, our own wallpaper on the
desktop, the lock screen (GNOME blurs the desktop background) and the login screen.

What this never touches, so Entra sign-in (authd) keeps working:
- PAM, nsswitch, authd and broker config, sshd, sudoers, polkit, GDM's own config.
- The login and lock screens run no extension of ours: user_session_only() refuses
  any extension that asks for the gdm or unlock-dialog session mode.
- The login screen gets a background and logo only through Ubuntu's supported
  com.ubuntu.login-screen and org.gnome.login-screen keys. No patched gresource.
snapshot()/compare() prove the guarded files are byte-for-byte unchanged.

Everything here is a pure function so test-windows-layout.py can check it without root.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ubuntu_desktop import BROWSER, FILES, ONEDRIVE, OUTLOOK, TEAMS  # noqa: E402
import desktop_art as art  # noqa: E402
from desktop_art import start_icon_svg, wallpaper_svg  # noqa: E402,F401

GNOME_SHELL = "50"
EXTENSIONS = [
    {"uuid": "dash-to-panel@jderose9.github.com", "version": 74,
     "zip": "dash-to-panel@jderose9.github.com.v74.shell-extension.zip",
     "sha256": "8989c892f9795948e4490f47dc092218e42d771a6fec3dd44431cb48700ac2e5",
     "source": "https://extensions.gnome.org/extension/1160/dash-to-panel/", "license": "GPL-2.0"},
    {"uuid": "arcmenu@arcmenu.com", "version": 74,
     "zip": "arcmenu@arcmenu.com.v74.shell-extension.zip",
     "sha256": "ef414c90dcb5f2b0c6ccb5f8e59fd9963c584789d3d8d26740ddb731100c4b40",
     "source": "https://extensions.gnome.org/extension/3628/arcmenu/", "license": "GPL-2.0"},
]
# ArcMenu needs the menu library; Inter is the interface font.
APT_PACKAGES = ["libgnome-menu-3-0", "gir1.2-gmenu-3.0", "fonts-inter"]
UBUNTU_DOCK = "ubuntu-dock@ubuntu.com"  # part of gnome-shell-ubuntu-extensions: disable, never remove

ASSETS = "/usr/share/backgrounds/nextlink"
WALLPAPER_LIGHT = f"{ASSETS}/nextlink-light.svg"
WALLPAPER_DARK = f"{ASSETS}/nextlink-dark.svg"
LOGIN_BACKGROUND = f"{ASSETS}/nextlink-login.svg"
START_ICON = "/usr/share/icons/hicolor/scalable/apps/nextlink-start.svg"
LOGIN_LOGO = f"{ASSETS}/nextlink-login-logo.svg"

# Our own extension: Ctrl+Alt+Shift+P sends a penguin across the screen. Source is in
# imaging/extensions/<uuid>/ (reviewed in the repo), frames included.
PENGUIN = "nextlink-penguin@nextlink"
PENGUIN_SHORTCUT = "<Control><Alt><Shift>p"
# Windows shortcuts GNOME lacks: Ctrl+Shift+Esc Task Manager (Resources), Win+R Run,
# Win+I Settings, Win+A Quick Settings, Win+N notifications. Terminal: Ctrl+V pastes,
# Ctrl+C still stops a command (copy stays Ctrl+Shift+C). Win+V stays notifications:
# no clipboard history on purpose.
TASK_MANAGER_KEY = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/nextlink-task-manager/"
# Six 512x512 poses cut from NextDesk-4K/Handoff/animation/penguin.png (3x2 sheet).
PENGUIN_FRAMES = ("walk-1", "walk-2", "walk-3", "front", "wave", "blink")
PENGUIN_IMPORTS = {"gi://Clutter", "gi://Gio", "gi://GLib", "gi://Meta", "gi://Shell", "gi://St",
                   "resource:///org/gnome/shell/ui/main.js",
                   "resource:///org/gnome/shell/extensions/extension.js"}

DCONF_NAME = "10-nextlink-windows-layout"  # sorts after 01-nextlink-dock, so its theme wins
GDM_NAME = "10-nextlink-login-look"
STATE = "/var/lib/nextlink-windows-layout/installed.json"

# Login, lock, sudo, polkit and SSH depend on these. The installer refuses to finish
# if any of them differs from the snapshot it took before it started.
GUARDED = [
    "etc/pam.d", "etc/nsswitch.conf", "etc/gdm3", "etc/authd",
    "var/snap/authd-msentraid/current/broker.conf",
    "etc/ssh/sshd_config", "etc/ssh/sshd_config.d", "etc/polkit-1",
    "etc/sudoers", "etc/sudoers.d", "etc/X11/default-display-manager",
    "etc/dconf/profile",  # not gdm.d/01-entra-login: GDM PostLogin rewrites its banner
]

PINNED = [BROWSER, TEAMS, OUTLOOK, ONEDRIVE, FILES,
          "org.gnome.Ptyxis.desktop", "remmina.desktop", "org.gnome.Settings.desktop"]


def user_session_only(metadata: dict) -> bool:
    """True when an extension only runs in the normal desktop (the default is ['user'])."""
    return set(metadata.get("session-modes") or ["user"]) == {"user"}


def _element_positions() -> list[dict]:
    # Order is the order on screen. Left group: Start button (leftBox, where ArcMenu
    # puts it) then the app icons. Bottom right: tray, Wi-Fi/sound/battery, clock, peek.
    return [
        {"element": "showAppsButton", "visible": False, "position": "stackedTL"},
        {"element": "activitiesButton", "visible": False, "position": "stackedTL"},
        {"element": "leftBox", "visible": True, "position": "stackedTL"},
        {"element": "taskbar", "visible": True, "position": "stackedTL"},
        {"element": "centerBox", "visible": True, "position": "stackedBR"},
        {"element": "rightBox", "visible": True, "position": "stackedBR"},
        {"element": "systemMenu", "visible": True, "position": "stackedBR"},
        {"element": "dateMenu", "visible": True, "position": "stackedBR"},
        {"element": "desktopButton", "visible": True, "position": "stackedBR"},
    ]


def _per_monitor(value) -> str:
    # Dash to Panel keys these by monitor index and converts them to monitor ids itself.
    return json.dumps({str(i): value for i in range(4)}, separators=(",", ":"))


def user_defaults() -> str:
    pinned = ", ".join(f"{{'id': '{app}'}}" for app in PINNED)
    dtp_version = EXTENSIONS[0]["version"]  # matches the pinned build: no "has been updated" pop-up
    return f"""[org/gnome/shell]
enabled-extensions=['dash-to-panel@jderose9.github.com', 'arcmenu@arcmenu.com', '{PENGUIN}']
disabled-extensions=['{UBUNTU_DOCK}']

[org/gnome/shell/extensions/dash-to-panel]
panel-positions='{_per_monitor("BOTTOM")}'
panel-sizes='{_per_monitor(48)}'
panel-element-positions='{_per_monitor(_element_positions())}'
panel-element-positions-monitors-sync=true
stockgs-keep-top-panel=false
show-activities-button=false
appicon-margin=4
appicon-padding=6
dot-style-focused='DASHES'
dot-style-unfocused='DOTS'
dot-position='BOTTOM'
dot-size=3
dot-color-override=true
dot-color-1='#5B95F5'
dot-color-unfocused-different=true
dot-color-unfocused-1='#A3A9B3'
focus-highlight=true
focus-highlight-color='#FFFFFF'
focus-highlight-opacity=10
highlight-appicon-hover=true
highlight-appicon-hover-background-color='rgba(255,255,255,0.10)'
highlight-appicon-hover-border-radius=6
trans-use-custom-bg=true
trans-bg-color='#16181D'
trans-use-custom-opacity=true
trans-panel-opacity=0.88
global-border-radius=0
show-window-previews=true
show-tooltip=true
isolate-workspaces=false
group-apps=true
showdesktop-button-width=6
tray-padding=0
status-icon-padding=2
hide-overview-on-startup=true
extension-version={dtp_version}

[org/gnome/shell/extensions/arcmenu]
menu-layout='windows'
position-in-panel='Left'
menu-button-appearance='Icon'
menu-button-icon='{START_ICON}'
menu-button-icon-size=30
arcmenu-hotkey=['Super_L']
arcmenu-hotkey-overlay-key-enabled=true
pinned-apps=[{pinned}]
windows-show-frequent-apps=true
windows-show-pinned-apps=true
search-provider-recent-files=true
update-notifier-project-version=999

[org/gnome/shell/extensions/nextlink-penguin]
walk-shortcut=['{PENGUIN_SHORTCUT}']

[org/gnome/shell/extensions/ding]
show-home=false
show-trash=true
start-corner='top-left'

[org/gnome/shell/extensions/tiling-assistant]
enable-tiling-popup=true

[org/gnome/desktop/interface]
accent-color='blue'
gtk-theme='Yaru-blue-dark'
icon-theme='Nextlink-Blue'
font-name='Inter 10.5'
document-font-name='Inter 11'
enable-hot-corners=false

[org/gnome/desktop/wm/preferences]
button-layout=':minimize,maximize,close'

[org/gnome/settings-daemon/plugins/media-keys]
home=['<Super>e']
control-center=['<Super>i']
custom-keybindings=['{TASK_MANAGER_KEY}']

[{TASK_MANAGER_KEY.strip("/")}]
name='Task Manager'
command='resources'
binding='<Control><Shift>Escape'

[org/gnome/shell/keybindings]
toggle-quick-settings=['<Super>a', '<Super>s']
toggle-application-view=@as []
toggle-message-tray=['<Super>n', '<Super>v', '<Super>m']
focus-active-notification=@as []

[org/gnome/desktop/wm/keybindings]
panel-run-dialog=['<Super>r', '<Alt>F2']

[org/gnome/Ptyxis/Shortcuts]
paste-clipboard='<ctrl>v'

[org/gnome/desktop/background]
picture-uri='file://{WALLPAPER_LIGHT}'
picture-uri-dark='file://{WALLPAPER_DARK}'
picture-options='zoom'
"""


def locks() -> str:
    # Only what keeps navigation working. Wallpaper, theme and pins stay the person's.
    return "/org/gnome/shell/enabled-extensions\n"


def gdm_defaults() -> str:
    return f"""[com/ubuntu/login-screen]
background-picture-uri='file://{LOGIN_BACKGROUND}'
background-size='cover'

[org/gnome/login-screen]
logo='{LOGIN_LOGO}'
"""


def apt_removals(simulation: str) -> list[str]:
    """Packages `apt-get -s install` would remove. Any at all means stop."""
    return [line.split()[1] for line in simulation.splitlines() if line.startswith("Remv ")]


def _entry(path: Path) -> dict:
    st = os.lstat(path)
    entry = {"mode": stat.S_IMODE(st.st_mode), "uid": st.st_uid, "gid": st.st_gid}
    if stat.S_ISLNK(st.st_mode):
        return {"type": "link", "target": os.readlink(path), **entry}
    if stat.S_ISDIR(st.st_mode):
        return {"type": "dir", **entry}
    return {"type": "file", "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), **entry}


def snapshot(root, paths=GUARDED) -> dict:
    """Type, owner, mode and content hash of every guarded path and everything under it."""
    root = Path(root)
    out = {}
    for rel in paths:
        top = root / rel
        if not os.path.lexists(top):
            out[rel] = {"type": "absent"}
            continue
        out[rel] = _entry(top)
        if top.is_dir() and not top.is_symlink():
            for dirpath, dirnames, filenames in os.walk(top):
                for name in sorted(dirnames + filenames):
                    p = Path(dirpath) / name
                    out[str(p.relative_to(root))] = _entry(p)
    return out


def compare(before: dict, after: dict) -> list[str]:
    problems = []
    for key in sorted(set(before) | set(after)):
        if key not in after:
            problems.append(f"removed: {key}")
        elif key not in before:
            problems.append(f"added: {key}")
        elif before[key] != after[key]:
            problems.append(f"changed: {key}")
    return problems


def own_extension_problems(folder) -> list[str]:
    """What is wrong with our own extension source: modes, imports, risky calls."""
    import re
    folder = Path(folder)
    problems = []
    meta = json.loads((folder / "metadata.json").read_text())
    if not user_session_only(meta):
        problems.append("runs outside the user session")
    if GNOME_SHELL not in meta.get("shell-version", []):
        problems.append(f"not marked for GNOME {GNOME_SHELL}")
    for js in folder.glob("*.js"):
        text = js.read_text()
        for imp in re.findall(r"from '([^']+)'", text):
            if imp not in PENGUIN_IMPORTS:
                problems.append(f"{js.name} imports {imp}")
        for risky in ("Gio.Subprocess", "spawn", "Soup", "replace_contents", "set_contents", "eval(", "Function("):
            if risky in text:
                problems.append(f"{js.name} uses {risky}")
    return problems


def write_files(root, vendor: Path) -> list[str]:
    """Write every file the layout owns under root. Returns their paths for rollback."""
    root = Path(root)
    owned = []

    def put(rel: str, text: str, mode: int = 0o644) -> None:
        p = root / rel.lstrip("/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        p.chmod(mode)
        owned.append("/" + rel.lstrip("/"))

    put(WALLPAPER_LIGHT, wallpaper_svg(dark=False))
    put(WALLPAPER_DARK, wallpaper_svg(dark=True))
    put(START_ICON, start_icon_svg())
    theme = "/usr/share/icons/Nextlink-Blue"
    put(f"{theme}/index.theme", """[Icon Theme]
Name=Nextlink Blue
Inherits=Yaru-blue,Yaru,Adwaita,hicolor
Directories=scalable/apps,scalable/places

[scalable/apps]
Size=48
Type=Scalable
MinSize=16
MaxSize=512
Context=Applications

[scalable/places]
Size=48
Type=Scalable
MinSize=16
MaxSize=512
Context=Places
""")
    put(f"{theme}/scalable/apps/org.gnome.Nautilus.svg", art.folder_svg())
    put(f"{theme}/scalable/places/folder.svg", art.folder_svg())
    put(LOGIN_LOGO, art.login_logo_svg())
    put(LOGIN_BACKGROUND, art.wallpaper_svg(dark=True, branded=False))
    put(f"etc/dconf/db/local.d/{DCONF_NAME}", user_defaults())
    put(f"etc/dconf/db/local.d/locks/{DCONF_NAME}", locks())
    put(f"etc/dconf/db/gdm.d/{GDM_NAME}", gdm_defaults())
    return owned


def owned_paths() -> list[str]:
    """Every path the layout owns, derived from this code (never from a state file).

    Rollback deletes only these, so a damaged or edited state file cannot make it delete
    anything else."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        files = write_files(tmp, Path(tmp))
    dirs = [f"/usr/share/gnome-shell/extensions/{e['uuid']}" for e in EXTENSIONS]
    dirs.append(f"/usr/share/gnome-shell/extensions/{PENGUIN}")
    return files + dirs


def owned_overlaps_guarded() -> list[str]:
    """Owned paths that sit inside a guarded sign-in path. Must always be empty."""
    guarded = ["/" + g.rstrip("/") for g in GUARDED]
    return [p for p in owned_paths() if any(p == g or p.startswith(g + "/") for g in guarded)]


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "snapshot":
        print(json.dumps(snapshot(sys.argv[2] if len(sys.argv) > 2 else "/"), sort_keys=True))
    elif cmd == "compare":
        before = json.loads(Path(sys.argv[2]).read_text())
        bad = compare(before, snapshot(sys.argv[3] if len(sys.argv) > 3 else "/"))
        for line in bad:
            print(f"GUARD {line}")
        sys.exit(1 if bad else 0)
    elif cmd == "apt-removals":
        bad = apt_removals(sys.stdin.read())
        print(" ".join(bad))
        sys.exit(1 if bad else 0)
    elif cmd == "write":
        print(json.dumps(write_files(sys.argv[2], Path(sys.argv[3]))))
    elif cmd == "owned":
        print("\n".join(owned_paths()))
    elif cmd == "owned-safe":
        bad = owned_overlaps_guarded()
        for line in bad:
            print(f"GUARD owned path inside a sign-in path: {line}")
        sys.exit(1 if bad else 0)
    elif cmd == "extensions":
        for ext in EXTENSIONS:
            print(ext["uuid"], ext["zip"], ext["sha256"])
    elif cmd == "own-extensions":
        print(PENGUIN)
    elif cmd == "check-own":
        bad = own_extension_problems(sys.argv[2])
        for line in bad:
            print(line)
        sys.exit(1 if bad else 0)
    elif cmd == "packages":
        print(" ".join(APT_PACKAGES))
    elif cmd == "user-only":
        sys.exit(0 if user_session_only(json.loads(Path(sys.argv[2]).read_text())) else 1)
    else:
        sys.exit("usage: windows_layout.py snapshot|compare|apt-removals|write|extensions|packages|user-only")
