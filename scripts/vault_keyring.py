#!/usr/bin/env python3
"""TPM-sealed GNOME login keyring.

A random per-user password is created at first sign-in, sealed to TPM PCR 7
(the same model as /home), and escrowed to the imaging host by serial and user.
The password is never printed.
"""
from __future__ import annotations

import json
import os
import pwd
import re
import secrets
import subprocess
import sys
from pathlib import Path

PCR = {"pcr_bank": "sha256", "pcr_ids": "7"}
STATE = Path(os.environ.get("NEXTLINK_VAULT_DIR", "/var/lib/nextlink-vault"))
HOST = os.environ.get("IMAGING_KIOSK", "https://192.168.26.106:8092")
PIN = "sha256//2jFl+1+PP0iTZrp+8/ltxQhVt2Ed+9m9cyuQUGhi5IM="
_USER = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


def vault_username_ok(name: str) -> bool:
    return bool(_USER.fullmatch(name or ""))


def new_password() -> str:
    return secrets.token_urlsafe(32)


def sealed_path(root: Path, user: str) -> Path:
    if not vault_username_ok(user):
        raise ValueError("user refused")
    return Path(root) / f"{user}.jwe"


def escrow_payload(serial: str, user: str, password: str) -> dict:
    return {"serial": serial, "user": user, "password": password}


def laptop_serial() -> str:
    path = Path("/sys/class/dmi/id/product_serial")
    try:
        serial = path.read_text(errors="replace").strip().strip("\x00")
    except OSError:
        serial = ""
    if serial:
        return serial
    try:
        for token in Path("/proc/cmdline").read_text().split():
            if token.startswith("kiosk.serial="):
                return token.split("=", 1)[1]
    except OSError:
        pass
    return ""


def _clevis_encrypt(password: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(dest.parent, 0o700)
    proc = subprocess.run(
        ["clevis", "encrypt", "tpm2", json.dumps(PCR)],
        input=password.encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError("tpm seal failed")
    tmp = dest.with_suffix(".tmp")
    tmp.write_bytes(proc.stdout)
    os.chmod(tmp, 0o600)
    tmp.replace(dest)


def _clevis_decrypt(src: Path) -> str:
    proc = subprocess.run(
        ["clevis", "decrypt"],
        input=src.read_bytes(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError("tpm unseal failed")
    return proc.stdout.decode()


def _unlock_as(user: str, password: str) -> None:
    env = os.environ.copy()
    env["HOME"] = pwd.getpwnam(user).pw_dir
    env["USER"] = user
    subprocess.run(
        ["runuser", "-u", user, "--", "gnome-keyring-daemon", "--unlock"],
        input=password.encode() + b"\n",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
        check=False,
    )


def _curl(args: list[str], payload: bytes | None = None) -> bytes:
    cmd = ["curl", "-sf", "--pinnedpubkey", PIN, "-k", "--max-time", "15", *args]
    proc = subprocess.run(cmd, input=payload, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False)
    if proc.returncode != 0:
        raise RuntimeError("imaging host refused")
    return proc.stdout


def _escrow(serial: str, user: str, password: str) -> None:
    payload = json.dumps(escrow_payload(serial, user, password)).encode()
    try:
        _curl(["-H", "Content-Type: application/json", "-X", "POST", "--data-binary", "@-",
               f"{HOST.rstrip('/')}/api/vault"], payload)
        pending = STATE / f"{user}.escrow-pending"
        pending.unlink(missing_ok=True)
    except RuntimeError:
        marker = STATE / f"{user}.escrow-pending"
        marker.write_text("pending\n")
        os.chmod(marker, 0o600)


def _fetch_escrow(serial: str, user: str) -> str:
    body = json.loads(_curl([f"{HOST.rstrip('/')}/api/vault?serial={serial}&user={user}"]).decode())
    password = body.get("password") if isinstance(body, dict) else ""
    if not isinstance(password, str) or len(password) < 32:
        raise RuntimeError("escrow missing")
    return password


def ensure(user: str) -> None:
    if user in {"", "root", "nextadmin"} or not vault_username_ok(user):
        return
    path = sealed_path(STATE, user)
    if path.is_file():
        unlock(user)
        pending = STATE / f"{user}.escrow-pending"
        if pending.is_file():
            try:
                password = _clevis_decrypt(path)
            except RuntimeError:
                return
            _escrow(laptop_serial(), user, password)
            return
        return
    try:
        password = _fetch_escrow(laptop_serial(), user)
        _clevis_encrypt(password, path)
        _unlock_as(user, password)
        return
    except RuntimeError:
        pass
    password = new_password()
    _clevis_encrypt(password, path)
    _unlock_as(user, password)
    _escrow(laptop_serial(), user, password)


def unlock(user: str) -> None:
    if user in {"", "root", "nextadmin"} or not vault_username_ok(user):
        return
    path = sealed_path(STATE, user)
    password = ""
    if path.is_file():
        try:
            password = _clevis_decrypt(path)
        except RuntimeError:
            password = ""
    if not password:
        password = _fetch_escrow(laptop_serial(), user)
        _clevis_encrypt(password, path)
    _unlock_as(user, password)


def unlock_self() -> None:
    unlock(os.environ.get("SUDO_USER") or "")


def reseal(user: str) -> None:
    path = sealed_path(STATE, user)
    try:
        password = _clevis_decrypt(path)
    except RuntimeError:
        password = _fetch_escrow(laptop_serial(), user)
    _clevis_encrypt(password, path)


def main(argv: list[str]) -> int:
    user = os.environ.get("PAM_USER") or (argv[1] if len(argv) > 1 else "")
    action = argv[0] if argv else "ensure"
    try:
        if action == "ensure":
            ensure(user)
        elif action == "unlock":
            unlock(user)
        elif action == "unlock-self":
            unlock_self()
        elif action == "reseal":
            reseal(user)
        else:
            return 2
    except Exception:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
