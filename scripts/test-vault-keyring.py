#!/usr/bin/env python3
"""TPM-sealed GNOME keyring vault: password never printed, PCR 7, escrow by serial and user."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vault_keyring import (
    PCR,
    escrow_payload,
    new_password,
    sealed_path,
    vault_username_ok,
)


def main() -> None:
    assert PCR == {"pcr_bank": "sha256", "pcr_ids": "7"}
    password = new_password()
    assert 32 <= len(password) <= 128
    assert password != new_password()
    assert vault_username_ok("zmiller")
    assert not vault_username_ok("../root")
    assert not vault_username_ok("Next Admin")
    with tempfile.TemporaryDirectory() as tmp:
        path = sealed_path(Path(tmp), "zmiller")
        assert path.name == "zmiller.jwe"
        assert path.parent == Path(tmp)
    payload = escrow_payload("NL-ABC123", "zmiller", password)
    assert payload["serial"] == "NL-ABC123"
    assert payload["user"] == "zmiller"
    assert payload["password"] == password
    helper = Path(__file__).with_name("install-vault-keyring.sh").read_text()
    runtime = Path(__file__).with_name("vault_keyring.py").read_text()
    desktop = Path(__file__).with_name("ubuntu-desktop.sh").read_text()
    assert "clevis encrypt tpm2" in helper or "clevis" in runtime and "encrypt" in runtime
    assert '"pcr_ids": "7"' in runtime
    assert "gnome-keyring" in helper
    assert "unlock-self" in helper and "unlock-self" in runtime
    assert "SUDO_USER" in runtime
    # A missing local seal must restore the escrowed password before minting a new one.
    ensure = runtime.split("def ensure", 1)[1].split("def unlock", 1)[0]
    assert ensure.index("_fetch_escrow") < ensure.index("new_password")
    # Fallback fetch must put the helper and the Python module in the same directory.
    assert 'vault_keyring.py" -o /tmp/vault_keyring.py' in desktop or "vault_keyring.py" in helper
    assert "/tmp/install-vault-keyring.sh" not in desktop
    # The password is a secret: logs and stdout must not carry it.
    assert "echo \"$password\"" not in helper
    assert "print(password" not in runtime
    print("ok")


if __name__ == "__main__":
    main()
