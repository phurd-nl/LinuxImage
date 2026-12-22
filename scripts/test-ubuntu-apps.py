#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import json
import tempfile
from ubuntu_apps import apps_from_file, decision_queries, image_plan, plan, serials_from


def main() -> None:
    body = plan(["chrome", "firefox", "putty", "unifi-vpn", "winscp", "nope"])
    assert body["apt"] == ["firefox", "putty-tools"], body
    assert body["debs"] == []
    skipped = {row["id"] for row in body["skipped"]}
    assert skipped == {"chrome", "unifi-vpn", "winscp", "nope"}, skipped
    # Chromium comes from the first-boot snap, so nothing is forced in.
    assert image_plan([]) == {"apt": [], "debs": [], "skipped": []}
    from ubuntu_apps import GOOGLE_KEYRING, key_fingerprints, secure_google_repo
    # The parser reads real keyrings: Ubuntu's archive key has a 40-hex fingerprint.
    archive = Path("/usr/share/keyrings/ubuntu-archive-keyring.gpg")
    if archive.is_file():
        assert all(len(f) == 40 for f in key_fingerprints(archive)) and key_fingerprints(archive)
    google = "EB4C1BFD4F042F6DDDCCEC917721F63BD38B4796"
    fake = {b"GOOGLE": {google}, b"CLOUD": {"A" * 40}, b"MIXED": {google, "B" * 40}}
    fprs = lambda path: fake.get(Path(path).read_bytes(), set())
    http = "deb [arch=amd64] http://dl.google.com/linux/earth/deb/ stable main\n"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        trusted = root / "etc/apt/trusted.gpg.d"
        trusted.mkdir(parents=True)
        (trusted / "google-earth.gpg").write_bytes(b"GOOGLE")
        (trusted / "google-cloud-sdk.gpg").write_bytes(b"CLOUD")   # another Google repo's key
        (trusted / "shared.gpg").write_bytes(b"MIXED")             # Google plus someone else
        (root / "etc/apt/sources.list.d").mkdir(parents=True)
        (root / "etc/apt/sources.list.d/google-earth-pro.list").write_text(http)
        assert secure_google_repo(root, "google-earth-pro", "earth", fingerprints=fprs) is True
        src = (root / "etc/apt/sources.list.d/google-earth-pro.list").read_text()
        assert src.startswith("deb [arch=amd64 signed-by=/usr/share/keyrings/google-linux.gpg] https://"), src
        assert sorted(p.name for p in trusted.iterdir()) == ["google-cloud-sdk.gpg", "shared.gpg"]
        assert (root / GOOGLE_KEYRING.lstrip("/")).read_bytes() == b"GOOGLE"
        assert 'repo_add_once="false"' in (root / "etc/default/google-earth-pro").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        # No Google key anywhere: never point the source at a keyring that is not there.
        root = Path(tmp)
        (root / "etc/apt/sources.list.d").mkdir(parents=True)
        (root / "etc/apt/sources.list.d/google-earth-pro.list").write_text(http)
        assert secure_google_repo(root, "google-earth-pro", "earth", fingerprints=fprs) is False
        assert (root / "etc/apt/sources.list.d/google-earth-pro.list").read_text() == http
        assert not (root / GOOGLE_KEYRING.lstrip("/")).exists()
    earth = plan(["earth-pro"])
    assert earth["debs"][0]["id"] == "earth-pro"
    noc = plan(["tabby", "vantage-alpha"])
    assert {row["id"] for row in noc["debs"]} == {"tabby", "vantage-alpha"}
    assert all(row["url"].startswith("http://192.168.26.106:8090/apps/") for row in noc["debs"])
    # Imaging host refreshes these files; the laptop URL must not pin a version.
    tabby = next(row for row in noc["debs"] if row["id"] == "tabby")
    assert tabby["url"].endswith("/tabby-latest-linux-x64.deb"), tabby
    crt = plan(["securecrt"])
    assert crt["debs"][0]["id"] == "securecrt"
    assert crt["debs"][0]["url"].endswith("/securecrt-latest-ubuntu26-amd64.deb"), crt
    stale = plan(["atera"])
    assert stale["apt"] == [] and stale["debs"] == [], stale
    assert stale["skipped"] == [{"id": "atera", "reason": "not installed on Ubuntu images"}], stale
    agent = plan(["nextdesk-endpoint"])
    assert agent["skipped"] == [{"id": "nextdesk-endpoint", "reason": "installed by the Linux agent step"}], agent
    tools = plan(["angry-ip", "winbox", "dude"])
    assert {row["id"] for row in tools["debs"]} == {"angry-ip", "winbox"}
    assert "zenmap" in tools["apt"]
    with tempfile.TemporaryDirectory() as tmp:
        path = f"{tmp}/saved.json"
        with open(path, "w", encoding="utf-8") as handle:
            json.dump({"apps": ["putty", "wireshark"]}, handle)
        assert apps_from_file(path) == ["putty", "wireshark"]
    assert serials_from("Default string", "quiet kiosk.serial=J0DTRV3 ---") == ["J0DTRV3"]
    assert serials_from("J0DTRV3", "kiosk.serial=J0DTRV3") == ["J0DTRV3"]
    assert serials_from(None, "") == []
    queries = decision_queries(["4C:EA:41:69:4B:F4", "00:00:00:00:00:00"], ["J0DTRV3"])
    assert queries == ["mac=4c:ea:41:69:4b:f4", "serial=J0DTRV3"], queries
    late = Path(__file__).resolve().parents[1] / "imaging" / "late-install-linux-encryption.sh"
    text = late.read_text()
    # Entra setup and the report run in the background (Type=simple) and retry on failure;
    # a oneshot in multi-user.target held the boot and starved later units (11 Nov).
    assert "TimeoutStartSec=0" not in text
    assert text.count("Type=simple") >= 2
    assert text.count("Restart=on-failure") >= 2
    assert "Before=display-manager" not in text
    assert "gdm.service.d/wait-for-entra.conf << " not in text
    assert "journal+console" in text
    # GNOME Shell 50 is Wayland-only, and modeset=0 drops acceleration.
    assert "sed -i '/^\\[daemon\\]/a WaylandEnable=false'" not in text
    assert "i915.enable_psr=0" in text
    assert "for flag in i915.enable_psr=0; do" in text
    assert "99-nextlink-panel.cfg" in text
    # snap install fails with "device not yet seeded" before snapd.seeded.
    assert "After=snapd.seeded.service" in text
    # The old home-encryption wizard is not installed on the TPM-FDE image (review M6).
    assert "install-setup-wizard.sh" not in text
    assert "webgui" not in text
    assert "ubuntu_apps.py ubuntu-desktop.sh ubuntu_desktop.py install-windows-agents.sh" in text
    assert "install-displaylink.sh" in text and "install-vault-keyring.sh" in text
    assert 'if [ ! -f "$INSTALL_ROOT/scripts/$extra" ]' not in text
    # The installer script contains the imaging-host URL. It must not stay on the laptop.
    assert "rm -f /opt/late-install-linux-encryption.sh" in text
    publisher = late.parents[1] / "imaging" / "build-seed-cpio.sh"
    published = publisher.read_text()
    for name in (
        "harden-image-baseline.sh",
        "ubuntu_desktop.py",
        "ubuntu-desktop.sh",
        "setup-entra-authd.sh",
        "install-windows-agents.sh",
        "verify-security.sh",
        "install-displaylink.sh",
        "install-vault-keyring.sh",
        "vault_keyring.py",
        "vendor-app-update.sh",
        "teams-popout.tar.gz",
        "teams-chat-popout.crx",
        "updates.xml",
    ):
        assert name in published, name
    agents = Path(__file__).with_name("install-windows-agents.sh").read_text()
    assert "kiosk.serial=" in agents
    assert "--data-urlencode" in agents
    print("ok")


if __name__ == "__main__":
    main()
