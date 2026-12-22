#!/usr/bin/env python3
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ubuntu_desktop import (
    OUTLOOK_ICON,
    OUTLOOK_URL,
    TEAMS_ICON,
    TEAMS_URL,
    BROWSER_POLICY,
    browser_managed_policy,
    default_browser_mimeapps,
    desktop_file,
    firefox_policy,
    dock_defaults,
    install_onedrive,
    login_banner,
    onedrive_connect_script,
    session_defaults,
    skip_new_laptop_questions,
    update_policy,
)


FOLDERS = ("Desktop", "Documents", "Pictures", "Videos")
SYNC_LIST = "/Desktop/\n/Documents/\n/Pictures/\n/Videos/\n"
MARKER = "nextlink-setup-complete"

STUBS = {
    "onedrive": r"""#!/bin/bash
cfg="$HOME/.config/onedrive"
echo "$*" >> "$HOME/calls/onedrive"
cat "$cfg/sync_list" > "$HOME/calls/sync_list_seen" 2>/dev/null
[ -e "$HOME/client-hangs" ] && sleep 3
if [ ! -s "$cfg/refresh_token" ]; then
    [ -e "$HOME/no-network" ] && { echo "Cannot connect <a&b>"; exit 1; }
    echo "Enter the following code when prompted: ABCD-1234"
    sleep 1.5
    [ -e "$HOME/sign-in-refused" ] && exit 1
    echo token > "$cfg/refresh_token"
fi
touch "$cfg/items.sqlite3"
mkdir -p "$HOME/OneDrive"
cp -rn "$HOME/cloud/." "$HOME/OneDrive/" 2>/dev/null
[ ! -e "$HOME/sync-fails" ]
""",
    "systemctl": r"""#!/bin/bash
echo "$*" >> "$HOME/calls/systemctl"
case "$*" in
    *is-active*) [ -e "$HOME/service-active" ] ;;
    *ActiveEnterTimestamp*) cat "$HOME/service-active" ;;
esac
""",
    "journalctl": '#!/bin/bash\ncat "$HOME/journal"\n',
    "wl-copy": '#!/bin/bash\ncat > "$HOME/calls/wl-copy"\n',
    "zenity": '#!/bin/bash\necho "$*" >> "$HOME/calls/zenity"\n',
    "xdg-open": '#!/bin/bash\necho "$*" >> "$HOME/calls/xdg-open"\n',
    "notify-send": '#!/bin/bash\necho "$*" >> "$HOME/calls/notify-send"\n',
}


class Laptop:
    def __init__(self, tmp: Path) -> None:
        self.root = tmp / "root"
        install_onedrive(self.root)
        self.home = tmp / "home"
        self.cfg = self.home / ".config/onedrive"
        subprocess.run(["cp", "-r", str(self.root / "etc/skel"), str(self.home)], check=True)
        (self.home / "calls").mkdir()
        (self.home / "cloud").mkdir()
        stubs = tmp / "stubs"
        stubs.mkdir()
        for name, body in STUBS.items():
            (stubs / name).write_text(body)
            (stubs / name).chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
        self.env.update(HOME=str(self.home), PATH=f"{stubs}:{self.root}/usr/local/bin:{os.environ['PATH']}")
        for name in FOLDERS:
            (self.home / name).mkdir()
            self.set_xdg(name, self.home / name)

    def set_xdg(self, name: str, path: Path) -> None:
        subprocess.run(["xdg-user-dirs-update", "--set", name.upper(), str(path)],
                       check=True, env=self.env)

    def xdg(self, name: str) -> str:
        out = subprocess.run(["xdg-user-dir", name.upper()], check=True, env=self.env, capture_output=True, text=True)
        return out.stdout.strip()

    def command(self, name: str) -> list[str]:
        return [str(self.root / "usr/local/bin" / name)]

    def run(self, name: str = "nextlink-onedrive") -> int:
        return subprocess.run(self.command(name), env=self.env, timeout=60, stdout=subprocess.DEVNULL).returncode

    def calls(self, tool: str) -> list[str]:
        log = self.home / "calls" / tool
        return log.read_text().splitlines() if log.is_file() else []

    def flag(self, name: str, text: str = "") -> Path:
        path = self.home / name
        path.write_text(text)
        return path

    def write(self, name: str, text: str) -> None:
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def complete(self) -> bool:
        return (self.cfg / MARKER).exists()

    def tree(self) -> dict[str, str]:
        return {
            str(path.relative_to(self.home)): path.read_text() if path.is_file() else "dir"
            for path in sorted(self.home.rglob("*"))
            if path.relative_to(self.home).parts[0] != "calls"
        }

    def contents(self, name: str) -> dict[str, str]:
        base = self.home / name
        return {str(p.relative_to(base)): p.read_text() for p in base.rglob("*") if p.is_file()}


@contextmanager
def laptop():
    with tempfile.TemporaryDirectory() as tmp:
        yield Laptop(Path(tmp))


def assert_folders_untouched(pc: Laptop) -> None:
    assert pc.contents("Documents") == {"mine.txt": "local"}
    assert [pc.xdg(name) for name in FOLDERS] == [str(pc.home / name) for name in FOLDERS]
    assert not pc.complete()
    assert not any("enable" in call for call in pc.calls("systemctl"))


def test_install_limits_sync_to_four_folders() -> None:
    with laptop() as pc:
        assert (pc.root / "etc/skel/.config/onedrive/sync_list").read_text() == SYNC_LIST


def test_installed_config() -> None:
    with laptop() as pc:
        lines = (pc.root / "etc/skel/.config/onedrive/config").read_text().splitlines()
        # The client rejects a value without quotes ("Malformed config line").
        assert all(re.fullmatch(r'[a-z0-9_]+ = ".*"', line) for line in lines), lines
        config = {key: value.strip('"') for key, value in (line.split(" = ", 1) for line in lines)}
        assert config["application_id"] == "ab87c385-2754-4f2e-980b-2384d0fdc9d1"
        assert config["azure_tenant_id"] == "143673a5-ff46-4d23-8255-b4ef07861814"
        assert config["sync_dir"] == "~/OneDrive"
        assert config["use_device_auth"] == "true"
        assert config["ip_protocol_version"] == "1" and config["force_http_11"] == "true"
        assert set(config["skip_file"].split("|")) == {
            "~*", ".~*", "*.tmp", "*.swp", "*.partial", "*.crdownload", "*.part"}
        assert not {"classify_as_big_delete", "skip_size", "sync_root_files"} & set(config)
        assert "secret" not in "".join(lines).lower()


def test_installed_files() -> None:
    with laptop() as pc:
        scripts = list((pc.root / "usr/local/bin").iterdir())
        assert {s.name for s in scripts} == {
            "nextlink-onedrive", "nextlink-onedrive-folders", "nextlink-onedrive-monitor", "nextlink-onedrive-unstick"}
        for script in scripts:
            assert os.access(script, os.X_OK)
            if script.read_text().startswith("#!/bin/bash"):
                subprocess.run(["bash", "-n", str(script)], check=True)
            else:
                compile(script.read_text(), script.name, "exec")
        launcher = (pc.root / "usr/share/applications/nextlink-onedrive.desktop").read_text()
        assert "Exec=/usr/local/bin/nextlink-onedrive\n" in launcher and "Name=OneDrive\n" in launcher
        units = pc.root / "etc/systemd/user"
        dropin = (units / "onedrive.service.d/nextlink.conf").read_text()
        assert "ExecStart=\nExecStart=/usr/local/bin/nextlink-onedrive-monitor\n" in dropin
        assert "ExecStart=/usr/local/bin/nextlink-onedrive-unstick\n" in (
            units / "nextlink-onedrive-unstick.service").read_text()
        assert "WantedBy=timers.target" in (units / "nextlink-onedrive-unstick.timer").read_text()


def test_reinstall_removes_online_accounts() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        autostart = root / "etc/xdg/autostart"
        autostart.mkdir(parents=True)
        (autostart / "nextlink-onedrive-account.desktop").write_text("Exec=nextlink-onedrive --seed\n")
        (autostart / "other.desktop").write_text("keep")
        install_onedrive(root)
        install_onedrive(root)
        assert [p.name for p in autostart.iterdir()] == ["other.desktop"]
        for path in root.rglob("*"):
            if path.is_file():
                assert "goa" not in path.read_text() and "online-accounts" not in path.read_text(), path


def test_monitor_waits_for_setup() -> None:
    needed = {"refresh_token": "token", "sync_list": SYNC_LIST, MARKER: ""}
    broken = [(name, None) for name in needed] + [("refresh_token", ""), ("sync_list", ""), ("sync_list", "# none\n\n; x\n")]
    for name, text in broken:
        with laptop() as pc:
            for other, value in needed.items():
                (pc.cfg / other).write_text(value)
            (pc.cfg / name).unlink()
            if text is not None:
                (pc.cfg / name).write_text(text)
            assert pc.run("nextlink-onedrive-monitor") == 0
            assert pc.calls("onedrive") == [], (name, text)
    with laptop() as pc:
        for other, value in needed.items():
            (pc.cfg / other).write_text(value)
        assert pc.run("nextlink-onedrive-monitor") == 0
        assert pc.calls("onedrive") == ["--monitor"]


def test_first_click_signs_in_syncs_and_moves_folders() -> None:
    with laptop() as pc:
        pc.write("Documents/mine.txt", "local")
        pc.write("cloud/Documents/theirs.txt", "cloud")
        assert pc.run() == 0
        assert pc.calls("onedrive") == ["--sync"]
        assert (pc.home / "calls/sync_list_seen").read_text() == SYNC_LIST
        assert pc.calls("wl-copy") == ["ABCD-1234"]
        assert any("ABCD-1234" in call for call in pc.calls("zenity"))
        assert "https://microsoft.com/devicelogin" in pc.calls("xdg-open")
        assert pc.contents("OneDrive/Documents") == {"mine.txt": "local", "theirs.txt": "cloud"}
        assert [pc.xdg(name) for name in FOLDERS] == [str(pc.home / "OneDrive" / name) for name in FOLDERS]
        assert pc.complete()
        assert "--user enable --now onedrive.service" in pc.calls("systemctl")
        assert any("Sign out" in call for call in pc.calls("notify-send"))

        before = pc.tree()
        assert pc.run() == 0
        assert pc.calls("onedrive") == ["--sync"]
        assert pc.calls("xdg-open")[-1] == str(pc.home / "OneDrive")
        assert pc.tree() == before


def test_failure_leaves_folders_alone_and_a_click_retries() -> None:
    for problem in ("no-network", "sign-in-refused", "sync-fails"):
        with laptop() as pc:
            pc.write("Documents/mine.txt", "local")
            flag = pc.flag(problem)
            assert pc.run() != 0
            assert_folders_untouched(pc)
            assert any("--error" in call for call in pc.calls("zenity")), problem
            flag.unlink()
            assert pc.run() == 0
            assert pc.complete() and pc.contents("OneDrive/Documents") == {"mine.txt": "local"}
            assert set(pc.calls("onedrive")) == {"--sync"}


def test_failed_folder_move_does_not_finish_setup() -> None:
    with laptop() as pc:
        pc.write("Documents/mine.txt", "local")
        pc.write("cloud/Documents", "a file where the folder belongs")
        assert pc.run() != 0
        assert pc.contents("Documents") == {"mine.txt": "local"}
        assert pc.xdg("Documents") == str(pc.home / "Documents")
        assert not pc.complete()
        assert not any("enable" in call for call in pc.calls("systemctl"))


def test_connect_supplies_or_refuses_a_missing_filter() -> None:
    with laptop() as pc:
        connect = pc.root / "usr/local/bin/nextlink-onedrive"
        connect.write_text(onedrive_connect_script(skel=str(pc.root / "etc/skel")))
        for name in ("config", "sync_list"):
            (pc.cfg / name).unlink()
        assert pc.run() == 0
        assert (pc.home / "calls/sync_list_seen").read_text() == SYNC_LIST
        assert (pc.cfg / "config").is_file()
    for already_used in (True, False):
        with laptop() as pc:
            pc.write("Documents/mine.txt", "local")
            skel = pc.root / "etc/skel"
            if already_used:
                (pc.cfg / "items.sqlite3").write_text("")
            else:
                (skel / ".config/onedrive/sync_list").write_text("")
            (pc.cfg / "sync_list").unlink()
            (pc.root / "usr/local/bin/nextlink-onedrive").write_text(onedrive_connect_script(skel=str(skel)))
            assert pc.run() != 0
            assert pc.calls("onedrive") == []
            assert any("--error" in call for call in pc.calls("zenity"))
            assert not already_used or not (pc.cfg / "sync_list").exists()
            assert_folders_untouched(pc)


def test_two_quick_clicks_start_one_client() -> None:
    with laptop() as pc:
        pc.flag("client-hangs")
        first = subprocess.Popen(pc.command("nextlink-onedrive"), env=pc.env)
        deadline = time.monotonic() + 10
        while not pc.calls("onedrive") and time.monotonic() < deadline:
            time.sleep(0.05)
        assert pc.run() == 0
        assert first.wait(timeout=60) == 0
        assert pc.calls("onedrive") == ["--sync"]


def test_name_clashes_keep_both_files() -> None:
    with laptop() as pc:
        pc.write("Documents/plan.txt", "local")
        pc.write("Documents/CASE.txt", "local case")
        pc.write("Documents/.hidden", "local hidden")
        pc.write("Documents/Team/notes.txt", "local notes")
        pc.write("Documents/Team/new.txt", "local new")
        pc.write("Documents/thing/inside.txt", "local folder")
        (pc.home / "Documents/link").symlink_to("/nonexistent")
        pc.write("OneDrive/Documents/plan.txt", "cloud")
        pc.write("OneDrive/Documents/plan (from this laptop).txt", "cloud older clash")
        pc.write("OneDrive/Documents/case.txt", "cloud case")
        pc.write("OneDrive/Documents/team/notes.txt", "cloud notes")
        pc.write("OneDrive/Documents/thing", "cloud file")
        assert pc.run("nextlink-onedrive-folders") == 0
        assert pc.contents("OneDrive/Documents") == {
            "plan.txt": "cloud",
            "plan (from this laptop).txt": "cloud older clash",
            "plan (from this laptop 2).txt": "local",
            "case.txt": "cloud case",
            "CASE (from this laptop).txt": "local case",
            ".hidden": "local hidden",
            "team/notes.txt": "cloud notes",
            "team/notes (from this laptop).txt": "local notes",
            "team/new.txt": "local new",
            "thing": "cloud file",
            "thing (from this laptop)/inside.txt": "local folder",
        }
        assert os.readlink(pc.home / "OneDrive/Documents/link") == "/nonexistent"
        before = pc.tree()
        assert pc.run("nextlink-onedrive-folders") == 0
        assert pc.tree() == before


def test_translated_folder_names_and_half_finished_move() -> None:
    with laptop() as pc:
        pc.write("Dokumente/rest.txt", "local")
        pc.write("OneDrive/Documents/moved.txt", "moved earlier")
        pc.set_xdg("Documents", pc.home / "Dokumente")
        pc.set_xdg("Desktop", pc.home / "OneDrive/Desktop")
        pc.write("OneDrive/Desktop/done.txt", "done")
        assert pc.run("nextlink-onedrive-folders") == 0
        assert pc.contents("OneDrive/Documents") == {"moved.txt": "moved earlier", "rest.txt": "local"}
        assert pc.contents("OneDrive/Desktop") == {"done.txt": "done"}
        assert pc.xdg("Documents") == str(pc.home / "OneDrive/Documents")


def test_unset_folder_never_moves_the_home_folder() -> None:
    with laptop() as pc:
        pc.write("private.txt", "stay")
        pc.write("Downloads/file.txt", "stay")
        dirs = pc.home / ".config/user-dirs.dirs"
        dirs.write_text("".join(line for line in dirs.read_text().splitlines(True) if "XDG_DOCUMENTS_DIR" not in line))
        assert pc.xdg("Documents") == str(pc.home)
        assert pc.run("nextlink-onedrive-folders") == 0
        assert pc.contents("OneDrive") == {}
        assert (pc.home / "private.txt").read_text() == (pc.home / "Downloads/file.txt").read_text() == "stay"
        assert pc.xdg("Documents") == str(pc.home / "OneDrive/Documents")


def test_unstick_restarts_only_a_stuck_monitor() -> None:
    stuck = "Could not resolve hostname on handle 7F"
    for since, journal, restarts in (
        ("2026-01-01 00:00:00", stuck, True),
        ("2026-01-01 00:00:00", "Sync with Microsoft OneDrive is complete", False),
        ("now", stuck, False),
        (None, stuck, False),
    ):
        with laptop() as pc:
            if since:
                pc.flag("service-active", since)
            pc.flag("journal", journal)
            pc.run("nextlink-onedrive-unstick")
            assert ("--user restart onedrive.service" in pc.calls("systemctl")) == restarts, (since, journal)


ONEDRIVE_TESTS = [test for name, test in list(globals().items()) if name.startswith("test_")]


def main() -> None:
    dock = dock_defaults()
    assert "dock-position='BOTTOM'" in dock
    assert "extend-height=false" in dock
    assert "chromium_chromium.desktop" in dock and "google-chrome" not in dock
    assert "teams-pwa.desktop" in dock
    assert "outlook-pwa.desktop" in dock
    assert "org.gnome.Nautilus.desktop" in dock
    session = session_defaults()
    assert "report-technical-problems=false" in session
    assert "enabled=false" in session
    assert "color-scheme='prefer-dark'" in session
    assert "gtk-theme='Yaru-dark'" in session
    teams = desktop_file("Microsoft Teams", TEAMS_URL, "teams-pwa", TEAMS_ICON)
    outlook = desktop_file("Outlook", OUTLOOK_URL, "outlook-pwa", OUTLOOK_ICON)
    assert f"--app={TEAMS_URL}" in teams
    assert f"--app={OUTLOOK_URL}" in outlook
    assert "--no-first-run" in teams
    assert f"Icon={TEAMS_ICON}" in teams
    assert f"Icon={OUTLOOK_ICON}" in outlook
    # Wayland: Chrome ignores --class and names an --app window chrome-<host>_<path>-<profile>.
    # The launcher must carry that name or GNOME shows a grey cog instead of the icon.
    assert "StartupWMClass=chrome-teams.microsoft.com__-Default" in teams
    assert "StartupWMClass=chrome-outlook.office.com__-Default" in outlook
    assert "Exec=/snap/bin/chromium " in teams
    assert BROWSER_POLICY == "/etc/chromium-browser/policies/managed/nextlink.json"
    mime = default_browser_mimeapps("[Default Applications]\nx-scheme-handler/https=firefox_firefox.desktop\nimage/png=eog.desktop\n")
    assert "x-scheme-handler/https=chromium_chromium.desktop" in mime and "image/png=eog.desktop" in mime
    assert "firefox_firefox.desktop" not in mime and mime.count("[Default Applications]") == 1
    policy = browser_managed_policy()
    assert "PromotionalTabsEnabled" in policy
    assert '"SafeBrowsingProtectionLevel": 2' in policy and '"BrowserGuestModeEnabled": false' in policy
    assert '"HttpsOnlyMode": "force_enabled"' in policy
    assert '"DnsOverHttpsMode": "off"' in policy
    assert '"DefaultPopupsSetting": 2' in policy
    # Teams chat pop-out opens a same-origin window. Pop-ups stay blocked everywhere else.
    assert '"PopupsAllowedForUrls"' in policy
    assert "https://teams.microsoft.com" in policy and "https://teams.cloud.microsoft" in policy
    assert "nokedjcplkcafdidlfiammnidjfminda" in policy
    updates = update_policy("resolute")
    assert '"Google LLC:stable";' in updates and "wazuh" not in updates.lower()
    assert '"Synaptics Inc:stable";' in updates
    policy2 = update_policy("resolute")
    assert '"Synaptics Inc:stable";' in policy2
    assert "file:///var/snap/chromium/common/nextlink-extensions/updates.xml" in policy
    firefox = firefox_policy()
    assert '"DisableTelemetry": true' in firefox
    assert '"HTTPSOnlyMode": "enabled"' in firefox
    assert '"SSLVersionMin": "tls1.2"' in firefox
    assert '"DNSOverHTTPS"' in firefox and '"Locked": true' in firefox
    assert '"PopupBlocking"' in firefox
    assert "etc/firefox/policies" in Path(__file__).with_name("ubuntu-desktop.sh").read_text()
    shell = Path(__file__).with_name("ubuntu-desktop.sh").read_text()
    assert "symlink_to" not in shell
    assert "skip_new_laptop_questions" in shell
    assert "extras/icons" in shell
    assert "teams-pwa" in shell
    assert "install-displaylink.sh" in shell
    assert "install-vault-keyring.sh" in shell
    assert "nextlink-vendor-update.timer" in shell
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        autostart = root / "home" / "nextadmin" / ".config" / "autostart"
        autostart.mkdir(parents=True)
        (autostart / "gnome-initial-setup-first-login.desktop").write_text("Exec=gnome-initial-setup\n")
        skip_new_laptop_questions(root)
        assert (root / "etc/skel/.config/gnome-initial-setup-done").is_file()
        assert (root / "home/nextadmin/.config/gnome-initial-setup-done").is_file()
        assert not (autostart / "gnome-initial-setup-first-login.desktop").exists()
        link = root / "etc/systemd/user/gnome-initial-setup-first-login.service"
        assert link.is_symlink()
        assert os.readlink(link) == "/dev/null"
        # 26.04 runs a "Welcome to Ubuntu 26.04" wizard exactly when the done file above exists.
        upgrade = root / "etc/systemd/user/gnome-initial-setup-upgrade-login.service"
        assert upgrade.is_symlink() and os.readlink(upgrade) == "/dev/null"
        # GDM still launches Initial Setup when no user is visible. Masked, it fails and the panel stays blank.
        gdm = (root / "etc/gdm3/custom.conf").read_text()
        assert "[daemon]\nInitialSetupEnable=false\n" in gdm
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "etc/gdm3").mkdir(parents=True)
        (root / "etc/gdm3/custom.conf").write_text("[daemon]\nAutomaticLoginEnable=false\nInitialSetupEnable=true\n\n[security]\n")
        skip_new_laptop_questions(root)
        gdm = (root / "etc/gdm3/custom.conf").read_text()
        assert gdm == "[daemon]\nAutomaticLoginEnable=false\nInitialSetupEnable=false\n\n[security]\n"
    assert "nextlink-onedrive.desktop" in dock_defaults()
    with ThreadPoolExecutor() as pool:
        for done in [pool.submit(test) for test in ONEDRIVE_TESTS]:
            done.result()
    # Legal notice always (review H2); the welcome line is added when the laptop has a person.
    legal = login_banner("   ")
    assert legal.startswith("Authorized use only.") and "Welcome" not in legal
    assert login_banner("  Zachariah   Miller ") == legal + " Welcome Zachariah Miller."
    assert "'" not in legal and "\n" not in legal
    policy = update_policy("resolute")
    assert "-security" in policy
    assert "-updates" in policy
    assert 'Automatic-Reboot "false"' in policy
    print("ok")


if __name__ == "__main__":
    main()
