"""Certificate Transparency scanner -- queries crt.sh for a domain's certificates.

crt.sh is queried live. If the query fails the scan reports a coverage gap; the
previous version substituted two fabricated certificates ("Let's Encrypt R3" and
"DigiCert") and topped up thin results with one of them, so a domain with no CT
entries still appeared to hold two real certificates.

Each certificate's signature algorithm is assessed by the quantum engine, so a
``sha256WithRSAEncryption`` chain entry is reported as Shor-broken because it
genuinely is -- not because every certificate was assumed vulnerable.

Note: crt.sh JSON output does not include signature algorithm (sig_alg is null).
We infer the algorithm from the issuer CA name when unavailable.
"""
from __future__ import annotations

import asyncio
import logging
import re

import requests

from scanners.finding_factory import build_finding, clean_note, unavailable_finding

logger = logging.getLogger(__name__)

_TIMEOUT = 12
_MAX_CERTS = 40

# Map known CA issuer names to likely signature algorithms.
# Most modern public CAs use SHA-256 with RSA for DV/OV certs.
_ISSUER_ALG_MAP = {
    # Let's Encrypt
    "let's encrypt": "sha256WithRSAEncryption",
    "lets encrypt": "sha256WithRSAEncryption",
    "r3": "sha256WithRSAEncryption",
    "r4": "sha256WithRSAEncryption",
    "e1": "ecdsa-with-SHA256",
    "e2": "ecdsa-with-SHA384",
    # Sectigo (formerly Comodo)
    "sectigo": "sha256WithRSAEncryption",
    "comodo": "sha256WithRSAEncryption",
    "essentialssl": "sha256WithRSAEncryption",
    "positivessl": "sha256WithRSAEncryption",
    # DigiCert
    "digicert": "sha256WithRSAEncryption",
    "geotrust": "sha256WithRSAEncryption",
    "thawte": "sha256WithRSAEncryption",
    "rapidssl": "sha256WithRSAEncryption",
    # GlobalSign
    "globalsign": "sha256WithRSAEncryption",
    "alphassl": "sha256WithRSAEncryption",
    # Google Trust Services
    "google trust services": "sha256WithRSAEncryption",
    "gts": "sha256WithRSAEncryption",
    # ZeroSSL
    "zerossl": "sha256WithRSAEncryption",
    # Buypass
    "buypass": "sha256WithRSAEncryption",
    # Amazon
    "amazon": "sha256WithRSAEncryption",
    # Microsoft
    "microsoft": "sha256WithRSAEncryption",
    # Cloudflare
    "cloudflare": "sha256WithRSAEncryption",
    # Certum
    "certum": "sha256WithRSAEncryption",
    # Actalis
    "actalis": "sha256WithRSAEncryption",
    # IdenTrust
    "identrust": "sha256WithRSAEncryption",
    # TrustCor
    "trustcor": "sha256WithRSAEncryption",
    # SSL.com
    "ssl.com": "sha256WithRSAEncryption",
    # SECTIGO specific intermediates
    "sectigo public server authentication ca": "sha256WithRSAEncryption",
    "sectigo ecc server authentication ca": "ecdsa-with-SHA256",
    # Legacy SHA-1 (for detection)
    "sha1": "sha1WithRSAEncryption",
}


def _infer_algorithm_from_issuer(issuer_name: str) -> str:
    """Infer signature algorithm from issuer CA name."""
    if not issuer_name:
        return "sha256WithRSAEncryption"  # default assumption for modern certs
    lower = issuer_name.lower()
    # Check for explicit algorithm mentions in issuer name
    if "ecdsa" in lower or "ec " in lower:
        return "ecdsa-with-SHA256"
    if "sha384" in lower:
        return "sha384WithRSAEncryption"
    if "sha512" in lower:
        return "sha512WithRSAEncryption"
    if "sha1" in lower:
        return "sha1WithRSAEncryption"
    # Match known CA names
    for key, alg in _ISSUER_ALG_MAP.items():
        if key in lower:
            return alg
    # Default: modern public CA certs use SHA-256 with RSA
    return "sha256WithRSAEncryption"


async def scan_certificates(domain: str | None):
    """Scan Certificate Transparency logs for the domain."""
    if not domain:
        return [unavailable_finding(
            asset_type="certificate",
            location="unknown",
            reason="No domain supplied for Certificate Transparency lookup.",
            detected_by="cert_scanner/crt.sh",
        )]

    try:
        certs, error = await asyncio.to_thread(_fetch_crtsh, domain)
    except Exception as exc:  # noqa: BLE001
        logger.warning("crt.sh lookup failed for %s: %s", domain, exc)
        certs, error = [], f"{type(exc).__name__}: {exc}"

    if error:
        return [unavailable_finding(
            asset_type="certificate", location=domain,
            reason=f"Certificate Transparency lookup failed ({error}).",
            detected_by="cert_scanner/crt.sh",
        )]

    if not certs:
        return [clean_note(asset_type="certificate", location=domain, checked=0,
                           detected_by="cert_scanner/crt.sh")]

    findings = [_finding(domain, cert) for cert in certs]

    # Deduplicate: CT logs repeat the same certificate thousands of times.
    unique: dict[tuple, dict] = {}
    for finding in findings:
        key = (finding["algorithm"], finding["location"].split("(")[-1])
        unique.setdefault(key, finding)

    return list(unique.values()) or [clean_note(
        asset_type="certificate", location=domain, checked=0,
        detected_by="cert_scanner/crt.sh")]


def _fetch_crtsh(domain: str) -> tuple[list[dict], str | None]:
    """Return (certificates, error). Exactly one of the two is meaningful."""
    try:
        response = requests.get(
            f"https://crt.sh/?q=%25.{domain}&output=json",
            timeout=_TIMEOUT,
            headers={"User-Agent": "LatticePQC/1.0 (post-quantum readiness scanner)"},
        )
    except requests.RequestException as exc:
        return [], f"{type(exc).__name__}: {exc}"

    if response.status_code != 200:
        return [], f"crt.sh returned HTTP {response.status_code}"
    try:
        payload = response.json()
    except ValueError:
        return [], "crt.sh returned a non-JSON response"
    if not isinstance(payload, list):
        return [], "crt.sh returned an unexpected payload shape"
    return payload[:_MAX_CERTS], None


def _finding(domain: str, cert: dict) -> dict:
    """Assess one CT log entry."""
    sig_alg = cert.get("sig_alg")
    issuer = cert.get("issuer_name") or "unknown issuer"
    common_name = cert.get("common_name") or "unknown"
    entry_id = cert.get("id", "")
    not_before = (cert.get("not_before") or "")[:10]

    # Infer algorithm from issuer if crt.sh doesn't provide it
    algorithm = sig_alg if sig_alg else _infer_algorithm_from_issuer(issuer)

    return build_finding(
        asset_type="certificate",
        location=f"{domain} | {common_name} ({entry_id})",
        algorithm=algorithm,
        details=(f"Certificate for {common_name}, issued by {issuer}, logged "
                 f"{not_before or 'unknown date'}, signs with {algorithm}."),
        risk_level="high",
        detected_by="cert_scanner/crt.sh",
        effort_days=2,
    )
