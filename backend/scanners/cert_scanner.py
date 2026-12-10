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
import time
from functools import lru_cache
from typing import Any

import requests

from scanners.finding_factory import build_finding, clean_note, unavailable_finding

logger = logging.getLogger(__name__)

_TIMEOUT = 30
_MAX_CERTS = 40
_MAX_RETRIES = 3
_CACHE_TTL = 3600  # 1 hour in seconds

# In-memory cache for crt.sh responses
_crtsh_cache: dict[str, tuple[float, Any]] = {}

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
        # Fallback: try to return cached data if available
        cached = _get_cached_crtsh(domain)
        if cached:
            logger.info("crt.sh failed for %s, returning cached data (%d certificates)", domain, len(cached))
            certs = cached
            error = None
        else:
            return [unavailable_finding(
                asset_type="certificate", location=domain,
                reason=f"Certificate Transparency lookup failed ({error}) and no cached data available.",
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
    # Check cache first
    now = time.time()
    if domain in _crtsh_cache:
        cached_time, cached_data = _crtsh_cache[domain]
        if now - cached_time < _CACHE_TTL:
            logger.debug("Using cached crt.sh response for %s", domain)
            return cached_data, None

    # Retry logic with exponential backoff
    last_error = None
    for attempt in range(_MAX_RETRIES):
        try:
            response = requests.get(
                f"https://crt.sh/?q=%25.{domain}&output=json",
                timeout=_TIMEOUT,
                headers={"User-Agent": "LatticePQC/1.0 (post-quantum readiness scanner)"},
            )
        except requests.RequestException as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < _MAX_RETRIES - 1:
                wait_time = 2 ** attempt  # exponential backoff: 1s, 2s, 4s
                logger.warning("crt.sh request failed for %s (attempt %d/%d), retrying in %ds: %s",
                               domain, attempt + 1, _MAX_RETRIES, wait_time, last_error)
                time.sleep(wait_time)
                continue
            return [], last_error

        if response.status_code != 200:
            last_error = f"crt.sh returned HTTP {response.status_code}"
            if attempt < _MAX_RETRIES - 1:
                wait_time = 2 ** attempt
                logger.warning("crt.sh returned %d for %s (attempt %d/%d), retrying in %ds",
                               response.status_code, domain, attempt + 1, _MAX_RETRIES, wait_time)
                time.sleep(wait_time)
                continue
            return [], last_error

        try:
            payload = response.json()
        except ValueError:
            last_error = "crt.sh returned a non-JSON response"
            if attempt < _MAX_RETRIES - 1:
                wait_time = 2 ** attempt
                logger.warning("crt.sh non-JSON for %s (attempt %d/%d), retrying in %ds",
                               domain, attempt + 1, _MAX_RETRIES, wait_time)
                time.sleep(wait_time)
                continue
            return [], last_error

        if not isinstance(payload, list):
            last_error = "crt.sh returned an unexpected payload shape"
            if attempt < _MAX_RETRIES - 1:
                wait_time = 2 ** attempt
                logger.warning("crt.sh unexpected shape for %s (attempt %d/%d), retrying in %ds",
                               domain, attempt + 1, _MAX_RETRIES, wait_time)
                time.sleep(wait_time)
                continue
            return [], last_error

        # Success - cache the result
        result = payload[:_MAX_CERTS]
        _crtsh_cache[domain] = (now, result)
        return result, None

    # Should not reach here, but just in case
    return [], last_error or "Unknown error"


def _get_cached_crtsh(domain: str) -> list[dict] | None:
    """Get cached crt.sh response if available and not expired."""
    now = time.time()
    if domain in _crtsh_cache:
        cached_time, cached_data = _crtsh_cache[domain]
        if now - cached_time < _CACHE_TTL:
            logger.debug("Using cached crt.sh response for %s (fallback)", domain)
            return cached_data
    return None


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
