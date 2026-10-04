"""Lattice Certificate Authority — real X.509 with a post-quantum attestation.

What this module actually produces, precisely:

* A **real X.509 v3 certificate**, DER/PEM encoded, built and signed with
  ``cryptography.x509``. It parses in OpenSSL, ``certutil`` and any TLS library.
* The X.509 signature algorithm is **ECDSA P-256**. That is *not* quantum-safe,
  and this module does not pretend otherwise: ``cryptography`` 41.x has no
  ML-DSA signature algorithm, so an ML-DSA-signed X.509 cannot be produced here.
* Because of that, every issued certificate additionally carries a genuine
  **ML-DSA-65 (FIPS 204) signature over the certificate's DER bytes**. That
  signature *is* quantum-resistant: an adversary with a Shor-capable machine can
  forge the ECDSA signature, but cannot produce a valid ML-DSA-65 signature
  without the CA's ML-DSA secret key.

The result is a hybrid certificate in the sense the migration literature means
it: a standards-compliant classical certificate for ecosystem compatibility,
plus a quantum-resistant signature that a cryptographically relevant quantum
computer cannot forge. Verification checks *both*, and reports which held.

CA keys live in-process for this build. Production would keep the ML-DSA root in
an HSM (AWS KMS, Azure Key Vault) and publish issued certs to CT logs.
"""
from __future__ import annotations

import base64
import hashlib
import uuid
from datetime import datetime, timedelta

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from utils import crypto

# The classical algorithm used for the X.509 signature itself. Named explicitly
# so the quantum assessment has something honest to report on.
_X509_SIGNATURE_ALG = "ECDSA-P256-SHA256"
# The quantum-resistant attestation algorithm.
_ATTESTATION_ALG = "ML-DSA-65"


def _ec_keypair() -> tuple[ec.EllipticCurvePrivateKey, ec.EllipticCurvePublicKey]:
    """A P-256 keypair for the X.509 layer."""
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def _name(common_name: str) -> x509.Name:
    return x509.Name(
        [
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Lattice Security"),
            x509.NameAttribute(NameOID.COMMON_NAME, common_name),
        ]
    )


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


class LatticeCertificateAuthority:
    def __init__(self) -> None:
        now = datetime.utcnow()

        # --- ML-DSA-65 root: the quantum-resistant root of trust -----------
        mldsa_root = crypto.mldsa_keygen()
        self._mldsa_secret = mldsa_root["secret_key"]
        self._mldsa_public = mldsa_root["public_key"]

        # --- ECDSA P-256 root: signs the X.509 structure itself -------------
        self._ec_root_priv, self._ec_root_pub = _ec_keypair()

        root_name = _name("Lattice PQC Hybrid Root CA")
        root_pub = self._ec_root_pub.public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        self._root_cert = (
            x509.CertificateBuilder()
            .subject_name(root_name)
            .issuer_name(root_name)
            .public_key(self._ec_root_pub)
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1))
            .not_valid_after(now + timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(
                x509.KeyUsage(
                    digital_signature=True,
                    content_commitment=False,
                    key_encipherment=False,
                    data_encipherment=False,
                    key_agreement=False,
                    key_cert_sign=True,
                    crl_sign=True,
                    encipher_only=False,
                    decipher_only=False,
                ),
                critical=True,
            )
            .sign(self._ec_root_priv, hashes.SHA256())
        )
        self._root_pem = self._root_cert.public_bytes(serialization.Encoding.PEM).decode("ascii")
        self._root_attestation = crypto.mldsa_sign(self._mldsa_secret, self._root_cert.public_bytes(serialization.Encoding.DER))

        self.ca_info = {
            "subject": "CN=Lattice PQC Hybrid Root CA, O=Lattice Security",
            # Reported per layer, because the two layers have different strength.
            "x509_signature_algorithm": _X509_SIGNATURE_ALG,
            "x509_quantum_safe": False,
            "attestation_algorithm": _ATTESTATION_ALG,
            "attestation_quantum_safe": True,
            "public_key": mldsa_root["public_key"],
            "root_certificate_pem": self._root_pem,
            "root_certificate_sha256": hashlib.sha256(self._root_pem.encode()).hexdigest(),
            "created_at": now.isoformat(),
            "note": (
                "Hybrid root: the X.509 signature is ECDSA P-256 (Shor-breakable). "
                "The ML-DSA-65 attestation over the root DER is the quantum-resistant "
                "root of trust. cryptography 41.x cannot emit an ML-DSA-signed X.509."
            ),
        }

        self._issued: dict[str, dict] = {}

    # ------------------------------------------------------------------
    def issue_certificate(self, domain: str, days: int = 90) -> dict:
        """Issue a real X.509 leaf certificate plus an ML-DSA-65 attestation."""
        leaf_priv, leaf_pub = _ec_keypair()
        leaf_mldsa = crypto.mldsa_keygen()

        not_before = datetime.utcnow() - timedelta(minutes=5)
        not_after = not_before + timedelta(days=days)
        serial = int(uuid.uuid4().hex[:16], 16)

        cert = (
            x509.CertificateBuilder()
            .subject_name(_name(domain))
            .issuer_name(self._root_cert.subject)
            .public_key(leaf_pub)
            .serial_number(serial)
            .not_valid_before(not_before)
            .not_valid_after(not_after)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(
                x509.KeyUsage(
                    digital_signature=True,
                    content_commitment=False,
                    key_encipherment=False,
                    data_encipherment=False,
                    key_agreement=False,
                    key_cert_sign=False,
                    crl_sign=False,
                    encipher_only=False,
                    decipher_only=False,
                ),
                critical=True,
            )
            .add_extension(
                x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH, ExtendedKeyUsageOID.CLIENT_AUTH]),
                critical=False,
            )
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(domain)]), critical=False)
            .sign(self._ec_root_priv, hashes.SHA256())
        )

        pem = cert.public_bytes(serialization.Encoding.PEM).decode("ascii")
        der = cert.public_bytes(serialization.Encoding.DER)

        # The quantum-resistant part: ML-DSA-65 over the certificate's DER.
        attestation = crypto.mldsa_sign(self._mldsa_secret, der)

        cert_id = uuid.uuid4().hex[:12]
        record = {
            "certificate_id": cert_id,
            "domain": domain,
            "serial": format(serial, "X"),
            "subject": cert.subject.rfc4514_string(),
            "issuer": cert.issuer.rfc4514_string(),
            "not_before": not_before.isoformat(),
            "not_after": not_after.isoformat(),
            "status": "active",
            "x509_signature_algorithm": _X509_SIGNATURE_ALG,
            "x509_quantum_safe": False,
            "attestation_algorithm": _ATTESTATION_ALG,
            "attestation_quantum_safe": True,
            "ml_dsa_attestation": _b64(attestation),
            "ml_dsa_public_key": leaf_mldsa["public_key"],
            "certificate_pem": pem,
            "certificate_der_sha256": hashlib.sha256(der).hexdigest(),
            "secret_key": leaf_mldsa["secret_key"],
        }
        self._issued[cert_id] = record

        # Same response shape as before, plus the real material.
        return {
            "certificate_id": cert_id,
            "domain": domain,
            "algorithm": _ATTESTATION_ALG,
            "not_after": not_after.isoformat(),
            "status": "active",
            "public_key": leaf_mldsa["public_key"],
            "certificate_pem": pem,
            "x509_signature_algorithm": _X509_SIGNATURE_ALG,
            "ml_dsa_attestation": record["ml_dsa_attestation"],
            "certificate_der_sha256": record["certificate_der_sha256"],
        }

    # ------------------------------------------------------------------
    def verify_certificate(self, certificate: dict) -> dict:
        """Verify the X.509 chain signature and the ML-DSA-65 attestation.

        Both checks are reported separately. A cert whose X.256 signature verifies
        but whose ML-DSA-65 attestation does not is *not* quantum-safe, and this
        says so rather than collapsing the two into one boolean.
        """
        result: dict = {"valid": False, "issuer": None, "subject": None}
        pem = certificate.get("certificate_pem") or certificate.get("pem")
        if not pem:
            result["error"] = "no certificate_pem supplied"
            return result

        try:
            cert = x509.load_pem_x509_certificate(pem.encode("ascii"))
        except Exception as exc:  # malformed input
            result["error"] = f"not a parseable X.509 certificate: {exc}"
            return result

        result["subject"] = cert.subject.rfc4514_string()
        result["issuer"] = cert.issuer.rfc4514_string()
        result["serial"] = format(cert.serial_number, "X")
        result["not_after"] = cert.not_valid_after.isoformat()

        # --- check 1: the classical X.509 signature -------------------------
        try:
            cert.verify_directly_issued_by(self._root_cert)
            result["x509_signature_valid"] = True
        except Exception as exc:
            result["x509_signature_valid"] = False
            result["x509_error"] = str(exc)

        # --- check 2: validity window ---------------------------------------
        now = datetime.utcnow()
        in_window = cert.not_valid_before <= now <= cert.not_valid_after
        result["within_validity"] = in_window
        if not in_window:
            result["expired"] = now > cert.not_valid_after

        # --- check 3: the quantum-resistant attestation ---------------------
        attestation_b64 = certificate.get("ml_dsa_attestation")
        if attestation_b64:
            try:
                ok = crypto.mldsa_verify(
                    self._mldsa_public,
                    cert.public_bytes(serialization.Encoding.DER),
                    base64.b64decode(attestation_b64.encode("ascii")),
                )
                result["ml_dsa_attestation_valid"] = bool(ok)
            except Exception as exc:
                result["ml_dsa_attestation_valid"] = False
                result["ml_dsa_error"] = str(exc)
        else:
            result["ml_dsa_attestation_valid"] = None
            result["ml_dsa_error"] = "no attestation supplied; certificate is not quantum-safe"

        # A certificate is only "valid" if every check it supplied passed.
        result["valid"] = bool(
            result.get("x509_signature_valid")
            and result.get("within_validity")
            and result.get("ml_dsa_attestation_valid")
        )
        result["quantum_safe"] = bool(result.get("ml_dsa_attestation_valid"))
        result["x509_signature_algorithm"] = _X509_SIGNATURE_ALG
        result["attestation_algorithm"] = _ATTESTATION_ALG
        result["caveat"] = (
            "x509_signature_algorithm is ECDSA-P256 and is breakable by Shor's "
            "algorithm; quantum_safe reflects the ML-DSA-65 attestation only."
        )
        return result

    # ------------------------------------------------------------------
    def list_certificates(self) -> list[dict]:
        """Public metadata only; secret keys are never returned."""
        return [
            {k: v for k, v in cert.items() if k != "secret_key"}
            for cert in self._issued.values()
        ]

    def get_ca_info(self) -> dict:
        return self.ca_info


# module-level singleton
lattice_ca = LatticeCertificateAuthority()