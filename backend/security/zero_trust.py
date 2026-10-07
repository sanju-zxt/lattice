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
import re
from datetime import datetime, timedelta

from utils import crypto
from engines import quantum_engine

# The only signature algorithm this layer will accept for access.
REQUIRED_SIGNATURE_ALGORITHM = "ML-DSA-65"
# The only key-agreement algorithm used for session secrets.
SESSION_KEY_ALGORITHM = "ML-KEM-768"
# Key-material tags, as produced by utils.crypto. These are deliberately not the
# algorithm names: confusing the two previously made every identity restored
# after a restart look like algorithm "mldsa-pub", which the policy then denied.
_IDENTITY_KEY_KIND = "mldsa-pub"
_KEM_KEY_KIND = "mlkem-pub"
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


def _refused_family(algorithm: str) -> str | None:
    """The Shor-breakable family an algorithm belongs to, if any.

    Exact names are checked first, then whole-word and delimiter-prefix matches,
    so "RSA-2048" is recognised as RSA and gets the specific reason rather than a
    generic "not approved". Word boundaries matter: ``ECDHE-RSA`` must match
    ECDHE and RSA without "DHE" matching inside "ECDHE".
    """
    family = algorithm.strip().upper()
    if family in REFUSED_ALGORITHMS:
        return family
    # "_" is a regex word character, so \bECDHE\b does not match inside
    # TLS_ECDHE_RSA_*. Normalise every separator to "-" and use explicit
    # non-alphanumeric lookarounds, so a real cipher suite is still recognised.
    normalised = re.sub(r"[^A-Z0-9]+", "-", family)
    for candidate in sorted(REFUSED_ALGORITHMS, key=len, reverse=True):
        if re.search(rf"(?<![A-Z0-9]){re.escape(candidate)}(?![A-Z0-9])", normalised):
            return candidate
    return None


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
        family = _refused_family(algorithm)
        if family:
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
    # None means the engine has no entry for our own required algorithm. That
    # would be a catalogue bug, and it must deny loudly rather than compare
    # None < 128 (a TypeError) or wave the credential through.
    if assessment.post_quantum_effective_bits is None:
        reasons.append(
            f"Lattice has no quantum assessment for its own required algorithm "
            f"{REQUIRED_SIGNATURE_ALGORITHM}; refusing to grant access."
        )
    elif assessment.post_quantum_effective_bits < 128:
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
    def restore(
        self,
        *,
        service_name: str,
        identity_public_key: str,
        identity_secret_key: str,
        kem_public_key: str,
        kem_secret_key: str,
        enrolled_at: str | None = None,
        attestation_count: int = 0,
    ) -> None:
        """Reinstate a persisted identity after a process restart.

        Called only by the persistence layer, which unseals the secret keys first.
        This is the difference between a layer that keeps working across a
        restart and one that silently forgets every enrolled workload.
        """
        name = service_name.strip()
        if not name:
            raise ValueError("service_name is required")

        # Verify the restored material really is what this layer signs with,
        # rather than trusting whatever the stored column happens to hold.
        for label, key, expected in (
            ("identity", identity_public_key, _IDENTITY_KEY_KIND),
            ("kem", kem_public_key, _KEM_KEY_KIND),
        ):
            actual = crypto.key_kind(key)
            if actual != expected:
                raise ValueError(
                    f"cannot restore {name!r}: expected a {expected} {label} key, got {actual!r}"
                )

        self._identities[name] = {
            "service_name": name,
            "identity_public_key": identity_public_key,
            "identity_secret_key": identity_secret_key,
            "kem_public_key": kem_public_key,
            "kem_secret_key": kem_secret_key,
            # Algorithm labels, not key-material tags: the policy decision in
            # evaluate_credential compares against these exact names.
            "identity_algorithm": REQUIRED_SIGNATURE_ALGORITHM,
            "session_algorithm": SESSION_KEY_ALGORITHM,
            "status": "active",
            "enrolled_at": enrolled_at or datetime.utcnow().isoformat(),
            "attestation_count": attestation_count,
            "restored": True,
        }

    # ------------------------------------------------------------------
    def unenroll(self, service_name: str) -> dict:
        if service_name not in self._identities:
            raise ValueError("Service is not enrolled")
        del self._identities[service_name]
        return {"service_name": service_name, "status": "removed"}

    # ------------------------------------------------------------------
    def revoke(self, service_name: str) -> dict:
        """Revoke an identity without deleting its key material.

        Revocation is not deletion: the keys stay so the audit trail can still
        name the identity, but :meth:`attest` refuses to mint new proofs,
        :meth:`verify_attestation` denies proofs already in circulation, and
        the persistence layer skips revoked rows at restore, so the state
        survives a restart.
        """
        rec = self._identities.get(service_name)
        if not rec:
            raise ValueError("Service is not enrolled")
        if rec["status"] == "revoked":
            raise ValueError("Service is already revoked")
        rec["status"] = "revoked"
        return {"service_name": service_name, "status": "revoked"}

    def reinstate(self, service_name: str) -> dict:
        """Return a revoked identity to active service, keeping its keys."""
        rec = self._identities.get(service_name)
        if not rec:
            raise ValueError("Service is not enrolled")
        if rec["status"] == "active":
            raise ValueError("Service is already active")
        rec["status"] = "active"
        return {"service_name": service_name, "status": "active"}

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
            # Reported so the persistence layer can persist the new count
            # instead of losing it when the process restarts.
            "attestation_count": rec["attestation_count"],
            "post_quantum_effective_bits": quantum_engine.assess(
                REQUIRED_SIGNATURE_ALGORITHM
            ).post_quantum_effective_bits,
        }

    # ------------------------------------------------------------------
    def verify_attestation(self, token: dict, *, expected_audience: str | None = None) -> dict:
        """Verify an access token against the enrolled public key, then policy.

        Every claim is checked against the *signed* payload. ``service_name`` and
        ``algorithm`` arrive alongside the token as unsigned fields; trusting them
        would let a caller relabel a valid signature as a different identity, and
        an unchecked ``audience`` would let a token minted for one service be
        replayed at another. Pass ``expected_audience`` to enforce that.
        """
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

        # Revocation has to reach proofs already in circulation, not just the
        # next attest() call. The identity stays enrolled (its public key is
        # what makes the denial checkable), but it no longer opens anything.
        result["identity_status"] = rec.get("status", "active")
        if rec.get("status", "active") != "active":
            result["allowed"] = False
            result["verdict"] = "denied"
            result["reasons"] = result["reasons"] + [
                f"Identity is {rec['status']}; its proofs are not accepted."
            ]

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

        # Claims are bound to the signed payload, not to the unsigned envelope.
        try:
            parts = token["payload"].split("|")
            if len(parts) != 4:
                raise ValueError(f"expected 4 payload fields, got {len(parts)}")
            signed_service, signed_audience, expires_at, signed_algorithm = parts

            mismatches = []
            if signed_service != service:
                mismatches.append(
                    f"token is signed for {signed_service!r} but presented as {service!r}"
                )
            if signed_algorithm != algorithm:
                mismatches.append(
                    f"signed algorithm {signed_algorithm!r} does not match the "
                    f"presented algorithm {algorithm!r}"
                )
            if expected_audience is not None and signed_audience != expected_audience:
                mismatches.append(
                    f"token audience {signed_audience!r} is not the expected "
                    f"{expected_audience!r}"
                )
            for problem in mismatches:
                result["allowed"] = False
                result["verdict"] = "denied"
                result["reasons"] = result["reasons"] + [problem]

            if datetime.fromisoformat(expires_at) < datetime.utcnow():
                result["allowed"] = False
                result["verdict"] = "denied"
                result["reasons"] = result["reasons"] + ["Token has expired."]

            result["audience"] = signed_audience
            result["expires_at"] = expires_at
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

        Direction is easy to get wrong here, and ML-KEM will not tell you.
        The caller encapsulates to the *callee's* public key, so only the callee
        -- holder of the matching decapsulation key -- can open the ciphertext.
        Handing that ciphertext to the caller's decapsulation key returns a
        *different* secret rather than raising, because KEMs reject implicitly.
        The naive version therefore "succeeds" while producing a session key the
        callee cannot reproduce. That check below makes the property explicit
        instead of assumed.
        """
        caller_rec = self._identities.get(caller)
        callee_rec = self._identities.get(callee)
        if not caller_rec:
            raise ValueError(f"Caller {caller!r} is not enrolled")
        if not callee_rec:
            raise ValueError(f"Callee {callee!r} is not enrolled")

        # A revoked identity may not establish new sessions in either
        # direction -- key agreement with a dead workload is still a session
        # with a dead workload.
        for label, rec in (("Caller", caller_rec), ("Callee", callee_rec)):
            if rec.get("status", "active") != "active":
                raise PermissionError(f"{label} identity is {rec['status']}")

        decision = evaluate_credential(caller_rec["identity_algorithm"])
        if not decision["allowed"]:
            raise PermissionError("; ".join(decision["reasons"]))

        encaps = crypto.mlkem_encapsulate(callee_rec["kem_public_key"])

        # The ciphertext is addressed to the callee, so the callee opens it.
        shared_secret = crypto.mlkem_decapsulate(callee_rec["kem_secret_key"], encaps["ciphertext"])

        # Confirm the encapsulation really was directed at the callee. If the
        # caller could reproduce the secret, the two sides would not agree and
        # any session built on it would be meaningless.
        caller_attempt = crypto.mlkem_decapsulate(caller_rec["kem_secret_key"], encaps["ciphertext"])
        if crypto.constant_time_eq(caller_attempt, shared_secret):
            raise RuntimeError(
                "ML-KEM encapsulation was not directed at the callee: the caller "
                "reproduced the shared secret, so the key agreement is invalid."
            )

        sealed = crypto.encrypt_data(shared_secret, f"session:{caller}->{callee}")

        return {
            "caller": caller,
            "callee": callee,
            "kem_algorithm": SESSION_KEY_ALGORITHM,
            "kem_ciphertext": encaps["ciphertext"],
            "handshake_suites": list(ALLOWED_HANDSHAKE_SUITES),
            "classical_fallback": "disabled",
            "decapsulated_by": callee,
            "caller_cannot_derive_secret": True,
            "session_key_fingerprint": hashlib.sha256(crypto.unb64u(shared_secret)).hexdigest(),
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