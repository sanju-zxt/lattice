"""Lattice SDK — PQC primitives exposed via REST.

Wrapper around utils.crypto (ML-DSA-65 signing, ML-KEM-768 KEM) with the
liboqs real-crypto / simulation fallback handled transparently.
"""
import json
import time
from utils import crypto


class LatticeSDK:
    """Client-side PQC API: keys, signing, KEM, encryption, JWT."""

    def keygen(self, key_type: str = "signing"):
        if key_type == "kem":
            return crypto.mlkem_keygen()
        return crypto.mldsa_keygen()

    def sign(self, secret_key_tag: str, message: str) -> dict:
        import base64
        sig = crypto.mldsa_sign(secret_key_tag, message)
        return {
            "signature": base64.urlsafe_b64encode(sig).decode(),
            "algorithm": "ML-DSA-65",
            "message": message,
        }

    def verify(self, public_key_tag: str, message: str, signature_b64: str) -> dict:
        import base64
        sig = base64.urlsafe_b64decode(signature_b64.encode())
        ok = crypto.mldsa_verify(public_key_tag, message, sig)
        return {"valid": bool(ok), "algorithm": "ML-DSA-65"}

    def kem_keygen(self):
        return crypto.mlkem_keygen()

    def encapsulate(self, public_key_tag: str) -> dict:
        return crypto.mlkem_encapsulate(public_key_tag)

    def decapsulate(self, secret_key_tag: str, ciphertext_b64: str) -> dict:
        return {"shared_secret": crypto.mlkem_decapsulate(secret_key_tag, ciphertext_b64)}

    def encrypt_data(self, shared_secret_b64: str, plaintext: str) -> dict:
        return crypto.encrypt_data(shared_secret_b64, plaintext)

    def decrypt_data(self, shared_secret_b64: str, nonce: str, ciphertext: str, tag: str) -> dict:
        return {"plaintext": crypto.decrypt_data(shared_secret_b64, nonce, ciphertext, tag)}

    # -- PQC-bound JWT ----------------------------------------------------
    def jwt_sign(self, secret_key_tag: str, claims: dict) -> str:
        import base64
        header = {"alg": "ML-DSA-65", "typ": "JWT"}
        enc_header = base64.urlsafe_b64encode(json.dumps(header).encode()).rstrip(b"=").decode()
        enc_claims = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
        signing_input = f"{enc_header}.{enc_claims}"
        sig = crypto.mldsa_sign(secret_key_tag, signing_input)
        return f"{signing_input}.{base64.urlsafe_b64encode(sig).rstrip(b'=').decode()}"

    def jwt_verify(self, public_key_tag: str, token: str) -> dict:
        import base64
        try:
            header_b64, claims_b64, sig_b64 = token.split(".")
            signing_input = f"{header_b64}.{claims_b64}"
            sig = base64.urlsafe_b64decode(sig_b64 + "=" * (-len(sig_b64) % 4))
            ok = crypto.mldsa_verify(public_key_tag, signing_input, sig)
            claims = json.loads(base64.urlsafe_b64decode(claims_b64 + "=" * (-len(claims_b64) % 4)))
            return {"valid": bool(ok), "claims": claims}
        except Exception as e:
            return {"valid": False, "error": str(e)}