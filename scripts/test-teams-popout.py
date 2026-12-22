#!/usr/bin/env python3
"""Vendored Teams pop-out: Teams hosts only, storage permission, no network of its own."""
import json
from pathlib import Path

root = Path(__file__).resolve().parent / "teams-popout"
manifest = json.loads((root / "manifest.json").read_text())
assert manifest["manifest_version"] == 3
assert manifest["permissions"] == ["storage"]
hosts = manifest["content_scripts"][0]["matches"]
assert hosts == ["https://teams.cloud.microsoft/*", "https://teams.microsoft.com/*"]
content = (root / "content.js").read_text()
assert "fetch(" not in content and "XMLHttpRequest" not in content
assert "embed-client/chats/" in content
assert (root / "options.js").is_file()
assert "key" in manifest
import hashlib
pub = __import__("base64").b64decode(manifest["key"])
digest = hashlib.sha256(pub).hexdigest()[:32]
ext_id = "".join(chr(ord("a") + int(c, 16)) for c in digest)
policy = Path(__file__).with_name("ubuntu_desktop.py").read_text()
assert ext_id in policy
packer = Path(__file__).with_name("pack_teams_crx.py")
assert packer.is_file()
import base64
import shutil
import subprocess
import tempfile
from cryptography.hazmat.primitives import serialization

with tempfile.TemporaryDirectory() as tmp:
    key = Path(tmp) / "test.pem"
    subprocess.check_call(["openssl", "genrsa", "-out", str(key), "2048"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    private = serialization.load_pem_private_key(key.read_bytes(), password=None)
    public = base64.b64encode(
        private.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    ).decode()
    src = Path(tmp) / "ext"
    shutil.copytree(root, src)
    packed = json.loads((src / "manifest.json").read_text())
    packed["key"] = public
    (src / "manifest.json").write_text(json.dumps(packed))
    out = Path(tmp) / "dist"
    subprocess.check_call(["python3", str(packer), "--src", str(src), "--key", str(key), "--out", str(out)])
    crx = (out / "teams-chat-popout.crx").read_bytes()
    assert crx[:4] == b"Cr24"
    xml = (out / "updates.xml").read_text()
    assert "teams-chat-popout.crx" in xml
    assert manifest["version"] in xml
print("ok")
