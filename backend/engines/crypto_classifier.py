"""
Lightweight crypto algorithm classifier + gap + recommendation helper.
Used to enrich scan findings for UI/PDF/chat (does NOT replace scanner detection;
it explains/classifies what was detected and lists common gaps).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


# Heuristic rules (best-effort). Keep deterministic.
RULES: List[Dict[str, Any]] = [
    {
        "match": ["RSA"],
        "family": "RSA (asymmetric)",
        "pqc_status": "vulnerable_shor",
        "summary": "RSA is broken in principle by Shor’s algorithm once a cryptographically relevant quantum computer (CRQC) exists. Key size delays only classical attacks.",
        "gaps": [
            "No post-quantum KEX/signature migration path documented for TLS/certs using RSA.",
            "Long-lived certificates/keys may violate harvest-now-decrypt-later (HNDL) assumptions if data must stay secret beyond ~2030–2035.",
        ],
        "recommend": [
            "Plan migration to ML-KEM (FIPS 203) for key establishment and ML-DSA (FIPS 204) / SLH-DSA (FIPS 205) for signatures where applicable.",
            "Inventory all RSA usages (TLS, code signing, VPN, SSH) and prioritize internet-facing and long-retention data paths.",
        ],
    },
    {
        "match": ["ECDSA", "ECDH", "EC ", "P-256", "P-384", "P-521", "SECP"],
        "family": "Elliptic-curve (ECC, asymmetric)",
        "pqc_status": "vulnerable_shor",
        "summary": "Elliptic-curve Diffie–Hellman and ECDSA are vulnerable to Shor’s algorithm on a CRQC.",
        "gaps": [
            "ECC provides no quantum resistance; hybrid or PQC replacement needed for long-term confidentiality/integrity goals.",
        ],
        "recommend": [
            "Adopt hybrid key exchange where supported (e.g. X25519+ML-KEM) and PQC signatures per NIST timelines for new deployments.",
        ],
    },
    {
        "match": ["DSA"],
        "family": "DSA/Finite-field (legacy asymmetric)",
        "pqc_status": "vulnerable_shor",
        "summary": "Legacy DSA/FFDH-style schemes are not quantum-safe and are generally discouraged.",
        "gaps": ["Legacy algorithm in use; policy may require deprecation."],
        "recommend": ["Replace with Ed25519/ECDSA only as interim where required, then migrate to PQC per roadmap (do not treat as long-term safe)."],
    },
    {
        "match": ["DH", "DIFFIE", "FFDHE"],
        "family": "Finite-field Diffie–Hellman",
        "pqc_status": "vulnerable_shor",
        "summary": "Finite-field DH is broken by Shor’s algorithm on a CRQC.",
        "gaps": ["Key exchange not quantum-safe; HNDL risk for captured sessions."],
        "recommend": ["Move to ECDHE+PQC hybrid or ML-KEM-based key exchange in TLS stacks that support it."],
    },
    {
        "match": ["AES-256", "AES256"],
        "family": "AES-256 (symmetric)",
        "pqc_status": "grover_reduced",
        "summary": "AES-256 has ~128-bit effective security against Grover’s algorithm (still generally considered strong if used correctly).",
        "gaps": ["Key management and mode of operation (GCM/CCM) must remain correct; Grover is not a full break like Shor but halves strength in theory."],
        "recommend": ["Prefer AES-256 over AES-128 where feasible; ensure modern modes and authenticated encryption."],
    },
    {
        "match": ["AES-128", "AES128"],
        "family": "AES-128 (symmetric)",
        "pqc_status": "grover_reduced",
        "summary": "AES-128 drops to ~64-bit effective security under Grover’s algorithm in theory—insufficient margin for long-lived secrets.",
        "gaps": ["Insufficient post-quantum symmetric margin for high-assurance/long retention data."],
        "recommend": ["Upgrade to AES-256 for sensitive or long-lived data paths."],
    },
    {
        "match": ["SHA-1", "SHA1"],
        "family": "SHA-1 (hash)",
        "pqc_status": "legacy_weak",
        "summary": "SHA-1 is deprecated for collision resistance (classical). Grover affects preimage in theory but primary issue is classical weakness/deprecation.",
        "gaps": ["Collision attacks are practical in some contexts; avoid for signatures/certificates."],
        "recommend": ["Migrate to SHA-256/SHA-384 or SHA-3 family."],
    },
    {
        "match": ["SHA-256", "SHA256"],
        "family": "SHA-2-256 (hash)",
        "pqc_status": "grover_reduced_hash",
        "summary": "SHA-256 preimage strength is reduced in theory by Grover but remains widely used; output size considerations apply for some PQC designs.",
        "gaps": ["Ensure hash choices align with PQC parameter sets (often SHA-384/SHAKE in ML-DSA/ML-KEM contexts)."],
        "recommend": ["For new PQC stacks follow algorithm profiles (e.g. ML-DSA parameter sets) and use approved hash functions."],
    },
    {
        "match": ["SHA-384", "SHA384", "SHA-512", "SHA512"],
        "family": "SHA-2 family (larger digests)",
        "pqc_status": "grover_reduced_hash",
        "summary": "Larger SHA-2 digests provide better margin against Grover-style preimage search in theory.",
        "gaps": ["Still not a substitute for replacing Shor-broken public-key crypto."],
        "recommend": ["Keep using strong hashes; prioritize public-key migration (KEM/signatures) for quantum risk."],
    },
    {
        "match": ["ML-KEM", "KYBER"],
        "family": "ML-KEM / Kyber (post-quantum KEM, NIST FIPS 203)",
        "pqc_status": "pqc",
        "summary": "Post-quantum key encapsulation mechanism designed to resist known quantum attacks (per NIST standardization).",
        "gaps": ["Deployment/hybrid compatibility and certificate ecosystems may still be transitioning."],
        "recommend": ["Continue phased rollout; prefer hybrid key exchange during transition where supported."],
    },
    {
        "match": ["ML-DSA", "DILITHIUM"],
        "family": "ML-DSA / Dilithium (post-quantum signatures, NIST FIPS 204)",
        "pqc_status": "pqc",
        "summary": "Post-quantum digital signature scheme standardized by NIST (FIPS 204).",
        "gaps": ["Operational tooling, HSM/support, and long-term certificate policy updates may lag."],
        "recommend": ["Pilot in non-production signing flows; track CA/browser support for PQC certs."],
    },
    {
        "match": ["SLH-DSA", "SPHINCS"],
        "family": "SLH-DSA / SPHINCS+ (post-quantum signatures, NIST FIPS 205)",
        "pqc_status": "pqc",
        "summary": "Hash-based post-quantum signatures (conservative assumptions) standardized by NIST.",
        "gaps": ["Larger signatures/verification costs vs lattice schemes; plan for bandwidth/storage."],
        "recommend": ["Use for high-assurance, long-lived signatures where conservative hash-based assumptions are preferred."],
    },
]


def classify_algorithm(algorithm: Optional[str]) -> Dict[str, Any]:
    alg = (algorithm or "").strip()
    if not alg or alg.upper() in ("UNKNOWN", "N/A", "NONE", "-"):
        return {
            "family": "Unknown / not identified",
            "pqc_status": "unknown",
            "summary": "The scanner did not confidently identify an algorithm for this asset, or the field was empty.",
            "gaps": [
                "Inventory gap: cryptographic asset is present but not classified—risk cannot be assessed precisely.",
                "Ensure TLS handshake/certificate parsing and SBOM/code scanners capture algorithm identifiers.",
            ],
            "recommend": [
                "Re-scan with Network/TLS and Certificate inspection enabled; for code/images use dedicated crypto/SBOM tooling.",
                "Manually verify the protocol/cipher/cert details for this location.",
            ],
        }
    up = alg.upper()
    for rule in RULES:
        for needle in rule["match"]:
            if needle.upper() in up:
                return {
                    "family": rule["family"],
                    "pqc_status": rule["pqc_status"],
                    "summary": rule["summary"],
                    "gaps": list(rule["gaps"]),
                    "recommend": list(rule["recommend"]),
                }
    return {
        "family": "Other / unrecognized",
        "pqc_status": "unknown",
        "summary": f"Algorithm string '{alg}' was not matched by built-in rules (may be a cipher suite name or vendor label).",
        "gaps": [
            "Unclassified algorithm: may hide deprecated or quantum-vulnerable primitives inside a bundle name.",
        ],
        "recommend": [
            "Expand classification rules for this environment or map the identifier to IANA/standard names, then re-assess.",
        ],
    }


def enrich_finding(f: Dict[str, Any]) -> Dict[str, Any]:
    """Return a new dict with classification/gaps/recommendations added (non-destructive)."""
    out = dict(f)
    cls = classify_algorithm(out.get("algorithm"))
    out["algo_family"] = cls["family"]
    out["pqc_status"] = cls["pqc_status"]
    out["algo_summary"] = cls["summary"]
    # Merge: keep existing recommended_fix if present, but add structured gaps/recs
    out["algo_gaps"] = cls["gaps"]
    out["algo_recommendations"] = cls["recommend"]
    if not (out.get("recommended_fix") or "").strip():
        out["recommended_fix"] = " ".join(cls["recommend"][:2]) if cls["recommend"] else "Review and migrate per NIST PQC guidance."
    return out


def enrich_findings(findings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [enrich_finding(f) for f in findings]
