"""Lattice Certificate Authority — PQC-signed X.509-like certificates.

CA root + issued certs live in-memory for the MVP. Real deployments sign with
ML-DSA-65 via a hardware root of trust and publish to CT logs.
"""
import uuid
import json
from datetime import datetime, timedelta
from utils import crypto


class LatticeCertificateAuthority:
    def __init__(self):
        # Root CA identity (ML-DSA-65)
        root = crypto.mldsa_keygen()
        self.ca_info = {
            "subject": "CN=Lattice PQC Root CA",
            "algorithm": "ML-DSA-65",
            "public_key": root["public_key"],
            "created_at": datetime.utcnow().isoformat(),
        }
        self._ca_secret = root["secret_key"]
        self._issued: dict[str, dict] = {}

    def issue_certificate(self, domain: str, days: int = 90) -> dict:
        kp = crypto.mldsa_keygen()
        not_before = datetime.utcnow()
        not_after = not_before + timedelta(days=days)
        cert_id = uuid.uuid4().hex[:12]
        body = {
            "version": 3,
            "serial": cert_id.upper(),
            "subject": f"CN={domain}",
            "issuer": self.ca_info["subject"],
            "public_key": kp["public_key"],
            "algorithm": "ML-DSA-65",
            "not_before": not_before.isoformat(),
            "not_after": not_after.isoformat(),
            "extensions": {
                "keyUsage": "digitalSignature,keyEncipherment",
                "extendedKeyUsage": "serverAuth,clientAuth",
                "basicConstraints": "critical,CA:FALSE",
                "subjectAltName": f"DNS:{domain}",
            },
        }
        signature = crypto.mldsa_sign(self._ca_secret, json.dumps(body, sort_keys=True))
        cert = {
            "certificate": {
                **body,
                "issuer_signature": signature.hex(),
                "issuer_signature_algorithm": "ML-DSA-65",
            },
            "secret_key": kp["secret_key"],
            "expiry": not_after.isoformat(),
            "status": "active",
        }
        self._issued[cert_id] = cert
        return {
            "certificate_id": cert_id,
            "domain": domain,
            "algorithm": "ML-DSA-65",
            "not_after": not_after.isoformat(),
            "status": "active",
            "public_key": kp["public_key"],
        }

    def verify_certificate(self, certificate: dict) -> dict:
        try:
            body = {
                "version": certificate["version"],
                "serial": certificate["serial"],
                "subject": certificate["subject"],
                "issuer": certificate["issuer"],
                "public_key": certificate["public_key"],
                "algorithm": certificate["algorithm"],
                "not_before": certificate["not_before"],
                "not_after": certificate["not_after"],
                "extensions": certificate["extensions"],
            }
            sig = bytes.fromhex(certificate["issuer_signature"])
            ok = crypto.mldsa_verify(self.ca_info["public_key"], json.dumps(body, sort_keys=True), sig)
            return {
                "valid": bool(ok),
                "issuer": certificate.get("issuer"),
                "subject": certificate.get("subject"),
            }
        except Exception as e:
            return {"valid": False, "error": str(e)}

    def list_certificates(self) -> list[dict]:
        return [
            {"certificate_id": cid, **{k: v for k, v in cert.items() if k != "secret_key"}}
            for cid, cert in self._issued.items()
        ]

    def get_ca_info(self) -> dict:
        return self.ca_info


# module-level singleton
lattice_ca = LatticeCertificateAuthority()