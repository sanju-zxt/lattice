"""Single source of truth for scan findings.

Every scanner used to build its own finding dict with ``quantum_vulnerable:
True`` hardcoded, which meant the scanners never actually decided anything --
they asserted a conclusion. Worse, ``network_scanner`` appended three fabricated
findings to any domain whose live scan came back clean.

Findings are now built here. The quantum engine computes the verdict, the
contextual severity from the scanner is merged in (worst wins, so the score never
optimises itself downward), and the recommended replacement is derived from the
primitive family rather than looked up by string match.

Two findings that must never be confused:

* a **negative** result -- the target was scanned and nothing vulnerable was
  found. Reported as an empty finding list, or as a ``clean`` note.
* an **unavailable** result -- the scan could not run (no network, no DNS, TLS
  refused). Reported as ``scan_status: "unavailable"`` so the audit trail shows
  the gap instead of hiding it behind invented crypto.
"""
from __future__ import annotations

import logging
from typing import Any

from engines.quantum_engine import assess
from utils.pqc_algorithms import PQC_REPLACEMENT_MAP

log = logging.getLogger("lattice.findings")

_SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "safe": 4, "unknown": 5}

# A finding must always say which detector produced it. Defaulting to an empty
# string let a caller emit a finding with no provenance at all, which reads in a
# report as a gap nobody noticed. An explicit marker keeps the hole visible.
UNSPECIFIED_DETECTOR = "unspecified"

# Signatures versus key exchange decide whether a Shor-broken primitive is
# replaced with ML-DSA-65 or ML-KEM-768.
_SIGNATURE_HINTS = ("WITHRSA", "WITECDSA", "ECDSA", "CERT", "SIGNATURE", "SIGN",
                    "SHA1WITH", "SHA256WITH", "SHA384WITH", "SHA512WITH")
_KEY_EXCHANGE_HINTS = ("CIPHER", "SUITE", "KEYEXCHANGE", "KEY-EXCHANGE", "GROUP",
                       "TLS", "PROXY", "HANDSHAKE", "ECDHE", "DHE", "DH")


def _worst(*levels: str) -> str:
    """Return the most severe of the supplied levels."""
    known = [lvl for lvl in levels if lvl in _SEVERITY_RANK]
    if not known:
        return "unknown"
    return min(known, key=lambda lvl: _SEVERITY_RANK[lvl])


def _is_signature(algorithm: str, asset_type: str) -> bool:
    upper = (algorithm or "").upper()
    atype = (asset_type or "").lower()
    if "cert" in atype:
        return True
    if any(hint in upper for hint in _SIGNATURE_HINTS):
        return True
    if any(hint in upper for hint in _KEY_EXCHANGE_HINTS):
        return False
    return True  # certificates are the dominant asymmetric finding in a scan


def _replacement_for(assessment, algorithm: str, asset_type: str) -> tuple[str, str]:
    """Derive (recommended_fix, fix_standard) from the assessed primitive."""
    family = assessment.primitive_family

    if family == "post-quantum":
        return "No action -- already post-quantum", "NIST FIPS 203/204"

    if assessment.quantum_algorithm == "Shor":
        if _is_signature(algorithm, asset_type):
            entry = PQC_REPLACEMENT_MAP["RSA"]["signatures"]
        else:
            entry = PQC_REPLACEMENT_MAP["RSA"]["key_exchange"]
        return entry["replace_with"], entry["standard"]

    if family in ("symmetric", "hash") and assessment.quantum_vulnerable:
        bits = assessment.classical_security_bits
        if family == "symmetric":
            return "AES-256", "NIST SP 800-57 Rev. 5"
        # Promote the digest one step up the NIST curve.
        ladder = {160: "SHA-256", 128: "SHA-256", 224: "SHA-384",
                  256: "SHA-384", 384: "SHA-512"}
        return ladder.get(bits, "SHA-512"), "NIST SP 800-57 Rev. 5"

    if family == "unknown":
        return "Manual review -- primitive not in catalogue", "n/a"

    return "No action required", "NIST SP 800-57 Rev. 5"


def build_finding(
    *,
    asset_type: str,
    location: str,
    algorithm: str,
    details: str,
    risk_level: str | None = None,
    detected_by: str = UNSPECIFIED_DETECTOR,
    effort_days: int | None = None,
    break_year_estimate: str | None = None,
    regulatory_impact: str | None = None,
    inferred: bool = False,
) -> dict[str, Any]:
    """Build one scan finding with a quantum verdict computed from the engine.

    ``risk_level`` is the scanner's *contextual* severity (is this a deprecated
    protocol, a dev-only path, production traffic?). The engine's severity is
    *quantum* severity. The reported level is the worse of the two: a
    cryptographically broken primitive is critical regardless of how ordinary its
    deployment looks, and an ordinary finding never gets downgraded by being
    quantum-safe.

    ``inferred`` marks findings whose primitive was deduced from context (for
    example a base image that ships an RSA-default OpenSSL) rather than directly
    observed. The quantum verdict is computed identically either way, but the
    distinction is surfaced so an auditor knows what was measured.
    """
    assessment = assess(algorithm)
    # The assess() function returns a Primitive dataclass with fields:
    # family, algorithm, key_size_bits, security_bits, quantum_algorithm,
    # quantum_effective_bits, components. No severity field, so we derive it.
    sev = _severity_from_assessment(assessment)
    level = _worst(risk_level or "unknown", sev)

    if effort_days is None:
        effort_days = 1 if family_effort(asset_type) == "low" else 2

    fix, standard = _replacement_for(assessment, algorithm, asset_type)

    # Compute quantum vulnerability: Shor-broken (effective_bits=0) or Grover-weakened below target
    q_vuln = (assessment.quantum_algorithm == "Shor" and assessment.quantum_effective_bits == 0) or \
             (assessment.quantum_algorithm == "Grover" and assessment.quantum_effective_bits < 112)

    if regulatory_impact is None:
        if assessment.quantum_algorithm == "Shor" and assessment.quantum_effective_bits == 0:
            regulatory_impact = "NIST IR 8547 / CNSA 2.0 -- Shor-exposed, no key-size remedy"
        elif q_vuln:
            regulatory_impact = "NIST SP 800-57 Rev. 5 -- below post-quantum target"
        else:
            regulatory_impact = "None"

    # Derive rationale from assessment
    if assessment.quantum_algorithm == "Shor":
        rationale = f"Broken by Shor's algorithm; {assessment.key_size_bits}-bit {assessment.family} offers 0 post-quantum bits"
    elif assessment.quantum_algorithm == "Grover":
        rationale = f"Grover's algorithm reduces {assessment.security_bits}-bit {assessment.family} to {assessment.quantum_effective_bits} effective bits"
    elif assessment.family == "post-quantum":
        rationale = f"Post-quantum algorithm ({assessment.algorithm}) with {assessment.quantum_effective_bits} bits of quantum security"
    else:
        rationale = f"Unknown quantum status for {assessment.algorithm}"

    return {
        "asset_type": asset_type,
        "location": location,
        "algorithm": algorithm,
        # --- quantum verdict, computed rather than asserted ---
        "quantum_vulnerable": q_vuln,
        "quantum_algorithm": assessment.quantum_algorithm,
        "primitive_family": assessment.family,
        "post_quantum_effective_bits": assessment.quantum_effective_bits,
        "classical_security_bits": assessment.security_bits,
        "key_size_bits": assessment.key_size_bits,
        "quantum_speedup": "quadratic" if assessment.quantum_algorithm == "Grover" else ("exponential" if assessment.quantum_algorithm == "Shor" else "none"),
        "quantum_rationale": rationale,
        "components": [{"family": c.family, "algorithm": c.algorithm, "quantum_algorithm": c.quantum_algorithm, "effective_bits": c.quantum_effective_bits} for c in assessment.components],
        # --- contextual ---
        "risk_level": level,
        "detected_by": detected_by,
        "break_year_estimate": break_year_estimate,
        "recommended_fix": fix,
        "fix_standard": standard,
        "effort_days": effort_days,
        "status": "open",
        "details": details,
        "regulatory_impact": regulatory_impact,
        "scan_status": "scanned",
        "inferred": inferred,
    }


def _severity_from_assessment(assessment) -> str:
    """Map assessment to a severity level for finding ranking."""
    if assessment.quantum_algorithm == "Shor" and assessment.quantum_effective_bits == 0:
        return "critical"
    if assessment.quantum_algorithm == "Grover" and assessment.quantum_effective_bits < 112:
        return "high"
    if assessment.family == "post-quantum":
        return "safe"
    if assessment.family == "unknown":
        return "unknown"
    return "medium"


def family_effort(asset_type: str) -> str:
    """Coarse migration-effort band by asset type."""
    return {
        "network": "low",
        "tls": "low",
        "container": "low",
        "certificate": "medium",
        "cert": "medium",
        "code": "medium",
        "key": "medium",
    }.get((asset_type or "").lower(), "medium")


def unavailable_finding(
    *,
    asset_type: str,
    location: str,
    reason: str,
    detected_by: str = UNSPECIFIED_DETECTOR,
) -> dict[str, Any]:
    """Record that a scan could not run.

    This is deliberately *not* a vulnerability. It is a gap in the audit trail,
    and it is labelled as one so nobody reads a coverage hole as a clean bill of
    health.
    """
    return {
        "asset_type": asset_type,
        "location": location,
        "algorithm": "unavailable",
        "quantum_vulnerable": False,
        "quantum_algorithm": "unknown",
        "primitive_family": "unknown",
        "post_quantum_effective_bits": None,
        "classical_security_bits": 0,
        "key_size_bits": 0,
        "quantum_speedup": None,
        "quantum_rationale": (
            "This asset could not be scanned, so its post-quantum posture is unknown. "
            "Unassessed is not the same as safe."
        ),
        "components": [],
        "risk_level": "unknown",
        "detected_by": detected_by,
        "break_year_estimate": None,
        "recommended_fix": "Re-run the scan with network access to this asset",
        "fix_standard": "n/a",
        "effort_days": 0,
        "status": "error",
        "details": reason,
        "regulatory_impact": "Audit coverage gap",
        "scan_status": "unavailable",
    }


def clean_note(*, asset_type: str, location: str, checked: int, detected_by: str = UNSPECIFIED_DETECTOR) -> dict:
    """Record a successful scan that found nothing vulnerable.

    Kept as an explicit finding with ``status: "clean"`` so the PDF report and
    the CBOM can prove the asset was examined, rather than leaving the reader to
    guess whether silence meant "safe" or "not looked at".
    """
    return {
        "asset_type": asset_type,
        "location": location,
        "algorithm": "none-detected",
        "quantum_vulnerable": False,
        "quantum_algorithm": "none",
        "primitive_family": "none",
        "post_quantum_effective_bits": None,
        "classical_security_bits": 0,
        "key_size_bits": 0,
        "quantum_speedup": None,
        "quantum_rationale": (
            f"Scanned {checked} item(s); no quantum-vulnerable primitive found. "
            f"This is a verified negative result, not missing coverage."
        ),
        "components": [],
        "risk_level": "safe",
        "detected_by": detected_by,
        "break_year_estimate": None,
        "recommended_fix": "No action required",
        "fix_standard": "n/a",
        "effort_days": 0,
        "status": "clean",
        "details": f"No vulnerable primitives among {checked} checked item(s).",
        "regulatory_impact": "None",
        "scan_status": "clean",
        "items_checked": checked,
    }
