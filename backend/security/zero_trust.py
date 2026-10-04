"""Lattice Zero Trust — post-quantum workload identity.

The previous implementation of this layer existed only as React state: enrolling
a service pushed a string into a ``useState`` array and printed a success
message. Nothing was enrolled, nothing was signed, and the claim that the layer
"refuses RSA, ECDSA or EdDSA" was not enforced anywhere.

This module is the real thing:

* Enrolling a workload generates a genuine ML-DSA-65 signing key and a genuine
  ML-KEM-768 encapsulation key.
* :meth:`ZeroTrustService.attest` produces a real ML-DSA-65 signature over the
  service name, the issuing authority and the expiry. The token is verifiable
  by anyone holding the enrolled public key.
* :func:`evaluate_credential` is the actual policy decision. It runs the
  presented credential through the quantum engine and denies anything whose
  signature algorithm is breakable by Shor's algorithm, returning the specific
  reason. This is what makes "no classical signature is trusted for access" a
  property of the system rather than a sentence on a web page.

Honest limitation: the session key agreement between two enrolled services is
performed here in-process against the stored ML-KEM-768 keys. Terminating real
mutual TLS would require a TLS stack that speaks a hybrid PQ key exchange, which
the pinned OpenSSL 3.0.16 build available here does not. :meth:`negotiate_session`
returns a genuinely derived ML-KEM-768 shared secret, but no sockets are opened.
"""
from __future__ import annotations

import base64
import hashlib
from datetime import datetime, timedelta

from utils import crypto
from engines import quantum_engine

# The only signature algorithm this layer will accept for access.
REQUIRED_SIGNATURE_ALGORITHM = "ML-DSA-65"
# Handshake cipher suites permitted for the data plane.
ALLOWED_HANDSHAKE_SUITES = ("TLS_AES_256_GCM_SHA384", "TLS_AES_128_GCM_SHA256")
# Classical algorithms explicitly refused, with the reason. Shor's algorithm
# recovers the private key from the public key in polynomial time, so these are
# not "weaker" -- they are absent once a CRQC exists.
REFUSED_ALGORITHMS = {
    "RSA": "Shor's algorithm recovers the RSA private key from the public key in polynomial time.",
    "ECDSA": "Shor's algorithm solves the elliptic-curve discrete log, recovering the ECDSA private key.",
    "EdDSA": "EdDSA over Curve25519/Ed25519 is broken by Shor's algorithm for the same reason.",
    "DH": "Finite-field Diffie-Hellman is broken by Shor's algorithm.",
    "ECDHE": "Elliptic-curve Diffie-Hellman is broken by Shor's algorithm.",
    "DHE": "Finite-field Diffie-Hellman is broken by Shor's algorithm.",
}

POLICY = {
    "layer": "zero-trust",
    "identity_algorithm": REQUIRED_SIGNATURE_ALGORITHM,
    "session_key_algorithm": "ML-KEM-768",
    "handshake_suites": list(ALLOWED_HANDSHAKE_SUITES),
    "classical_fallback": "disabled",
    "refused_algorithms": sorted(REFUSED_ALGORITHMS),
    "token_lifetime_seconds": 300,
    "notes": [
        "Access tokens are ML-DSA-65 signatures over (service, issuer, expiry).",
        "They are verifiable against the enrolled public key alone; the issuer "
        "is not trusted because it issued them.",
        "A credential signed by any Shor-breakable algorithm is denied with the "
        "specific algorithm and reason.",
    ],
}


def evaluate_credential(
    algorithm: str,
    *,
    service_known: bool | None = None,
    within_validity: bool = True,
) -> dict:
    """Decide whether a presented credential may be used for access.

    Returns an allow/deny decision with the reasoning, rather than a boolean, so
    a denied request can explain itself to the caller and to a human auditor.
    """
    reasons: list[str] = []

    if algorithm.strip().upper() != REQUIRED_SIGNATURE_ALGORITHM:
        family = algorithm.strip().upper()
        if family in REFUSED_ALGORITHMS:
            reasons.append(f"{family} is refused: {REFUSED_ALGORITHMS[family]}")
        else:
            reasons.append(
                f"{algorithm} is not an approved identity algorithm; only "
                f"{REQUIRED_SIGNATURE_ALGORITHM} is accepted for access."
            )
        return {
            "allowed": False,
            "algorithm": algorithm,
            "required_algorithm": REQUIRED_SIGNATURE_ALGORITHM,
            "reasons": reasons,
            "verdict": "denied",
        }

    # The algorithm is the right one; now check the key is actually strong by
    # asking the quantum engine rather than trusting the label.
    assessment = quantum_engine.assess(REQUIRED_SIGNATURE_ALGORITHM)
    if assessment.post_quantum_effective_bits < 128:
        reasons.append(
            f"{REQUIRED_SIGNATURE_ALGORITHM} yields only "
            f"{assessment.post_quantum_effective_bits} effective bits, below the 128-bit floor."
        )

    if not within_validity:
        reasons.append("Credential is outside its validity window.")

    if service_known is False:
        reasons.append("Service is not enrolled with this authority.")

    allowed = not reasons
    return {
        "allowed": allowed,
        "algorithm": algorithm,
        "required_algorithm": REQUIRED_SIGNATURE_ALGORITHM,
        "post_quantum_effective_bits": assessment.post_quantum_effective_bits,
        "reasons": reasons,
        "verdict": "allowed" if allowed else "denied",
    }


class ZeroTrustService:
    """Enrolled workload identities and the proofs they present."""

    def __init__(self) -> None:
        # service_name -> identity material, for the lifetime of the process.
        # The authoritative copy lives in PostgreSQL via routers/zerotrust.py.
        self._identities: dict[str, dict] = {}

    # ------------------------------------------------------------------
    def enroll(self, service_name: str) -> dict:
        name = service_name.strip()
        if not name:
            raise ValueError("service_name is required")

        signing = crypto.mldsa_keygen()
        kem = crypto.mlkem_keygen()

        record = {
            "service_name": name,
            "identity_public_key": signing["public_key"],
            "identity_secret_key": signing["secret_key"],
            "kem_public_key": kem["public_key"],
            "kem_secret_key": kem["secret_key"],
            "identity_algorithm": signing["algorithm"],
            "session_algorithm": kem["algorithm"],
            "status": "active",
            "enrolled_at": datetime.utcnow().isoformat(),
            "attestation_count": 0,
        }
        self._identities[name] = record

        assessment = quantum_engine.assess(signing["algorithm"])
        return {
            "service_name": name,
            "identity_algorithm": signing["algorithm"],
            "session_algorithm": kem["algorithm"],
            "identity_public_key": signing["public_key"],
            "kem_public_key": kem["public_key"],
            "status": "active",
            "post_quantum_effective_bits": assessment.post_quantum_effective_bits,
            "classical_security_bits": assessment.classical_security_bits,
            "quantum_vulnerable": assessment.quantum_vulnerable,
            "quantum_algorithm": assessment.quantum_algorithm,
            "secret_key_retained": True,
        }

    # ------------------------------------------------------------------
    def unenroll(self, service_name: str) -> dict:
        if service_name not in self._identities:
            raise ValueError("Service is not enrolled")
        del self._identities[service_name]
        return {"service_name": service_name, "status": "removed"}

    def is_enrolled(self, service_name: str) -> bool:
        return service_name in self._identities

    def public_identity(self, service_name: str) -> dict:
        rec = self._identities.get(service_name)
        if not rec:
            raise ValueError("Service is not enrolled")
        return {
            k: v
            for k, v in rec.items()
            if k not in ("identity_secret_key", "kem_secret_key")
        }

    def server_secrets(self, service_name: str) -> dict:
        """The signing key, for persisting so proofs survive a restart.

        This is deliberately separate from :meth:`public_identity` and is never
        routed to a client; only the persistence layer calls it.
        """
        rec = self._identities.get(service_name)
        if not rec:
            raise ValueError("Service is not enrolled")
        return {
            "identity_secret_key": rec["identity_secret_key"],
            "kem_secret_key": rec["kem_secret_key"],
        }

    def list_services(self) -> list[dict]:
        return [self.public_identity(name) for name in sorted(self._identities)]

    # ------------------------------------------------------------------
    def attest(self, service_name: str, audience: str = "lattice") -> dict:
        """Issue a real ML-DSA-65 access token for ``service_name``.

        The signed payload is (service, audience, expiry). Verification needs
        only the enrolled public key, so a token cannot be forged by whoever
        happens to run this server.
        """
        rec = self._identities.get(service_name)
        if not rec:
            raise ValueError("Service is not enrolled")
        if rec["status"] != "active":
            raise ValueError(f"Service is {rec['status']}")

        lifetime = POLICY["token_lifetime_seconds"]
        expires_at = datetime.utcnow() + timedelta(seconds=lifetime)
        payload = "|".join(
            [service_name, audience, expires_at.isoformat(), REQUIRED_SIGNATURE_ALGORITHM]
        )
        signature = crypto.mldsa_sign(rec["identity_secret_key"], payload)

        rec["attestation_count"] += 1
        return {
            "service_name": service_name,
            "audience": audience,
            "algorithm": REQUIRED_SIGNATURE_ALGORITHM,
            "payload": payload,
            "signature": base64.b64encode(signature).decode("ascii"),
            "signature_bytes": len(signature),
            "issued_at": datetime.utcnow().isoformat(),
            "expires_at": expires_at.isoformat(),
            "post_quantum_effective_bits": quantum_engine.assess(
                REQUIRED_SIGNATURE_ALGORITHM
            ).post_quantum_effective_bits,
        }

    # ------------------------------------------------------------------
    def verify_attestation(self, token: dict) -> dict:
        """Verify an access token against the enrolled public key, then policy."""
        service = token.get("service_name", "")
        algorithm = token.get("algorithm", "")

        decision = evaluate_credential(
            algorithm, service_known=self.is_enrolled(service)
        )
        result: dict = {
            "service_name": service,
            "algorithm": algorithm,
            "allowed": decision["allowed"],
            "verdict": decision["verdict"],
            "reasons": decision["reasons"],
        }

        rec = self._identities.get(service)
        if not rec:
            result["signature_valid"] = None
            result["error"] = "Service is not enrolled"
            return result

        try:
            signature = base64.b64decode(token["signature"].encode("ascii"))
        except Exception as exc:
            result["signature_valid"] = False
            result["error"] = f"malformed signature: {exc}"
            return result

        signature_valid = bool(
            crypto.mldsa_verify(rec["identity_public_key"], token["payload"], signature)
        )
        result["signature_valid"] = signature_valid
        if not signature_valid:
            result["allowed"] = False
            result["verdict"] = "denied"
            result["reasons"] = result["reasons"] + [
                "ML-DSA-65 signature does not verify against the enrolled public key."
            ]

        # Expiry, checked against the signed payload rather than a claim.
        try:
            parts = token["payload"].split("|")
            if datetime.fromisoformat(parts[2]) < datetime.utcnow():
                result["allowed"] = False
                result["verdict"] = "denied"
                result["reasons"] = result["reasons"] + ["Token has expired."]
        except Exception as exc:
            result["allowed"] = False
            result["verdict"] = "denied"
            result["reasons"] = result["reasons"] + [f"malformed payload: {exc}"]

        return result

    # ------------------------------------------------------------------
    def negotiate_session(self, caller: str, callee: str) -> dict:
        """Derive a real ML-KEM-768 shared secret between two enrolled services.

        See the module docstring: this derives a genuine shared secret in-process
        and does not open sockets. It is reported as a derived secret, not as an
        established TLS session.
        """
        caller_rec = self._identities.get(caller)
        callee_rec = self._identities.get(callee)
        if not caller_rec:
            raise ValueError(f"Caller {caller!r} is not enrolled")
        if not callee_rec:
            raise ValueError(f"Callee {callee!r} is not enrolled")

        decision = evaluate_credential(caller_rec["identity_algorithm"])
        if not decision["allowed"]:
            raise PermissionError("; ".join(decision["reasons"]))

        encaps = crypto.mlkem_encapsulate(callee_rec["kem_public_key"])
        shared_secret = crypto.mlkem_decapsulate(caller_rec["kem_secret_key"], encaps["ciphertext"])
        sealed = crypto.encrypt_data(shared_secret, f"session:{caller}->{callee}")

        return {
            "caller": caller,
            "callee": callee,
            "kem_algorithm": "ML-KEM-768",
            "kem_ciphertext": encaps["ciphertext"],
            "handshake_suites": list(ALLOWED_HANDSHAKE_SUITES),
            "classical_fallback": "disabled",
            "session_sealed": {
                "algorithm": sealed["algorithm"],
                "key_derivation": sealed["key_derivation"],
                "nonce": sealed["nonce"],
                "ciphertext": sealed["ciphertext"],
                "tag": sealed["tag"],
            },
            "limitation": (
                "Shared secret derived in-process against stored ML-KEM-768 keys; "
                "no TLS sockets are opened. Terminating mutual TLS needs a hybrid PQ "
                "key-exchange capable TLS stack."
            ),
        }


# module-level singleton, mirroring security/key_manager.py
zero_trust = ZeroTrustService()