"""Lattice KMS — key lifecycle management.

The keystore is process-local by default, which is fine for tests but means every
key is lost on restart. When a durable store is attached, ML-DSA-65 and ML-KEM-768
private keys are written through sealed under ``LATTICE_MASTER_KEY`` (see
:mod:`security.secret_store`) and reloaded at startup, so a key created before a
deploy can still sign and decapsulate after it.

The store is injected rather than imported, so this module stays free of database
code and the cryptography can be unit tested without a database.
"""
import uuid
import threading
from datetime import datetime
from typing import Callable, Protocol

from utils import crypto


class KeyStore(Protocol):
    """Durable backing for the keystore.

    Implementations receive and return the *full* internal record, including the
    plaintext secret key; sealing is the store's responsibility because only it
    knows the storage medium.
    """

    def save(self, record: dict) -> None: ...

    def load_all(self) -> list[dict]: ...

    def delete(self, key_id: str) -> None: ...



def _visible(record: dict, user_id: str | None) -> bool:
    """Whether ``user_id`` may operate on ``record``.

    An unattributed key (no owner recorded) stays reachable, which keeps the
    key manager usable on its own in tests and scripts. Once a key is created
    through the API it always has an owner and is then strictly scoped.
    """
    owner = record.get("user_id")
    if user_id is None or owner is None:
        return True
    return str(owner) == str(user_id)


class QuantumKeyManager:
    def __init__(self, store: KeyStore | None = None):
        self._store: dict[str, dict] = {}
        self._durable: KeyStore | None = None
        self._lock = threading.Lock()
        self.attach_store(store)

    def attach_store(self, store: KeyStore | None) -> None:
        """Attach (or detach) durable storage and load anything already there."""
        self._durable = store
        if store is None:
            return
        for record in store.load_all():
            if record.get("key_id"):
                self._store[record["key_id"]] = record

    def _persist(self, kid: str) -> None:
        """Write one record through to durable storage, if attached."""
        if self._durable is None:
            return
        self._durable.save(self._store[kid])

    def restore(self, store: KeyStore | None = None) -> int:
        """Reload every key from durable storage. Returns the number loaded."""
        target = store or self._durable
        if target is None:
            return 0
        records = target.load_all()
        with self._lock:
            for record in records:
                if record.get("key_id"):
                    self._store[record["key_id"]] = record
        return len(records)

    def export_record(self, key_id: str, *, user_id: str | None = None) -> dict:
        """The full internal record, including the secret key.

        Only the persistence layer should call this. It is the counterpart to
        :meth:`_public_record` and exists so callers do not have to reach into
        the private store to write a key durably.
        """
        record = self._store.get(key_id)
        if not record or not _visible(record, user_id):
            raise ValueError("Key not found")
        return dict(record)

    def create_signing_key(self, purpose: str = "general", *, user_id: str | None = None) -> dict:
        kp = crypto.mldsa_keygen()
        kid = "sig-" + uuid.uuid4().hex[:12]
        with self._lock:
            self._store[kid] = {
                "key_id": kid,
                "key_type": "signing",
                "algorithm": kp["algorithm"],
                "purpose": purpose,
                "public_key": kp["public_key"],
                "secret_key": kp["secret_key"],
                "status": "active",
                "created_at": datetime.utcnow().isoformat(),
                "user_id": user_id,
            }
            self._persist(kid)
        return self._public_record(kid)

    def create_kem_key(self, purpose: str = "key-encapsulation", *, user_id: str | None = None) -> dict:
        kp = crypto.mlkem_keygen()
        kid = "kem-" + uuid.uuid4().hex[:12]
        with self._lock:
            self._store[kid] = {
                "key_id": kid,
                "key_type": "kem",
                "algorithm": kp["algorithm"],
                "purpose": purpose,
                "public_key": kp["public_key"],
                "secret_key": kp["secret_key"],
                "status": "active",
                "created_at": datetime.utcnow().isoformat(),
                "user_id": user_id,
            }
            self._persist(kid)
        return self._public_record(kid)

    def _public_record(self, kid: str) -> dict:
        k = self._store[kid]
        return {kk: v for kk, v in k.items() if kk not in ("secret_key",)}

    def sign(self, key_id: str, message: str, *, user_id: str | None = None) -> dict:
        import base64
        k = self._get_active(key_id, "signing", user_id=user_id)
        sig = crypto.mldsa_sign(k["secret_key"], message)
        return {
            "key_id": key_id,
            "signature": base64.urlsafe_b64encode(sig).decode(),
            "algorithm": "ML-DSA-65",
        }

    def verify(self, key_id: str, message: str, signature_b64: str, *,
           user_id: str | None = None) -> dict:
        import base64
        k = self._get_active(key_id, "signing", user_id=user_id)
        ok = crypto.mldsa_verify(k["public_key"], message, base64.urlsafe_b64decode(signature_b64.encode()))
        return {"valid": bool(ok), "key_id": key_id}

    def encapsulate(self, key_id: str, *, user_id: str | None = None) -> dict:
        k = self._get_active(key_id, "kem", user_id=user_id)
        encaps = crypto.mlkem_encapsulate(k["public_key"])
        # The shared secret is a function of the secret key, so it is not
        # returned to the caller; only the KEM ciphertext is.
        return {kk: v for kk, v in encaps.items() if kk != "shared_secret"}

    def decapsulate(self, key_id: str, ciphertext_b64: str, *,
                   user_id: str | None = None) -> dict:
        k = self._get_active(key_id, "kem", user_id=user_id)
        return {"shared_secret": crypto.mlkem_decapsulate(k["secret_key"], ciphertext_b64)}

    def encrypt_with_key(self, key_id: str, plaintext: str, *,
                       user_id: str | None = None) -> dict:
        """Hybrid-seal ``plaintext``: ML-KEM-768 KEM + AES-256-GCM.

        The single encapsulation is what makes the round trip possible, so the
        KEM ciphertext travels with the sealed payload and decapsulation
        recovers the same shared secret on the far side.
        """
        k = self._get_active(key_id, "kem", user_id=user_id)
        encaps = crypto.mlkem_encapsulate(k["public_key"])
        sealed = crypto.encrypt_data(encaps["shared_secret"], plaintext)
        return {
            "key_id": key_id,
            "kem_algorithm": encaps["algorithm"],
            "kem_ciphertext": encaps["ciphertext"],
            "algorithm": sealed["algorithm"],
            "key_derivation": sealed["key_derivation"],
            "nonce": sealed["nonce"],
            "ciphertext": sealed["ciphertext"],
            "tag": sealed["tag"],
        }

    def decrypt_with_key(
        self, key_id: str, kem_ciphertext: str, nonce: str, ciphertext: str, tag: str,
        *, user_id: str | None = None,
    ) -> dict:
        """Open a payload from :meth:`encrypt_with_key`.

        Recovers the shared secret by decapsulating the KEM ciphertext that was
        produced alongside the payload. The previous implementation
        encapsulated a *fresh* secret here and tried to decrypt with it, so it
        could never succeed.
        """
        k = self._get_active(key_id, "kem", user_id=user_id)
        shared_secret = crypto.mlkem_decapsulate(k["secret_key"], kem_ciphertext)
        plaintext = crypto.decrypt_data(shared_secret, nonce, ciphertext, tag)
        return {"key_id": key_id, "plaintext": plaintext, "algorithm": k["algorithm"]}

    def list_keys(self, *, user_id: str | None = None) -> list[dict]:
        """Public records, optionally narrowed to one owner.

        Without ``user_id`` this returns every key in the process, which is
        correct for an operator view and wrong for a per-user API response.
        """
        records = [k for k in self._store.values() if _visible(k, user_id)]
        rec = sorted(records, key=lambda r: r["created_at"], reverse=True)
        return [self._public_record(k["key_id"]) for k in rec]

    def rotate_key(self, key_id: str, *, user_id: str | None = None) -> dict:
        old = self._store.get(key_id)
        if not old or not _visible(old, user_id):
            raise ValueError("Key not found")
        kid = key_id.replace("sig-", "sig-").replace("kem-", "kem-")
        if old["key_type"] == "signing":
            new_kp = crypto.mldsa_keygen()
        else:
            new_kp = crypto.mlkem_keygen()
        new_kid = old["key_type"][:3] + "-" + uuid.uuid4().hex[:12]
        with self._lock:
            old["status"] = "rotated"
            self._store[new_kid] = {
                "key_id": new_kid,
                "key_type": old["key_type"],
                "algorithm": new_kp["algorithm"],
                "purpose": old["purpose"],
                "public_key": new_kp["public_key"],
                "secret_key": new_kp["secret_key"],
                "status": "active",
                "created_at": datetime.utcnow().isoformat(),
                "rotated_from": key_id,
                "user_id": old.get("user_id"),
            }
            self._persist(new_kid)
            self._persist(key_id)
        return {"old_key": key_id, "new_key": new_kid, "status": "rotated"}

    def revoke_key(self, key_id: str, *, user_id: str | None = None) -> dict:
        k = self._store.get(key_id)
        if not k or not _visible(k, user_id):
            raise ValueError("Key not found")
        k["status"] = "revoked"
        self._persist(key_id)
        return {"key_id": key_id, "status": "revoked"}

    def _get_active(self, key_id: str, key_type: str, *, user_id: str | None = None) -> dict:
        if key_id not in self._store:
            raise ValueError("Key not found")
        k = self._store[key_id]
        if not _visible(k, user_id):
            # Deliberately the same message as a missing key, so a caller cannot
            # probe for the existence of another tenant's key by the error text.
            raise ValueError("Key not found")
        if k["status"] != "active":
            raise ValueError(f"Key is {k['status']}")
        if k["key_type"] != key_type:
            raise ValueError(f"Expected {key_type} key, got {k['key_type']}")
        return k


# module-level singleton shared across requests
key_manager = QuantumKeyManager()