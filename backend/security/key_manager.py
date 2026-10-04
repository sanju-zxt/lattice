"""Lattice KMS — key lifecycle management (in-memory for MVP).

Real deployments persist keys in an HSM / AWS KMS / Azure Key Vault. Here we
keep a process-local keystore keyed by UUID; the API layer persists metadata
in PostgreSQL while secrets stay memory-only.
"""
import uuid
import threading
from datetime import datetime
from utils import crypto


class QuantumKeyManager:
    def __init__(self):
        self._store: dict[str, dict] = {}
        self._lock = threading.Lock()

    def create_signing_key(self, purpose: str = "general") -> dict:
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
            }
        return self._public_record(kid)

    def create_kem_key(self, purpose: str = "key-encapsulation") -> dict:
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
            }
        return self._public_record(kid)

    def _public_record(self, kid: str) -> dict:
        k = self._store[kid]
        return {kk: v for kk, v in k.items() if kk not in ("secret_key",)}

    def sign(self, key_id: str, message: str) -> dict:
        import base64
        k = self._get_active(key_id, "signing")
        sig = crypto.mldsa_sign(k["secret_key"], message)
        return {
            "key_id": key_id,
            "signature": base64.urlsafe_b64encode(sig).decode(),
            "algorithm": "ML-DSA-65",
        }

    def verify(self, key_id: str, message: str, signature_b64: str) -> dict:
        import base64
        k = self._get_active(key_id, "signing")
        ok = crypto.mldsa_verify(k["public_key"], message, base64.urlsafe_b64decode(signature_b64.encode()))
        return {"valid": bool(ok), "key_id": key_id}

    def encapsulate(self, key_id: str) -> dict:
        k = self._get_active(key_id, "kem")
        encaps = crypto.mlkem_encapsulate(k["public_key"])
        # The shared secret is a function of the secret key, so it is not
        # returned to the caller; only the KEM ciphertext is.
        return {kk: v for kk, v in encaps.items() if kk != "shared_secret"}

    def decapsulate(self, key_id: str, ciphertext_b64: str) -> dict:
        k = self._get_active(key_id, "kem")
        return {"shared_secret": crypto.mlkem_decapsulate(k["secret_key"], ciphertext_b64)}

    def encrypt_with_key(self, key_id: str, plaintext: str) -> dict:
        """Hybrid-seal ``plaintext``: ML-KEM-768 KEM + AES-256-GCM.

        The single encapsulation is what makes the round trip possible, so the
        KEM ciphertext travels with the sealed payload and decapsulation
        recovers the same shared secret on the far side.
        """
        k = self._get_active(key_id, "kem")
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
        self, key_id: str, kem_ciphertext: str, nonce: str, ciphertext: str, tag: str
    ) -> dict:
        """Open a payload from :meth:`encrypt_with_key`.

        Recovers the shared secret by decapsulating the KEM ciphertext that was
        produced alongside the payload. The previous implementation
        encapsulated a *fresh* secret here and tried to decrypt with it, so it
        could never succeed.
        """
        k = self._get_active(key_id, "kem")
        shared_secret = crypto.mlkem_decapsulate(k["secret_key"], kem_ciphertext)
        plaintext = crypto.decrypt_data(shared_secret, nonce, ciphertext, tag)
        return {"key_id": key_id, "plaintext": plaintext, "algorithm": k["algorithm"]}

    def list_keys(self) -> list[dict]:
        rec = sorted(self._store.values(), key=lambda r: r["created_at"], reverse=True)
        return [self._public_record(k["key_id"]) for k in rec]

    def rotate_key(self, key_id: str) -> dict:
        old = self._store.get(key_id)
        if not old:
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
            }
        return {"old_key": key_id, "new_key": new_kid, "status": "rotated"}

    def revoke_key(self, key_id: str) -> dict:
        k = self._store.get(key_id)
        if not k:
            raise ValueError("Key not found")
        k["status"] = "revoked"
        return {"key_id": key_id, "status": "revoked"}

    def _get_active(self, key_id: str, key_type: str) -> dict:
        if key_id not in self._store:
            raise ValueError("Key not found")
        k = self._store[key_id]
        if k["status"] != "active":
            raise ValueError(f"Key is {k['status']}")
        if k["key_type"] != key_type:
            raise ValueError(f"Expected {key_type} key, got {k['key_type']}")
        return k


# module-level singleton shared across requests
key_manager = QuantumKeyManager()