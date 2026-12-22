#!/usr/bin/env python3
"""Work desktop for the Ubuntu image: bottom dock, Chromium, Teams, Outlook, OneDrive.

The files are written for the system, so every account gets the same dock.
Teams and Outlook are Chromium app windows (Chromium is a first-boot snap). OneDrive is the
distro sync client, limited to Desktop, Documents, Pictures, and Videos.
"""
from __future__ import annotations

TEAMS_URL = "https://teams.microsoft.com"
OUTLOOK_URL = "https://outlook.office.com"
BROWSER = "chromium_chromium.desktop"  # the snap's launcher
BROWSER_BIN = "/snap/bin/chromium"
BROWSER_POLICY = "/etc/chromium-browser/policies/managed/nextlink.json"  # read by the snap
TEAMS = "teams-pwa.desktop"
OUTLOOK = "outlook-pwa.desktop"
FILES = "org.gnome.Nautilus.desktop"
TEAMS_ICON = "/usr/share/icons/hicolor/256x256/apps/teams-pwa.png"
OUTLOOK_ICON = "/usr/share/icons/hicolor/256x256/apps/outlook-pwa.png"
BROWSER_FLAGS = "--no-first-run --no-default-browser-check"
# Ubuntu Onedrive app. Public client. No secret.
ONEDRIVE_CLIENT_ID = "ab87c385-2754-4f2e-980b-2384d0fdc9d1"
ONEDRIVE_TENANT_ID = "143673a5-ff46-4d23-8255-b4ef07861814"
ONEDRIVE_FOLDERS = ("Desktop", "Documents", "Pictures", "Videos")


ONEDRIVE = "nextlink-onedrive.desktop"


def dock_defaults() -> str:
    pins = ", ".join(f"'{name}'" for name in (BROWSER, TEAMS, OUTLOOK, ONEDRIVE, FILES))
    return (
        "[org/gnome/shell]\n"
        f"favorite-apps=[{pins}]\n"
        "\n"
        "[org/gnome/shell/extensions/dash-to-dock]\n"
        "dock-position='BOTTOM'\n"
        "extend-height=false\n"
        "dock-fixed=true\n"
        "dash-max-icon-size=48\n"
        "show-apps-at-top=false\n"
        "intellihide=false\n"
    )


def session_defaults() -> str:
    """Dock plus the answers GNOME would have asked on a new laptop."""
    return (
        dock_defaults()
        + "\n"
        + "[org/gnome/desktop/privacy]\n"
        + "report-technical-problems=false\n"
        + "send-software-usage-stats=false\n"
        + "\n"
        + "[org/gnome/system/location]\n"
        + "enabled=false\n"
        + "\n"
        + "[org/gnome/desktop/interface]\n"
        + "color-scheme='prefer-dark'\n"
        + "gtk-theme='Yaru-dark'\n"
    )


def chrome_app_id(url: str, profile: str = "Default") -> str:
    """The name Chrome gives an --app window on Wayland: chrome-<host>_<path, / as _>-<profile>.

    Chrome ignores --class on Wayland, so the launcher's StartupWMClass must be this,
    or GNOME cannot match the window and shows a grey cog instead of the app icon.
    """
    from urllib.parse import urlsplit
    parts = urlsplit(url)
    path = (parts.path or "/").replace("/", "_")
    return f"chrome-{parts.hostname}_{path}-{profile}"


def desktop_file(name: str, url: str, wm_class: str, icon: str) -> str:
    return (
        "[Desktop Entry]\n"
        f"Name={name}\n"
        "Comment=Work app\n"
        f"Exec={BROWSER_BIN} {BROWSER_FLAGS} --app={url} --class={wm_class}\n"
        "Terminal=false\n"
        "Type=Application\n"
        f"Icon={icon}\n"
        f"StartupWMClass={chrome_app_id(url)}\n"
        "Categories=Network;\n"
    )



def browser_managed_policy() -> str:
    """Chromium enterprise policy (same names as Chrome's)."""
    import json
    return json.dumps({
        "DefaultBrowserSettingEnabled": False,
        "PromotionalTabsEnabled": False,
        "MetricsReportingEnabled": False,
        "SuppressUnsupportedOSWarning": True,
        # Enhanced Safe Browsing, dangerous downloads blocked, no guest profiles.
        # Extensions stay allowed until there is a company allow list.
        # DNS-over-HTTPS stays off so lookups stay on the corporate resolver.
        "SafeBrowsingProtectionLevel": 2,
        "DownloadRestrictions": 1,
        "BrowserGuestModeEnabled": False,
        "PasswordLeakDetectionEnabled": True,
        "HttpsOnlyMode": "force_enabled",
        "DnsOverHttpsMode": "off",
        "BlockThirdPartyCookies": True,
        "AutofillCreditCardEnabled": False,
        "PaymentMethodQueryEnabled": False,
        "DefaultPopupsSetting": 2,
        # Chat pop-out is a same-origin Teams window. Every other site stays blocked.
        "PopupsAllowedForUrls": [
            "https://teams.microsoft.com",
            "https://teams.cloud.microsoft",
        ],
        "ExtensionSettings": {
            "nokedjcplkcafdidlfiammnidjfminda": {
                "installation_mode": "force_installed",
                "toolbar_pin": "force_pinned",
                "update_url": "file:///var/snap/chromium/common/nextlink-extensions/updates.xml",
            }
        },
        "EnableOnlineRevocationChecks": True,
        "SafeBrowsingExtendedReportingEnabled": False,
    }, indent=2) + "\n"


def default_browser_mimeapps(existing: str = "") -> str:
    """/etc/xdg/mimeapps.list with Chromium as the default for web links, keeping other lines."""
    wanted = {kind: BROWSER for kind in (
        "x-scheme-handler/http", "x-scheme-handler/https", "text/html", "application/xhtml+xml")}
    lines, section, done = [], None, set()
    for line in existing.splitlines():
        if line.startswith("["):
            if section == "[Default Applications]":
                lines += [f"{k}={v}" for k, v in wanted.items() if k not in done]
                done.update(wanted)
            section = line.strip()
        elif section == "[Default Applications]" and line.split("=", 1)[0] in wanted:
            key = line.split("=", 1)[0]
            line = f"{key}={wanted[key]}"
            done.add(key)
        lines.append(line)
    if section == "[Default Applications]":
        lines += [f"{k}={v}" for k, v in wanted.items() if k not in done]
    elif "[Default Applications]" not in lines:
        lines += ["[Default Applications]"] + [f"{k}={v}" for k, v in wanted.items()]
    return "\n".join(lines).lstrip("\n") + "\n"


def firefox_policy() -> str:
    """Enterprise policy for the Firefox snap (/etc/firefox/policies/policies.json), review M4."""
    import json
    return json.dumps({"policies": {
        "DisableTelemetry": True,
        "DisableFirefoxStudies": True,
        "DisablePocket": True,
        "DontCheckDefaultBrowser": True,
        "Permissions": {"Camera": {"BlockNewRequests": False}, "Microphone": {"BlockNewRequests": False}},
        # HTTPS-only is on, with per-site exceptions. Camera and mic stay allowed here;
        # the snap plugs stay disconnected, which is the stronger control.
        "HTTPSOnlyMode": "enabled",
        "SSLVersionMin": "tls1.2",
        "DNSOverHTTPS": {"Enabled": False, "Locked": True},
        "EnableTrackingProtection": {
            "Value": True,
            "Locked": True,
            "Cryptomining": True,
            "Fingerprinting": True,
            "EmailTracking": True,
        },
        "PopupBlocking": {"Default": True, "Locked": True},
    }}, indent=2) + "\n"


def skip_new_laptop_questions(root) -> None:
    """Stop GNOME Initial Setup. The image already has language, keyboard, and privacy."""
    import os
    import pwd
    from pathlib import Path

    root = Path(root)
    skel = root / "etc/skel/.config"
    skel.mkdir(parents=True, exist_ok=True)
    (skel / "gnome-initial-setup-done").write_text("")

    unit_dir = root / "etc/systemd/user"
    unit_dir.mkdir(parents=True, exist_ok=True)
    # upgrade-login is 26.04's "Welcome to Ubuntu" tour; it runs because the done file exists.
    for unit in ("gnome-initial-setup-first-login.service", "gnome-initial-setup.service",
                 "gnome-initial-setup-upgrade-login.service"):
        link = unit_dir / unit
        if link.is_symlink() or link.exists():
            link.unlink()
        link.symlink_to("/dev/null")

    auto = root / "etc/xdg/autostart"
    auto.mkdir(parents=True, exist_ok=True)
    (auto / "gnome-initial-setup-first-login.desktop").write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Initial Setup\n"
        "Hidden=true\n"
        "X-GNOME-Autostart-enabled=false\n"
    )

    # nextadmin is hidden, so GDM sees no users and launches Initial Setup as the
    # greeter. With the unit masked above, that fails six times and GDM gives up
    # on a blank panel. Tell GDM not to try.
    import re
    gdm = root / "etc/gdm3/custom.conf"
    gdm.parent.mkdir(parents=True, exist_ok=True)
    text = gdm.read_text() if gdm.is_file() else "[daemon]\n"
    if re.search(r"(?m)^InitialSetupEnable=", text):
        text = re.sub(r"(?m)^InitialSetupEnable=.*$", "InitialSetupEnable=false", text)
    elif re.search(r"(?m)^\[daemon\]$", text):
        text = re.sub(r"(?m)^\[daemon\]$", "[daemon]\nInitialSetupEnable=false", text, count=1)
    else:
        text += "\n[daemon]\nInitialSetupEnable=false\n"
    gdm.write_text(text)

    home = root / "home"
    if not home.is_dir():
        return
    for folder in home.iterdir():
        if not folder.is_dir() or folder.name.startswith("."):
            continue
        cfg = folder / ".config"
        created = not cfg.exists()
        cfg.mkdir(parents=True, exist_ok=True)
        stamp = cfg / "gnome-initial-setup-done"
        stamp.write_text("")
        user_auto = cfg / "autostart" / "gnome-initial-setup-first-login.desktop"
        if user_auto.is_file() or user_auto.is_symlink():
            user_auto.unlink()
        if not created:
            continue
        try:
            ent = pwd.getpwnam(folder.name)
        except KeyError:
            continue
        try:
            os.chown(cfg, ent.pw_uid, ent.pw_gid)
            os.chown(stamp, ent.pw_uid, ent.pw_gid)
        except PermissionError:
            pass


LEGAL_NOTICE = ("Authorized use only. This laptop and its data belong to Nextlink Internet. "
                "Activity may be monitored and recorded.")


def login_banner(employee: str) -> str:
    """Sign-in screen text: the legal notice, plus a welcome line while the laptop is new.
    One line, no quotes: it goes into a dconf string and a sed replacement."""
    name = " ".join((employee or "").replace("'", "").split())
    return f"{LEGAL_NOTICE} Welcome {name}." if name else LEGAL_NOTICE


def onedrive_config() -> str:
    # ip_protocol_version and force_http_11: a parallel A and AAAA lookup, plus
    # HTTP/2, makes --monitor retry one Graph call forever
    # ("Could not resolve hostname on handle"). IPv4 and HTTP/1.1 is the
    # client's documented workaround. These laptops reach Microsoft on IPv4.
    return (
        f'application_id = "{ONEDRIVE_CLIENT_ID}"\n'
        f'azure_tenant_id = "{ONEDRIVE_TENANT_ID}"\n'
        'sync_dir = "~/OneDrive"\n'
        'monitor_interval = "300"\n'
        'disable_notifications = "false"\n'
        # Sign-in shows a short code for microsoft.com/devicelogin (work accounts only).
        'use_device_auth = "true"\n'
        'ip_protocol_version = "1"\n'
        'force_http_11 = "true"\n'
        # Setting skip_file replaces the client's defaults, so they are repeated here.
        'skip_file = "~*|.~*|*.tmp|*.swp|*.partial|*.crdownload|*.part"\n'
    )


def onedrive_desktop_file() -> str:
    return (
        "[Desktop Entry]\n"
        "Name=OneDrive\n"
        "Comment=Work files in OneDrive\n"
        "Exec=/usr/local/bin/nextlink-onedrive\n"
        "Terminal=false\n"
        "Type=Application\n"
        "Icon=folder-remote\n"
        "Categories=Network;FileTransfer;\n"
    )


def onedrive_sync_list() -> str:
    return "".join(f"/{name}/\n" for name in ONEDRIVE_FOLDERS)


# The client treats a missing, empty or comment-only sync_list as "download everything".
ONEDRIVE_READY = r"""cfg="$HOME/.config/onedrive"
marker="$cfg/nextlink-setup-complete"
has_filter() { grep -Eqs '^[[:space:]]*[^[:space:]#;]' "$cfg/sync_list"; }
is_ready() { [ -s "$cfg/refresh_token" ] && [ -e "$marker" ] && has_filter; }
"""


def onedrive_connect_script(skel: str = "/etc/skel") -> str:
    return (
        "#!/bin/bash\n"
        "set -u\n"
        + ONEDRIVE_READY
        + f"skel='{skel}/.config/onedrive'\n"
        + r"""url="https://microsoft.com/devicelogin"
title="OneDrive"

fail() {
    zenity --error --no-markup --title="$title" --width=420 --text="$1"
    exit 1
}

open_onedrive() {
    systemctl --user enable --now onedrive.service >/dev/null 2>&1
    exec xdg-open "$HOME/OneDrive"
}

is_ready && open_onedrive
mkdir -p "$cfg"
if [ "${1:-}" != "--setup" ]; then
    # -o keeps the lock out of the browser and zenity, which can outlive this script.
    flock -n -o -E 75 "$cfg/nextlink-setup.lock" "$0" --setup
    status=$?
    if [ "$status" = 75 ]; then
        notify-send -i folder-remote "OneDrive is still being set up" "Your files are being copied." 2>/dev/null
        exit 0
    fi
    exit "$status"
fi

if ! has_filter; then
    [ -e "$cfg/items.sqlite3" ] && fail "OneDrive on this laptop was set up without the four-folder limit. Contact IT."
    cp "$skel/sync_list" "$cfg/sync_list" 2>/dev/null
    has_filter || fail "The OneDrive folder list is missing on this laptop. Contact IT."
fi
if [ ! -f "$cfg/config" ]; then
    cp "$skel/config" "$cfg/config" 2>/dev/null || fail "The OneDrive settings are missing on this laptop. Contact IT."
fi
systemctl --user stop onedrive.service >/dev/null 2>&1

log=$(mktemp)
trap 'rm -f "$log"' EXIT
signed_in=0
[ -s "$cfg/refresh_token" ] && signed_in=1
[ "$signed_in" = 1 ] && notify-send -i folder-remote "OneDrive is downloading" "Your files are being copied." 2>/dev/null
# A bare `onedrive` (2.5.10) signs in and exits without copying files.
onedrive --sync > "$log" 2>&1 &
pid=$!
code=""
note=""
waited=0
while kill -0 "$pid" 2>/dev/null; do
    if [ "$signed_in" = 0 ] && [ -s "$cfg/refresh_token" ]; then
        signed_in=1
        [ -n "$note" ] && kill "$note" 2>/dev/null
        notify-send -i folder-remote "OneDrive is downloading" "Your files are being copied." 2>/dev/null
    elif [ "$signed_in" = 0 ] && [ -z "$code" ]; then
        code=$(sed -n 's/.*Enter the following code when prompted: *\([A-Za-z0-9-]*\).*/\1/p' "$log" | head -n 1)
        if [ -n "$code" ]; then
            printf '%s' "$code" | wl-copy 2>/dev/null
            xdg-open "$url" >/dev/null 2>&1 &
            zenity --info --title="$title" --width=440 --text="Connect OneDrive to your work account.\n\nA browser window opened at $url\nEnter this code (it is already copied):\n\n<span size='xx-large'><b>$code</b></span>\n\nSign in with your work email and approve it on your phone.\nThis window can be closed." &
            note=$!
        elif [ "$waited" -ge 45 ]; then
            kill "$pid" 2>/dev/null
        fi
    fi
    waited=$((waited + 1))
    sleep 1
done
wait "$pid"
status=$?
[ -n "$note" ] && kill "$note" 2>/dev/null

[ -s "$cfg/refresh_token" ] || fail "OneDrive was not connected. Check the internet connection and click the OneDrive icon to try again.\n\n$(tail -n 4 "$log")"
[ "$status" = 0 ] || fail "OneDrive did not finish copying your files. Your folders have not changed. Click the OneDrive icon to try again.\n\n$(tail -n 4 "$log")"
nextlink-onedrive-folders > "$log" 2>&1 \
    || fail "Your folders could not all be moved into OneDrive. No files were lost. Click the OneDrive icon to try again.\n\n$(tail -n 4 "$log")"
touch "$marker" || fail "OneDrive setup could not be saved. Click the OneDrive icon to try again."
notify-send -i folder-remote "OneDrive is connected" "Sign out and back in to finish. Desktop, Documents, Pictures, and Videos are now in OneDrive." 2>/dev/null
open_onedrive
"""
    )


def onedrive_folders_script() -> str:
    """Moves each local folder into ~/OneDrive, then points the desktop at the new place."""
    return (
        "#!/usr/bin/python3\n"
        f"FOLDERS = {ONEDRIVE_FOLDERS!r}\n"
        + r"""
import contextlib
import ctypes
import os
import shutil
import subprocess
import unicodedata
from pathlib import Path

AT_FDCWD = -100
RENAME_NOREPLACE = 1
libc = ctypes.CDLL(None, use_errno=True)


def rename_no_overwrite(source, target):
    if libc.renameat2(AT_FDCWD, os.fsencode(source), AT_FDCWD, os.fsencode(target), RENAME_NOREPLACE):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(source), None, str(target))


def onedrive_key(name):
    # OneDrive treats names that differ only by case as the same name.
    return unicodedata.normalize("NFC", name).casefold()


def is_real_dir(path):
    return path.is_dir() and not path.is_symlink()


def free_name(name, taken, is_dir):
    stem, extension = (name, "") if is_dir else os.path.splitext(name)
    number = 1
    while onedrive_key(name) in taken:
        suffix = " (from this laptop)" if number == 1 else f" (from this laptop {number})"
        name = f"{stem}{suffix}{extension}"
        number += 1
    return name


def move_entry(entry, target):
    is_dir = is_real_dir(entry)
    while True:
        taken = {onedrive_key(p.name): p for p in target.iterdir()}
        twin = taken.get(onedrive_key(entry.name))
        if is_dir and twin and is_real_dir(twin):
            merge(entry, twin)
            entry.rmdir()
            return
        new = target / free_name(entry.name, taken, is_dir)
        with contextlib.suppress(FileExistsError):
            if not is_dir:
                rename_no_overwrite(entry, new)
                return
            new.mkdir()
            merge(entry, new)
            shutil.copystat(entry, new)
            entry.rmdir()
            return


def merge(source, target):
    for entry in sorted(source.iterdir()):
        move_entry(entry, target)


def is_movable(source, onedrive):
    # xdg-user-dir answers $HOME for a folder that is not set.
    return source.is_dir() and not onedrive.is_relative_to(source) and not source.is_relative_to(onedrive)


def main():
    onedrive = Path.home().resolve() / "OneDrive"
    for name in FOLDERS:
        key = name.upper()
        answer = subprocess.run(["xdg-user-dir", key], check=True, capture_output=True, text=True)
        source = Path(answer.stdout.rstrip("\n"))
        target = onedrive / name
        target.mkdir(parents=True, exist_ok=True)
        movable = is_movable(source.resolve(), onedrive.resolve())
        if movable:
            merge(source, target)
        subprocess.run(["xdg-user-dirs-update", "--set", key, str(Path.home() / "OneDrive" / name)], check=True)
        if movable:
            with contextlib.suppress(OSError):
                source.rmdir()


main()
"""
    )


def onedrive_monitor_script() -> str:
    """The Ubuntu package enables onedrive.service for every user, before anyone has signed in."""
    return (
        "#!/bin/bash\n"
        "set -u\n"
        + ONEDRIVE_READY
        + "is_ready || exit 0\n"
        "exec onedrive --monitor\n"
    )


def onedrive_unstick_script() -> str:
    """Restart a monitor that is retrying a dead curl DNS handle.

    The process stays active, so Restart=on-failure never runs. A fetch that is
    still progressing does not print this error. Do not --resync: the local
    database keeps items already saved.
    """
    return r'''#!/bin/bash
# Restart OneDrive when this start is stuck on "Could not resolve hostname on handle".
set -u
systemctl --user is-active --quiet onedrive.service || exit 0
started=$(systemctl --user show -p ActiveEnterTimestamp --value onedrive.service 2>/dev/null || true)
[ -n "$started" ] || exit 0
start_epoch=$(date -d "$started" +%s 2>/dev/null || echo 0)
now=$(date +%s)
# Give a fresh start time to reach Microsoft before treating a lookup as stuck.
[ $((now - start_epoch)) -ge 180 ] || exit 0
log=$(journalctl --user -u onedrive.service --since "$started" --no-pager -o cat 2>/dev/null || true)
printf '%s\n' "$log" | grep -q 'Could not resolve hostname' || exit 0
exec systemctl --user restart onedrive.service
'''


def onedrive_unstick_service() -> str:
    return (
        "[Unit]\n"
        "Description=Restart a stuck OneDrive monitor\n"
        "\n"
        "[Service]\n"
        "Type=oneshot\n"
        "ExecStart=/usr/local/bin/nextlink-onedrive-unstick\n"
    )


def onedrive_unstick_timer() -> str:
    return (
        "[Unit]\n"
        "Description=Check OneDrive for a stuck DNS handle\n"
        "\n"
        "[Timer]\n"
        "OnStartupSec=3min\n"
        "OnUnitActiveSec=5min\n"
        "AccuracySec=30s\n"
        "\n"
        "[Install]\n"
        "WantedBy=timers.target\n"
    )


def onedrive_service_dropin() -> str:
    return (
        "[Service]\n"
        "ExecStart=\n"
        "ExecStart=/usr/local/bin/nextlink-onedrive-monitor\n"
    )


def install_onedrive(root) -> None:
    from pathlib import Path

    root = Path(root)
    units = "etc/systemd/user"
    files = {
        "usr/share/applications/nextlink-onedrive.desktop": onedrive_desktop_file(),
        "etc/skel/.config/onedrive/config": onedrive_config(),
        "etc/skel/.config/onedrive/sync_list": onedrive_sync_list(),
        f"{units}/onedrive.service.d/nextlink.conf": onedrive_service_dropin(),
        f"{units}/nextlink-onedrive-unstick.service": onedrive_unstick_service(),
        f"{units}/nextlink-onedrive-unstick.timer": onedrive_unstick_timer(),
    }
    scripts = {
        "usr/local/bin/nextlink-onedrive": onedrive_connect_script(),
        "usr/local/bin/nextlink-onedrive-folders": onedrive_folders_script(),
        "usr/local/bin/nextlink-onedrive-monitor": onedrive_monitor_script(),
        "usr/local/bin/nextlink-onedrive-unstick": onedrive_unstick_script(),
    }
    for name, text in {**files, **scripts}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    for name in scripts:
        (root / name).chmod(0o755)
    (root / "etc/xdg/autostart/nextlink-onedrive-account.desktop").unlink(missing_ok=True)


def update_policy(codename: str) -> str:
    origin = f"${{distro_id}}:${{distro_codename}}"
    return (
        "Unattended-Upgrade::Allowed-Origins {\n"
        f'    "{origin}";\n'
        f'    "{origin}-security";\n'
        f'    "{origin}-updates";\n'
        # Google Earth's repository (security review F03). Wazuh is left out on purpose:
        # an agent newer than the Wazuh manager stops reporting.
        '    "Google LLC:stable";\n'
        # DisplayLink driver updates from the Synaptics repository.
        '    "Synaptics Inc:stable";\n'
        "};\n"
        "Unattended-Upgrade::Automatic-Reboot \"false\";\n"
        f"// {codename}\n"
    )
