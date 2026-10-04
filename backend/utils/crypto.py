"""Post-quantum cryptography primitives for Lattice.

Backends, in priority order:

1. ``oqs`` (liboqs-python) -- native C implementation. Fastest. Requires the
   liboqs shared library to be present on the machine.
2. ``kyber_py`` + ``dilithium_py`` -- pure-Python ports of the NIST reference
   implementations of FIPS 203 (ML-KEM) and FIPS 204 (ML-DSA).

There is deliberately **no simulated/HMAC fallback**. Producing a signature
labelled ``ML-DSA-65`` that is actually an HMAC-SHA512 tag is worse than
failing loudly, so if no real backend is importable this module raises
:class:`PQCCryptoUnavailable`. Callers can check :func:`backend_info` and
:func:`has_real_pqc` before claiming post-quantum protection.

Symmetric payloads are sealed with AES-256-GCM under an HKDF-SHA256 derivation
of the ML-KEM shared secret, per NIST SP 800-56C.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
from typing import Any

__all__ = [
    "PQCCryptoUnavailable",
    "backend_info",
    "has_real_pqc",
    "mldsa_keygen",
    "mldsa_sign",
    "mldsa_verify",
    "mlkem_keygen",
    "mlkem_encapsulate",
    "mlkem_decapsulate",
    "encrypt_data",
    "decrypt_data",
]

# FIPS 204 caps the context string at 255 bytes. A fixed, application-specific
# context prevents a signature produced by Lattice being replayed as a raw
# ML-DSA signature from some other system.
_MLDSA_CONTEXT = b"lattice-pqc"

MLDSA_ALGORITHM = "ML-DSA-65"
MLKEM_ALGORITHM = "ML-KEM-768"


class PQCCryptoUnavailable(RuntimeError):
    """Raised when no real post-quantum backend could be loaded."""


# ---------------------------------------------------------------------------
# Backend detection
# ---------------------------------------------------------------------------

def _try_oqs() -> Any | None:
    """Import liboqs-python, tolerating its noisy failure modes.

    ``import oqs`` shells out to cmake when the native library is absent, which
    raises ``FileNotFoundError`` (an OSError) or ``SystemExit`` -- neither of
    which an ``except ImportError`` clause would catch. Catch broadly.
    """
    try:
        import oqs  # type: ignore

        oqs.Signature(MLDSA_ALGORITHM)
        oqs.KeyEncapsulation(MLKEM_ALGORITHM)
        return oqs
    except BaseException:  # noqa: BLE001 - see docstring
        return None


def _try_pure_python() -> tuple[Any, Any] | None:
    try:
        from dilithium_py.ml_dsa import ML_DSA_65  # type: ignore
        from kyber_py.ml_kem import ML_KEM_768  # type: ignore
    except BaseException:  # noqa: BLE001
        return None
    return ML_DSA_65, ML_KEM_768


_OQS = _try_oqs()
_PURE = None if _OQS is not None else _try_pure_python()

if _OQS is not None:
    BACKEND = "liboqs (native C)"
elif _PURE is not None:
    BACKEND = "pure-python FIPS 203/204 reference port"
else:
    BACKEND = None


def has_real_pqc() -> bool:
    """True when a genuine ML-KEM/ML-DSA implementation is loaded."""
    return BACKEND is not None


def backend_info() -> dict:
    """Describe the active PQC backend for the API and the pitch deck."""
    return {
        "backend": BACKEND or "unavailable",
        "real_pqc": has_real_pqc(),
        "signature_algorithm": MLDSA_ALGORITHM,
        "signature_standard": "FIPS 204",
        "kem_algorithm": MLKEM_ALGORITHM,
        "kem_standard": "FIPS 203",
        "kdf": "HKDF-SHA256",
        "aead": "AES-256-GCM",
    }


def _require() -> None:
    if BACKEND is None:
        raise PQCCryptoUnavailable(
            "No post-quantum backend available. Install one of:\n"
            "  pip install liboqs-python   # native, requires liboqs shared library\n"
            "  pip install kyber-py dilithium-py   # pure-python FIPS 203/204\n"
            "Lattice refuses to emit simulated signatures."
        )


# ---------------------------------------------------------------------------
# Key encoding helpers
# ---------------------------------------------------------------------------

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode()


def _from_b64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data.encode())


def _make_tag(kind: str, material: bytes) -> str:
    return f"lattice:{kind}:{_b64(material)}"


def _split_tag(tag: str) -> tuple[str, bytes]:
    kind, b64 = tag.split(":", 2)[1:]
    return kind, _from_b64(b64)


def key_bytes(tag: str) -> bytes:
    """Return the raw key material from a tagged key.

    Tagged keys look like ``lattice:mlkem-pub:<base64url>``. Anything that needs
    the actual bytes -- exporting a public key, or checking an object against the
    sizes in FIPS 203/204 -- must strip the tag first. Note that
    :func:`unb64u` cannot be used for this: base64 decoding the whole tagged
    string silently returns plausible-looking garbage, because the literal
    ``lattice`` in the prefix is itself valid base64.
    """
    return _split_tag(tag)[1]


def key_kind(tag: str) -> str:
    """The ``mlkem-pub`` / ``mldsa-sec`` style discriminator of a tagged key."""
    return _split_tag(tag)[0]


# ---------------------------------------------------------------------------
# ML-DSA-65 digital signatures (FIPS 204)
# ---------------------------------------------------------------------------

def mldsa_keygen() -> dict:
    """Generate an ML-DSA-65 signing key pair."""
    _require()
    if _OQS is not None:
        signer = _OQS.Signature(MLDSA_ALGORITHM)
        public_key = signer.generate_keypair()
        secret_key = signer.export_secret_key()
        signer.free()
    else:
        public_key, secret_key = _PURE[0].keygen()  # type: ignore[index]
    return {
        "algorithm": MLDSA_ALGORITHM,
        "standard": "FIPS 204",
        "backend": BACKEND,
        "public_key": _make_tag("mldsa-pub", public_key),
        "secret_key": _make_tag("mldsa-sec", secret_key),
        "public_key_bytes": len(public_key),
        "secret_key_bytes": len(secret_key),
        "nist_security_level": 3,
    }


def mldsa_sign(secret_key_tag: str, message: str, deterministic: bool = False) -> bytes:
    """Sign ``message`` with an ML-DSA-65 secret key.

    ``deterministic=False`` (the default) uses FIPS 204 hedged signing, which
    mixes fresh randomness into every signature.
    """
    _require()
    _, secret_key = _split_tag(secret_key_tag)
    payload = message.encode() if isinstance(message, str) else message
    if _OQS is not None:
        signer = _OQS.Signature(MLDSA_ALGORITHM)
        signer.import_secret_key(secret_key)
        sig = signer.sign(payload, _MLDSA_CONTEXT)
        signer.free()
        return sig
    return _PURE[0].sign(  # type: ignore[index]
        secret_key, payload, _MLDSA_CONTEXT, deterministic=deterministic
    )


def mldsa_verify(
    public_key_tag: str, message: str, signature: bytes, deterministic: bool = False
) -> bool:
    """Verify an ML-DSA-65 signature. Never raises on malformed input."""
    if not has_real_pqc():
        return False
    try:
        _, public_key = _split_tag(public_key_tag)
        payload = message.encode() if isinstance(message, str) else message
        if _OQS is not None:
            verifier = _OQS.Signature(MLDSA_ALGORITHM)
            verifier.import_public_key(public_key)
            ok = verifier.verify(payload, signature, _MLDSA_CONTEXT)
            verifier.free()
            return bool(ok)
        return bool(_PURE[0].verify(public_key, payload, signature, _MLDSA_CONTEXT))  # type: ignore[index]
    except Exception:  # noqa: BLE001 - a malformed key or sig is a failed verify
        return False


# ---------------------------------------------------------------------------
# ML-KEM-768 key encapsulation (FIPS 203)
# ---------------------------------------------------------------------------

def mlkem_keygen() -> dict:
    """Generate an ML-KEM-768 encapsulation key pair."""
    _require()
    if _OQS is not None:
        kem = _OQS.KeyEncapsulation(MLKEM_ALGORITHM)
        public_key = kem.generate_keypair()
        secret_key = kem.export_secret_key()
        kem.free()
    else:
        public_key, secret_key = _PURE[1].keygen()  # type: ignore[index]
    return {
        "algorithm": MLKEM_ALGORITHM,
        "standard": "FIPS 203",
        "backend": BACKEND,
        "public_key": _make_tag("mlkem-pub", public_key),
        "secret_key": _make_tag("mlkem-sec", secret_key),
        "public_key_bytes": len(public_key),
        "secret_key_bytes": len(secret_key),
        "nist_security_level": 3,
    }


def mlkem_encapsulate(public_key_tag: str) -> dict:
    """Encapsulate a fresh 32-byte shared secret against an ML-KEM-768 key."""
    _require()
    _, public_key = _split_tag(public_key_tag)
    if _OQS is not None:
        kem = _OQS.KeyEncapsulation(MLKEM_ALGORITHM)
        kem.import_public_key(public_key)
        ciphertext, shared_secret = kem.encapsulate()
        kem.free()
    else:
        # kyber-py returns (shared_secret, ciphertext) -- the reverse of liboqs.
        shared_secret, ciphertext = _PURE[1].encaps(public_key)  # type: ignore[index]
    return {
        "algorithm": MLKEM_ALGORITHM,
        "ciphertext": _b64(ciphertext),
        "ciphertext_bytes": len(ciphertext),
        "shared_secret": _b64(shared_secret),
        "shared_secret_bytes": len(shared_secret),
    }


def mlkem_decapsulate(secret_key_tag: str, ciphertext_b64: str) -> str:
    """Recover the shared secret from an ML-KEM-768 ciphertext.

    FIPS 203 mandates implicit rejection: a malformed or mismatched ciphertext
    yields a pseudorandom secret rather than an error, so that an attacker
    cannot distinguish a bad ciphertext from a bad key. kyber-py enforces the
    input type check, so genuine input errors still surface.
    """
    _require()
    _, secret_key = _split_tag(secret_key_tag)
    ciphertext = _from_b64(ciphertext_b64)
    if _OQS is not None:
        kem = _OQS.KeyEncapsulation(MLKEM_ALGORITHM)
        kem.import_secret_key(secret_key)
        shared_secret = kem.decapsulate(ciphertext)
        kem.free()
        return _b64(shared_secret)
    return _b64(_PURE[1].decaps(secret_key, ciphertext))  # type: ignore[index]


# ---------------------------------------------------------------------------
# Payload sealing: AES-256-GCM under HKDF-SHA256(ML-KEM shared secret)
# ---------------------------------------------------------------------------

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.hashes import SHA256
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    HAS_AESGCM = True
except ImportError:  # pragma: no cover
    HAS_AESGCM = False


def _derive_aes_key(shared_secret_b64: str) -> bytes:
    """HKDF-SHA256 -> 256-bit AES key (NIST SP 800-56C)."""
    material = _from_b64(shared_secret_b64)
    if not HAS_AESGCM:
        return hashlib.sha256(material).digest()
    return HKDF(
        algorithm=SHA256(), length=32, salt=None, info=b"lattice-aes-256-gcm"
    ).derive(material)


def encrypt_data(shared_secret_b64: str, plaintext: str, aad: bytes | None = None) -> dict:
    """Seal ``plaintext`` under an ML-KEM-negotiated shared secret."""
    _require()
    key = _derive_aes_key(shared_secret_b64)
    nonce = os.urandom(12)
    payload = plaintext.encode() if isinstance(plaintext, str) else plaintext
    if not HAS_AESGCM:
        raise PQCCryptoUnavailable("cryptography is required for AES-256-GCM sealing")
    sealed = AESGCM(key).encrypt(nonce, payload, aad)
    return {
        "algorithm": "AES-256-GCM",
        "key_derivation": "HKDF-SHA256",
        "ciphertext": _b64(sealed[:-16]),
        "nonce": _b64(nonce),
        "tag": _b64(sealed[-16:]),
    }


def decrypt_data(
    shared_secret_b64: str,
    nonce_b64: str,
    ciphertext_b64: str,
    tag_b64: str,
    aad: bytes | None = None,
) -> str:
    """Open an AES-256-GCM payload. Raises InvalidTag if tampered."""
    _require()
    key = _derive_aes_key(shared_secret_b64)
    if not HAS_AESGCM:
        raise PQCCryptoUnavailable("cryptography is required for AES-256-GCM sealing")
    sealed = _from_b64(ciphertext_b64) + _from_b64(tag_b64)
    return AESGCM(key).decrypt(_from_b64(nonce_b64), sealed, aad).decode()


# ---------------------------------------------------------------------------
# Small helpers used by the SDK's PQC-bound JWT
# ---------------------------------------------------------------------------

def b64u(data: bytes) -> str:
    return _b64(data)


def unb64u(data: str) -> bytes:
    return _from_b64(data)


def constant_time_eq(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
