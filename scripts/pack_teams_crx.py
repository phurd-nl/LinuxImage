#!/usr/bin/env python3
"""Pack the vendored Teams pop-out as a signed CRX3 and an updates.xml file.

The private key stays off the repo. Pass --key, or set TEAMS_POPOUT_KEY.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding


def _varint(n: int) -> bytes:
    out = bytearray()
    while n > 0x7F:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out)


def _len_field(field: int, data: bytes) -> bytes:
    return _varint((field << 3) | 2) + _varint(len(data)) + data


def extension_id(public_der: bytes) -> str:
    digest = hashlib.sha256(public_der).hexdigest()[:32]
    return "".join(chr(ord("a") + int(c, 16)) for c in digest)


def zip_extension(src: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(src.rglob("*")):
            if path.is_file():
                zf.write(path, path.relative_to(src).as_posix())
    return buf.getvalue()


def pack_crx(zip_bytes: bytes, private_key) -> bytes:
    public_der = private_key.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    crx_id = hashlib.sha256(public_der).digest()[:16]
    signed_header = _len_field(1, crx_id)
    signed = b"CRX3 SignedData\x00" + len(signed_header).to_bytes(4, "little") + signed_header + zip_bytes
    signature = private_key.sign(signed, padding.PKCS1v15(), hashes.SHA256())
    proof = _len_field(1, public_der) + _len_field(2, signature)
    header = _len_field(2, proof) + _len_field(10000, signed_header)
    return b"Cr24" + (3).to_bytes(4, "little") + len(header).to_bytes(4, "little") + header + zip_bytes


def updates_xml(app_id: str, version: str, codebase: str) -> str:
    return (
        "<?xml version='1.0' encoding='UTF-8'?>\n"
        "<gupdate xmlns='http://www.google.com/update2/response' protocol='2.0'>\n"
        f"  <app appid='{app_id}'>\n"
        f"    <updatecheck codebase='{codebase}' version='{version}' />\n"
        "  </app>\n"
        "</gupdate>\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", required=True)
    parser.add_argument("--key", default=os.environ.get("TEAMS_POPOUT_KEY", ""))
    parser.add_argument("--out", required=True)
    parser.add_argument(
        "--codebase",
        default="file:///var/snap/chromium/common/nextlink-extensions/teams-chat-popout.crx",
    )
    args = parser.parse_args()
    src = Path(args.src)
    key_path = Path(args.key)
    if not key_path.is_file():
        raise SystemExit("missing Teams pop-out signing key")
    private_key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    public_der = private_key.public_key().public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    manifest = json.loads((src / "manifest.json").read_text())
    packed_key = base64.b64encode(public_der).decode()
    if manifest.get("key") and manifest["key"] != packed_key:
        raise SystemExit("signing key does not match manifest.json")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "teams-chat-popout.crx").write_bytes(pack_crx(zip_extension(src), private_key))
    (out / "updates.xml").write_text(
        updates_xml(extension_id(public_der), manifest["version"], args.codebase)
    )


if __name__ == "__main__":
    main()
