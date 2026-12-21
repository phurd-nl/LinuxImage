#!/usr/bin/env python3
"""Windows-style layout for the Ubuntu 26.04 image (prototype).

Bottom taskbar (Dash to Panel) with a centred Start menu (ArcMenu "11" layout),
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
from ubuntu_desktop import CHROME, FILES, ONEDRIVE, OUTLOOK, TEAMS  # noqa: E402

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
LOGIN_BACKGROUND = WALLPAPER_DARK
START_ICON = "/usr/share/icons/hicolor/scalable/apps/nextlink-start.svg"
LOGIN_LOGO = START_ICON  # ponytail: placeholder until marketing supplies a real logo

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

PINNED = [CHROME, TEAMS, OUTLOOK, ONEDRIVE, FILES,
          "org.gnome.Ptyxis.desktop", "remmina.desktop", "org.gnome.Settings.desktop"]


def user_session_only(metadata: dict) -> bool:
    """True when an extension only runs in the normal desktop (the default is ['user'])."""
    return set(metadata.get("session-modes") or ["user"]) == {"user"}


def _element_positions() -> list[dict]:
    # Order is the order on screen. Centred group: Start button (leftBox, where ArcMenu
    # puts it) then the app icons. Bottom right: tray, Wi-Fi/sound/battery, clock, peek.
    return [
        {"element": "showAppsButton", "visible": False, "position": "stackedTL"},
        {"element": "activitiesButton", "visible": False, "position": "stackedTL"},
        {"element": "leftBox", "visible": True, "position": "centerMonitor"},
        {"element": "taskbar", "visible": True, "position": "centerMonitor"},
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
enabled-extensions=['dash-to-panel@jderose9.github.com', 'arcmenu@arcmenu.com']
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
dot-style-focused='METRO'
dot-style-unfocused='DOTS'
dot-position='BOTTOM'
trans-use-custom-opacity=true
trans-panel-opacity=0.85
global-border-radius=0
show-window-previews=true
show-tooltip=true
isolate-workspaces=false
group-apps=true
showdesktop-button-width=6
hide-overview-on-startup=true
extension-version={dtp_version}

[org/gnome/shell/extensions/arcmenu]
menu-layout='11'
position-in-panel='Left'
menu-button-appearance='Icon'
menu-button-icon='{START_ICON}'
menu-button-icon-size=26
arcmenu-hotkey=['Super_L']
arcmenu-hotkey-overlay-key-enabled=true
pinned-apps=[{pinned}]
eleven-show-frequent-apps=true
search-provider-recent-files=true
update-notifier-project-version=999

[org/gnome/desktop/interface]
accent-color='blue'
gtk-theme='Yaru-blue-dark'
icon-theme='Yaru-blue'
font-name='Inter 10.5'
document-font-name='Inter 11'
enable-hot-corners=false

[org/gnome/desktop/wm/preferences]
button-layout=':minimize,maximize,close'

[org/gnome/settings-daemon/plugins/media-keys]
home=['<Super>e']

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


def wallpaper_svg(dark: bool) -> str:
    """Our own abstract wallpaper: soft ribbons of light on deep blue. CC0, made here."""
    bg = ("#06142e", "#0b2a5c", "#123f8a") if dark else ("#cfe0f7", "#9cc0ef", "#5f97e3")
    ribbons = (("#3b82f6", "#22d3ee"), ("#6366f1", "#3b82f6"), ("#0ea5e9", "#a5b4fc"))
    paths = [
        "M -200 1400 C 600 900, 1200 1500, 2000 700 S 3400 200, 4100 600 L 4100 2400 L -200 2400 Z",
        "M -200 1650 C 700 1150, 1500 1750, 2300 1000 S 3500 700, 4100 1100 L 4100 2400 L -200 2400 Z",
        "M -200 1900 C 900 1500, 1700 2000, 2600 1400 S 3600 1250, 4100 1500 L 4100 2400 L -200 2400 Z",
    ]
    grads = "".join(
        f'<linearGradient id="r{i}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{a}" stop-opacity="{0.85 if dark else 0.7}"/>'
        f'<stop offset="1" stop-color="{b}" stop-opacity="{0.25 if dark else 0.35}"/></linearGradient>'
        for i, (a, b) in enumerate(ribbons))
    shapes = "".join(f'<path d="{d}" fill="url(#r{i})" filter="url(#soft)"/>' for i, d in enumerate(paths))
    glow = "#60a5fa" if dark else "#ffffff"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 3840 2160">'
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{bg[0]}"/><stop offset="0.55" stop-color="{bg[1]}"/>'
        f'<stop offset="1" stop-color="{bg[2]}"/></linearGradient>'
        f'<radialGradient id="glow" cx="0.68" cy="0.38" r="0.55">'
        f'<stop offset="0" stop-color="{glow}" stop-opacity="0.45"/>'
        f'<stop offset="1" stop-color="{glow}" stop-opacity="0"/></radialGradient>'
        f'{grads}<filter id="soft" x="-10%" y="-10%" width="120%" height="120%">'
        '<feGaussianBlur stdDeviation="18"/></filter></defs>'
        '<rect width="3840" height="2160" fill="url(#bg)"/>'
        '<rect width="3840" height="2160" fill="url(#glow)"/>'
        f'{shapes}</svg>\n'
    )


def start_icon_svg() -> str:
    """Start button: a blue tile with a light spark. Familiar place, not a copied logo."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
        '<defs><linearGradient id="t" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#38bdf8"/><stop offset="1" stop-color="#2563eb"/></linearGradient></defs>'
        '<rect x="4" y="4" width="56" height="56" rx="14" fill="url(#t)"/>'
        '<path d="M32 13 C34 26 38 30 51 32 C38 34 34 38 32 51 C30 38 26 34 13 32 C26 30 30 26 32 13 Z" fill="#ffffff"/>'
        '</svg>\n'
    )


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
    put(f"etc/dconf/db/local.d/{DCONF_NAME}", user_defaults())
    put(f"etc/dconf/db/local.d/locks/{DCONF_NAME}", locks())
    put(f"etc/dconf/db/gdm.d/{GDM_NAME}", gdm_defaults())
    return owned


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
    elif cmd == "extensions":
        for ext in EXTENSIONS:
            print(ext["uuid"], ext["zip"], ext["sha256"])
    elif cmd == "packages":
        print(" ".join(APT_PACKAGES))
    elif cmd == "user-only":
        sys.exit(0 if user_session_only(json.loads(Path(sys.argv[2]).read_text())) else 1)
    else:
        sys.exit("usage: windows_layout.py snapshot|compare|apt-removals|write|extensions|packages|user-only")
