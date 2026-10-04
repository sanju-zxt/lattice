"""PostgreSQL-backed durable store for the KMS.

The key manager deliberately knows nothing about databases, so persistence is
injected. This adapter stores each key's public material in the clear (it is
public by definition) and seals the private key under ``LATTICE_MASTER_KEY``
before it reaches the ``keys`` table.

Previously the router wrote ``encrypted_private_key="[memory-only]"``, which is
an accurate label for a secret that was never stored anywhere: every key died
with the process. This adapter makes the column mean what it says.
"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from database.models import KeyRecord
from security import secret_store

log = logging.getLogger("lattice.kms.store")

# Per-key-type AAD, so a sealed signing key cannot be replayed into the KEM slot.
_AAD = {
    "signing": b"lattice:kms:signing-secret",
    "kem": b"lattice:kms:kem-secret",
}


def _aad_for(key_type: str) -> bytes:
    try:
        return _AAD[key_type]
    except KeyError:
        raise ValueError(f"unknown key type {key_type!r}") from None


class PostgresKeyStore:
    """KeyStore implementation over the ``keys`` table."""

    def __init__(self, db: Session):
        self._db = db

    def save(self, record: dict) -> None:
        """Insert or update one key, sealing the private key at rest."""
        key_type = record["key_type"]
        sealed = secret_store.seal(record["secret_key"], _aad_for(key_type))

        row = (
            self._db.query(KeyRecord)
            .filter(KeyRecord.key_id == record["key_id"])
            .one_or_none()
        )
        if row is None:
            row = KeyRecord(key_id=record["key_id"])
            self._db.add(row)

        row.user_id = record.get("user_id")
        row.key_type = key_type
        row.algorithm = record["algorithm"]
        row.purpose = record.get("purpose")
        row.public_key = record["public_key"]
        row.encrypted_private_key = sealed
        row.status = record.get("status", "active")
        self._db.commit()

    def load_all(self) -> list[dict]:
        """Every stored key, with its private key unsealed.

        A key that cannot be unsealed is reported rather than silently dropped:
        a key whose secret is unreadable is not the same as a key that does not
        exist, and quietly omitting it would hide a real problem.
        """
        rows = self._db.query(KeyRecord).all()
        if not rows:
            # Nothing to unseal, so an unset master key must not block startup.
            return []

        master = secret_store.require_master_key()
        records: list[dict] = []
        for row in rows:
            try:
                secret = secret_store.unseal(
                    row.encrypted_private_key, _aad_for(row.key_type), master=master
                )
            except Exception as exc:  # noqa: BLE001
                log.error(
                    "kms: cannot unseal key %s (%s): %s -- it will be unusable "
                    "until its master key is restored",
                    row.key_id, row.id, exc or type(exc).__name__,
                )
                continue
            records.append(
                {
                    "key_id": row.key_id,
                    "key_type": row.key_type,
                    "algorithm": row.algorithm,
                    "purpose": row.purpose,
                    "public_key": row.public_key,
                    "secret_key": secret,
                    "status": row.status or "active",
                    "created_at": (row.created_at or datetime.utcnow()).isoformat(),
                    "user_id": str(row.user_id) if row.user_id else None,
                }
            )
        return records

    def delete(self, key_id: str) -> None:
        self._db.query(KeyRecord).filter(KeyRecord.key_id == key_id).delete()
        self._db.commit()


def describe_protection(record: dict) -> str:
    """Human-readable statement of how a stored key is protected."""
    return (
        f"{record['algorithm']} private key sealed with AES-256-GCM under an "
        f"HKDF-SHA256 derivation of LATTICE_MASTER_KEY (NIST SP 800-56C)"
    )


__all__ = ["PostgresKeyStore", "describe_protection"]