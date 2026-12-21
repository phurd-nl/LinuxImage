#!/usr/bin/env python3
"""Contract for the Windows-style layout prototype (scripts/windows_layout.py).

Runs on the dev machine without root. It compiles the real dconf files and reads
them back through the real extension schemas, so a wrong key name or value type
fails here instead of silently falling back to the default on a laptop.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import windows_layout as wl  # noqa: E402

VENDOR = HERE.parent / "imaging" / "extensions"


def gsettings(profile: Path, schemadir: Path, schema: str, key: str) -> str:
    env = dict(os.environ, DCONF_PROFILE=str(profile))
    out = subprocess.run(["gsettings", "--schemadir", str(schemadir), "get", schema, key],
                         env=env, capture_output=True, text=True, check=True)
    return out.stdout.strip()


def test_vendored_extensions_are_pinned_and_user_only(tmp: Path) -> dict:
    schemadirs = {}
    for ext in wl.EXTENSIONS:
        archive = VENDOR / ext["zip"]
        assert archive.is_file(), f"missing {archive}"
        assert hashlib.sha256(archive.read_bytes()).hexdigest() == ext["sha256"], ext["uuid"]
        dest = tmp / ext["uuid"]
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest)
        meta = json.loads((dest / "metadata.json").read_text())
        assert meta["uuid"] == ext["uuid"]
        assert meta["version"] == ext["version"]
        assert wl.GNOME_SHELL in meta["shell-version"]
        # Nothing of ours may run on the login screen or the lock screen.
        assert wl.user_session_only(meta), ext["uuid"]
        schemadirs[ext["uuid"]] = dest / "schemas"
        subprocess.run(["glib-compile-schemas", str(dest / "schemas")], check=True)
    own = tmp / wl.PENGUIN
    shutil.copytree(VENDOR / wl.PENGUIN, own)
    subprocess.run(["glib-compile-schemas", str(own / "schemas")], check=True)
    schemadirs[wl.PENGUIN] = own / "schemas"
    assert wl.own_extension_problems(own) == []
    (own / "bad.js").write_text("import Soup from 'gi://Soup';\nGio.Subprocess.new(['sh'])\n")
    assert len(wl.own_extension_problems(own)) == 3
    (own / "bad.js").unlink()
    assert not wl.user_session_only({"session-modes": ["user", "unlock-dialog"]})
    assert not wl.user_session_only({"session-modes": ["gdm"]})
    assert wl.user_session_only({"session-modes": ["user"]})
    return schemadirs


def test_dconf_values_parse_with_real_schemas(tmp: Path, schemadirs: dict) -> None:
    db = tmp / "local.d"
    db.mkdir()
    (db / wl.DCONF_NAME).write_text(wl.user_defaults())
    subprocess.run(["dconf", "compile", str(tmp / "local"), str(db)], check=True)
    profile = tmp / "profile"
    profile.write_text(f"file-db:{tmp / 'local'}\n")
    system = Path("/usr/share/glib-2.0/schemas")

    arc = schemadirs["arcmenu@arcmenu.com"]
    assert gsettings(profile, arc, "org.gnome.shell.extensions.arcmenu", "menu-layout") == "'11'"
    pinned = gsettings(profile, arc, "org.gnome.shell.extensions.arcmenu", "pinned-apps")
    assert "teams-pwa.desktop" in pinned and "org.gnome.Settings.desktop" in pinned
    assert gsettings(profile, arc, "org.gnome.shell.extensions.arcmenu", "menu-button-icon") == f"'{wl.START_ICON}'"

    dtp = schemadirs["dash-to-panel@jderose9.github.com"]
    positions = json.loads(eval(gsettings(profile, dtp, "org.gnome.shell.extensions.dash-to-panel",
                                          "panel-element-positions")))
    for monitor in ("0", "1", "2", "3"):
        row = {p["element"]: p for p in positions[monitor]}
        assert row["taskbar"]["position"] == "centerMonitor"
        assert row["leftBox"]["position"] == "centerMonitor"  # the Start button sits beside the apps
        # Wi-Fi, sound and battery, then the clock, at the bottom right like Windows.
        names = [p["element"] for p in positions[monitor]]
        assert names.index("systemMenu") < names.index("dateMenu") < names.index("desktopButton")
        assert row["systemMenu"]["position"] == row["dateMenu"]["position"] == "stackedBR"
        assert row["showAppsButton"]["visible"] is False
    assert json.loads(eval(gsettings(profile, dtp, "org.gnome.shell.extensions.dash-to-panel",
                                     "panel-positions")))["0"] == "BOTTOM"
    assert gsettings(profile, dtp, "org.gnome.shell.extensions.dash-to-panel", "extension-version") == "74"

    enabled = gsettings(profile, system, "org.gnome.shell", "enabled-extensions")
    assert "dash-to-panel@jderose9.github.com" in enabled and "arcmenu@arcmenu.com" in enabled
    assert "ubuntu-dock@ubuntu.com" in gsettings(profile, system, "org.gnome.shell", "disabled-extensions")
    assert gsettings(profile, system, "org.gnome.desktop.interface", "accent-color") == "'blue'"
    assert gsettings(profile, system, "org.gnome.desktop.interface", "gtk-theme") == "'Yaru-blue-dark'"
    assert gsettings(profile, system, "org.gnome.desktop.interface", "font-name") == "'Inter 10.5'"
    assert gsettings(profile, system, "org.gnome.settings-daemon.plugins.media-keys", "home") == "['<Super>e']"
    # Review fix: the unlock dialog blurs the desktop background, not a screensaver key.
    assert gsettings(profile, system, "org.gnome.desktop.background", "picture-uri") == f"'file://{wl.WALLPAPER_LIGHT}'"
    assert gsettings(profile, system, "org.gnome.desktop.background", "picture-uri-dark") == f"'file://{wl.WALLPAPER_DARK}'"
    # Every key must exist and every value must have the schema's type. GSettings
    # ignores a wrong one silently, so a key that still reads as the default when we
    # set something else is a typo or a type error.
    empty = tmp / "empty-profile"
    empty.write_text("user-db:nonexistent-test-db\n")
    schemas = {"/org/gnome/shell/extensions/dash-to-panel/": ("org.gnome.shell.extensions.dash-to-panel", dtp),
               "/org/gnome/shell/extensions/arcmenu/": ("org.gnome.shell.extensions.arcmenu", arc),
               "/org/gnome/shell/": ("org.gnome.shell", system),
               "/org/gnome/desktop/interface/": ("org.gnome.desktop.interface", system),
               "/org/gnome/shell/extensions/nextlink-penguin/": ("org.gnome.shell.extensions.nextlink-penguin", schemadirs[wl.PENGUIN]),
               "/org/gnome/shell/extensions/ding/": ("org.gnome.shell.extensions.ding", system),
               "/org/gnome/shell/extensions/tiling-assistant/": ("org.gnome.shell.extensions.tiling-assistant",
                                                                  Path("/usr/share/gnome-shell/extensions/tiling-assistant@ubuntu.com/schemas")
                                                                  if Path("/usr/share/gnome-shell/extensions/tiling-assistant@ubuntu.com/schemas").is_dir() else system),
               "/org/gnome/desktop/wm/preferences/": ("org.gnome.desktop.wm.preferences", system),
               "/org/gnome/settings-daemon/plugins/media-keys/": ("org.gnome.settings-daemon.plugins.media-keys", system),
               "/org/gnome/desktop/background/": ("org.gnome.desktop.background", system)}
    section = None
    for line in wl.user_defaults().splitlines():
        if line.startswith("["):
            section = "/" + line.strip("[]") + "/"
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        schema, sdir = schemas[section]
        keys = subprocess.run(["gsettings", "--schemadir", str(sdir), "list-keys", schema],
                              capture_output=True, text=True, check=True).stdout.split()
        assert key in keys, f"{schema} has no key {key}"
        ours = gsettings(profile, sdir, schema, key)
        default = gsettings(empty, sdir, schema, key)
        assert ours != default or value.replace(" ", "") == default.replace(" ", ""), \
            f"{schema} {key}={value} was ignored (still {default})"
    pen = schemadirs[wl.PENGUIN]
    assert gsettings(profile, pen, "org.gnome.shell.extensions.nextlink-penguin", "walk-shortcut") == "['<Control><Alt><Shift>p']"
    assert wl.PENGUIN in enabled
    assert gsettings(profile, dtp, "org.gnome.shell.extensions.dash-to-panel", "status-icon-padding") == "2"
    assert gsettings(profile, dtp, "org.gnome.shell.extensions.dash-to-panel", "tray-padding") == "0"
    assert gsettings(profile, system, "org.gnome.shell.extensions.ding", "start-corner") == "'top-left'"
    # Super+V stays GNOME's notification list: there is no clipboard history by design.
    assert "clipboard" not in wl.user_defaults().lower()
    assert "screensaver" not in wl.user_defaults()


def test_login_screen_uses_supported_keys_only(tmp: Path) -> None:
    text = wl.gdm_defaults()
    assert "[com/ubuntu/login-screen]" in text
    assert f"background-picture-uri='file://{wl.LOGIN_BACKGROUND}'" in text
    assert "[org/gnome/login-screen]" in text and f"logo='{wl.LOGIN_LOGO}'" in text
    # Leave authd and the banner alone: they belong to setup-entra-authd and late-install.
    assert "authd" not in text and "banner" not in text
    db = tmp / "gdm.d"
    db.mkdir()
    (db / wl.GDM_NAME).write_text(text)
    subprocess.run(["dconf", "compile", str(tmp / "gdm"), str(db)], check=True)
    profile = tmp / "gdm-profile"
    profile.write_text(f"file-db:{tmp / 'gdm'}\n")
    system = Path("/usr/share/glib-2.0/schemas")
    assert gsettings(profile, system, "com.ubuntu.login-screen", "background-picture-uri") == f"'file://{wl.LOGIN_BACKGROUND}'"
    assert gsettings(profile, system, "com.ubuntu.login-screen", "enable-authd-authentication") == "true"


def test_locks_keep_the_taskbar_but_not_the_wallpaper() -> None:
    locks = wl.locks().split()
    assert "/org/gnome/shell/enabled-extensions" in locks
    assert not any("background" in line for line in locks)
    assert "/org/gnome/shell/disabled-extensions" not in locks  # an admin can still bring the dock back


def test_guardrail_sees_every_kind_of_change(tmp: Path) -> None:
    root = tmp / "root"
    (root / "etc/pam.d").mkdir(parents=True)
    (root / "etc/pam.d/common-auth").write_text("auth pam_authd.so\n")
    (root / "etc/nsswitch.conf").write_text("passwd: files authd\n")
    paths = ["etc/pam.d", "etc/nsswitch.conf", "etc/authd"]
    base = wl.snapshot(root, paths)
    assert base["etc/authd"] == {"type": "absent"}
    assert wl.compare(base, wl.snapshot(root, paths)) == []

    (root / "etc/pam.d/common-auth").write_text("auth pam_unix.so\n")
    assert wl.compare(base, wl.snapshot(root, paths)) == ["changed: etc/pam.d/common-auth"]
    (root / "etc/pam.d/common-auth").write_text("auth pam_authd.so\n")
    mode = os.stat(root / "etc/pam.d/common-auth").st_mode
    os.chmod(root / "etc/pam.d/common-auth", 0o600)
    assert wl.compare(base, wl.snapshot(root, paths)) == ["changed: etc/pam.d/common-auth"]
    os.chmod(root / "etc/pam.d/common-auth", mode)
    (root / "etc/pam.d/extra").write_text("x\n")
    assert wl.compare(base, wl.snapshot(root, paths)) == ["added: etc/pam.d/extra"]
    (root / "etc/pam.d/extra").unlink()
    (root / "etc/nsswitch.conf").unlink()
    (root / "etc/nsswitch.conf").symlink_to("/dev/null")
    assert wl.compare(base, wl.snapshot(root, paths)) == ["changed: etc/nsswitch.conf"]

    for guarded in ("etc/pam.d", "etc/nsswitch.conf", "etc/gdm3", "etc/authd", "etc/sudoers.d",
                    "etc/polkit-1", "etc/ssh/sshd_config.d", "etc/X11/default-display-manager",
                    "etc/dconf/profile", "var/snap/authd-msentraid/current/broker.conf"):
        assert guarded in wl.GUARDED, guarded


def test_planned_apt_removals_are_refused() -> None:
    sim = "Inst fonts-inter (4.1+ds-1 Ubuntu:26.04/resolute [all])\nConf fonts-inter\n"
    assert wl.apt_removals(sim) == []
    assert wl.apt_removals(sim + "Remv gdm3 [50.0-1ubuntu1]\n") == ["gdm3"]


def test_nextlink_art() -> None:
    import xml.etree.ElementTree as ET
    import desktop_art as art
    pictures = {"dark": art.wallpaper_svg(True), "light": art.wallpaper_svg(False),
                "start": art.start_icon_svg(), "logo": art.login_logo_svg(),
                **{p: art.penguin_frame(p) for p in art.PENGUIN_POSES}}
    for name, svg in pictures.items():
        ET.fromstring(svg)  # well-formed
        assert "<image" not in svg and "href=" not in svg, f"{name} links an outside picture"
    for name in ("dark", "light", "start", "logo"):
        assert art.GOLD in pictures[name], name
    assert art.BLUE in pictures["dark"]
    assert art.WORDMARK_LINK in pictures["dark"] and art.WORDMARK_LINK not in art.wallpaper_svg(True, wordmark_corner=False)
    assert art.MARK_PATHS in pictures["start"] and art.MARK_PATHS in pictures["logo"]
    # The hidden penguin: there, small, and dim.
    root = ET.fromstring(pictures["dark"])
    peek = [e for e in root.iter() if e.get("id") == "peeking-penguin"]
    assert len(peek) == 1 and float(peek[0].get("opacity")) <= art.PENGUIN_HIDDEN_MAX_OPACITY
    head = next(e for e in peek[0] if e.tag.endswith("ellipse"))
    assert float(head.get("ry")) * 2 <= 0.035 * 2160
    # It is drawn before the mark, so the mark covers half of it.
    svg = pictures["dark"]
    assert svg.index('id="peeking-penguin"') < svg.rindex(art.MARK_PATHS)
    assert pictures["left"] != pictures["right"] and "M47 52 q6 5" in pictures["blink"]


def test_assets_and_installer() -> None:
    for svg in (wl.wallpaper_svg(dark=False), wl.wallpaper_svg(dark=True), wl.start_icon_svg()):
        assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
    assert wl.wallpaper_svg(dark=False) != wl.wallpaper_svg(dark=True)
    shell = (HERE / "windows-layout.sh").read_text()
    for mode in ("--install", "--rollback", "--verify"):
        assert mode in shell
    assert "curl" not in shell and "wget" not in shell  # nothing is downloaded on the laptop
    assert "pam-auth-update" not in shell and "/etc/pam.d" not in shell
    assert "systemctl restart gdm" not in shell
    assert "sha256sum" in shell or "verify_archives" in shell


def main() -> None:
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        schemadirs = test_vendored_extensions_are_pinned_and_user_only(tmp / "ext")
        for sub in ("user", "gdm", "guard"):
            (tmp / sub).mkdir()
        test_dconf_values_parse_with_real_schemas(tmp / "user", schemadirs)
        test_login_screen_uses_supported_keys_only(tmp / "gdm")
        test_locks_keep_the_taskbar_but_not_the_wallpaper()
        test_guardrail_sees_every_kind_of_change(tmp / "guard")
        test_planned_apt_removals_are_refused()
        test_nextlink_art()
        test_assets_and_installer()
    print("test-windows-layout: OK")


if __name__ == "__main__":
    if not shutil.which("dconf") or not shutil.which("gsettings"):
        sys.exit("test-windows-layout: needs dconf and gsettings")
    main()
