"""Organisation risk scoring.

Direction matters here, and the previous implementation got it backwards: it
returned ``(1 - risk_ratio) * 100`` -- so a clean estate scored 100 -- while
callers stored the value in ``Scan.risk_score`` and rendered ``>= 80`` in red as
"CRITICAL". The number and its meaning disagreed.

This module returns a true risk score: **0 is safe, 100 is critical**, matching
how every consumer already displays it.

Scoring is quantum-aware. A finding whose post-quantum effective security is
zero -- anything Shor's algorithm breaks -- is treated as an *existential*
exposure rather than weighted like an ordinary high-severity finding. A single
RSA-2048 key in a TLS termination does not degrade an estate's posture by some
fraction; in a cryptographically relevant quantum future it is fully
compromised, and no amount of AES-256 elsewhere changes that. Such findings
therefore both score at full weight and impose a floor on the total.
"""
from __future__ import annotations

import logging

log = logging.getLogger("lattice.risk")

SEVERITY_WEIGHTS = {"critical": 10, "high": 5, "medium": 2, "low": 1, "safe": 0}
MAX_WEIGHT = 10

# Risk floor imposed when a cryptographically relevant quantum computer would
# break at least one deployed primitive outright. Below this the score would
# imply "mostly fine", which is the wrong message for an existential exposure.
EXISTENTIAL_FLOOR = 75

# The quantum engine reports the effective post-quantum strength of a primitive.
# Zero means Shor-vulnerable.
_SHOR_BROKEN_BITS = 0

# A symmetric primitive halved by Grover is only counted as quantum-resistant if
# it still clears this many effective bits. 128 is the usual floor: below it,
# "quantum resistant" is not a claim worth making.
_GROVER_RESISTANT_BITS = 128


def _effective_bits(finding: dict) -> int | None:
    """Post-quantum effective bits for a finding, or None if not assessed."""
    bits = finding.get("post_quantum_effective_bits")
    if bits is not None:
        try:
            return int(bits)
        except (TypeError, ValueError):
            return None
    # Older findings predate the field; fall back to the boolean flag.
    if finding.get("quantum_vulnerable"):
        return _SHOR_BROKEN_BITS
    return None


def _is_existential(finding: dict) -> bool:
    """True when a CRQC breaks this primitive outright."""
    return _effective_bits(finding) == _SHOR_BROKEN_BITS


def calculate_org_risk_score(findings: list[dict]) -> int:
    """Return an organisation risk score where 0 is safe and 100 is critical."""
    return score_breakdown(findings)["risk_score"]


def score_breakdown(findings: list[dict]) -> dict:
    """Compute the risk score together with the reasoning behind it.

    Returning the derivation alongside the number means the dashboard, the PDF
    report and the demo can all show *why* a score is what it is, rather than
    asking a reviewer to trust a black box.
    """
    if not findings:
        return {
            "risk_score": 0,
            "risk_level": "safe",
            "finding_count": 0,
            "weighted_risk": 0,
            "max_possible": 0,
            "existential_findings": 0,
            "existential_floor_applied": False,
            "quantum_exposed": 0,
            "quantum_safe": 0,
            "unassessed": 0,
            "explanation": "No cryptographic assets were found, so there is no measured risk.",
        }

    weighted = 0
    existential = 0
    quantum_exposed = 0
    quantum_safe = 0
    grover_degraded = 0
    unassessed = 0
    existential_assets: list[str] = []

    for finding in findings:
        level = finding.get("risk_level", "low")
        bits = _effective_bits(finding)

        if bits is None:
            unassessed += 1
            weight = SEVERITY_WEIGHTS.get(level, 1)
        elif bits == _SHOR_BROKEN_BITS:
            # Existential: score at full weight regardless of reported severity.
            quantum_exposed += 1
            existential += 1
            weight = MAX_WEIGHT
            asset = finding.get("algorithm") or finding.get("location") or "unknown"
            if asset not in existential_assets:
                existential_assets.append(asset)
        else:
            # Grover only halves the strength of a symmetric primitive, so a
            # positive result still has to clear a floor to count as resistant.
            # Reporting 64-bit AES-128 as "quantum safe" would be exactly the
            # kind of overstatement this project exists to remove.
            if bits >= _GROVER_RESISTANT_BITS:
                quantum_safe += 1
            else:
                grover_degraded += 1
            weight = SEVERITY_WEIGHTS.get(level, 1)

        weighted += weight

    max_possible = len(findings) * MAX_WEIGHT
    base_score = round(weighted / max_possible * 100) if max_possible else 0

    floor_applied = existential > 0 and base_score < EXISTENTIAL_FLOOR
    risk_score = max(base_score, EXISTENTIAL_FLOOR) if existential else base_score
    risk_score = max(0, min(100, risk_score))

    if existential:
        listed = ", ".join(existential_assets[:3])
        more = f" (+{len(existential_assets) - 3} more)" if len(existential_assets) > 3 else ""
        explanation = (
            f"{existential} of {len(findings)} assets are broken outright by Shor's algorithm "
            f"({listed}{more}). These are existential, not partial: a cryptographically relevant "
            f"quantum computer recovers them in polynomial time regardless of key size, so the "
            f"score is held at or above {EXISTENTIAL_FLOOR} no matter how much of the estate is "
            f"already post-quantum."
        )
        if floor_applied:
            explanation += (f" Weighted severity alone would have produced {base_score}, which "
                            f"understates the exposure.")
    elif quantum_exposed == 0 and grover_degraded == 0 and quantum_safe == len(findings):
        explanation = (f"All {quantum_safe} assessed assets retain at least "
                       f"{_GROVER_RESISTANT_BITS} effective bits against Grover's algorithm, "
                       f"and none are exposed to Shor's algorithm.")
    elif quantum_exposed == 0:
        explanation = (f"No Shor-exposed primitives, but {grover_degraded} of {len(findings)} assets "
                       f"fall below {_GROVER_RESISTANT_BITS} effective bits once Grover's algorithm is "
                       f"accounted for. Weighted severity across {len(findings)} findings, of which "
                       f"{unassessed} could not be assessed.")

    return {
        "risk_score": risk_score,
        "risk_level": risk_level_for(risk_score),
        "finding_count": len(findings),
        "weighted_risk": weighted,
        "max_possible": max_possible,
        "existential_findings": existential,
        "existential_floor_applied": floor_applied,
        "quantum_exposed": quantum_exposed,
        "quantum_safe": quantum_safe,
        "grover_degraded": grover_degraded,
        "unassessed": unassessed,
        "explanation": explanation,
    }


def risk_level_for(score: int) -> str:
    """Map a 0-100 risk score to a severity band. Higher is worse."""
    if score >= 80:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 25:
        return "medium"
    if score > 0:
        return "low"
    return "safe"


def count_by_severity(findings: list[dict]) -> dict:
    """Tally findings by severity, including quantum-exposure counters."""
    counts = {level: 0 for level in SEVERITY_WEIGHTS}
    for finding in findings:
        level = finding.get("risk_level", "low")
        if level in counts:
            counts[level] += 1
    counts["total"] = len(findings)
    bits_zero = sum(1 for f in findings if _is_existential(f))
    counts["shor_broken"] = bits_zero
    counts["quantum_vulnerable"] = sum(
        1 for f in findings if f.get("quantum_vulnerable") or _is_existential(f)
    )
    return counts
