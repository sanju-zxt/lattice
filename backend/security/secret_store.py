"""Sealing for long-lived key material at rest.

ML-DSA-65 and ML-KEM-768 private keys are useless if they are lost on restart and
unusable if they sit in the database in the clear. This module is the single
place that turns an operator-chosen master passphrase into an AES-256-GCM
envelope, so the KMS and the Zero Trust layer cannot drift apart in how they
protect a secret.

Design notes:

* ``LATTICE_MASTER_KEY`` is treated as raw passphrase material and base64url
  encoded before use, because the sealing primitive derives its AES key by HKDF
  over the decoded bytes. Any operator-chosen string therefore works, rather than
  failing at the first use with a padding error.
* Every envelope carries AAD binding it to one purpose, so a sealed KEM key
  cannot be substituted for a sealed signing key in the same column.
* A missing master key is a hard failure. Silently storing secrets in plaintext
  because an env var was unset is the exact failure mode this project exists to
  remove, so callers must handle :class:`MasterKeyMissing` rather than degrade.
"""
from __future__ import annotations

import base64
import json
import os

from utils import crypto


class MasterKeyMissing(RuntimeError):
    """LATTICE_MASTER_KEY is unset, so secrets cannot be sealed at rest."""


def require_master_key() -> str:
    """Return the normalised master key, or raise :class:`MasterKeyMissing`."""
    raw = os.getenv("LATTICE_MASTER_KEY", "").strip()
    if not raw:
        raise MasterKeyMissing(
            "LATTICE_MASTER_KEY is not set, so key material cannot be sealed at "
            "rest. Refusing to store it in plaintext."
        )
    return base64.urlsafe_b64encode(raw.encode()).decode()


def seal(plaintext: str, aad: bytes, *, master: str | None = None) -> str:
    """Seal ``plaintext`` under the master key. Returns a JSON envelope."""
    envelope = crypto.encrypt_data(master or require_master_key(), plaintext, aad=aad)
    return json.dumps(envelope, separators=(",", ":"))


def unseal(envelope_json: str, aad: bytes, *, master: str | None = None) -> str:
    """Open an envelope produced by :func:`seal`.

    Raises if the envelope was tampered with, if it was sealed under a different
    master key, or if the AAD does not match the slot it is being read from.
    """
    envelope = json.loads(envelope_json)
    return crypto.decrypt_data(
        master or require_master_key(),
        envelope["nonce"],
        envelope["ciphertext"],
        envelope["tag"],
        aad=aad,
    )