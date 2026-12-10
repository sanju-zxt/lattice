"""CycloneDX 1.6 CBOM (Cryptographic Bill of Materials) Generator."""
import json
import uuid
from datetime import datetime
from engines.risk_scorer import calculate_org_risk_score, count_by_severity
from utils.compliance_mapper import get_compliance_status


def generate_cbom(scan, findings):
    """Generate CycloneDX 1.6 JSON CBOM from scan findings.

    Structure:
    - components: each finding as a cryptographic component
    - vulnerabilities: mapped from findings with severity and description
    - services: scan metadata as a service
    """
    finding_dicts = [
        {
            "id": str(f.id),
            "asset_type": f.asset_type,
            "location": f.location,
            "algorithm": f.algorithm,
            "risk_level": f.risk_level,
            "quantum_vulnerable": f.quantum_vulnerable,
            "break_year_estimate": f.break_year_estimate,
            "recommended_fix": f.recommended_fix,
            "fix_standard": f.fix_standard,
            "effort_days": f.effort_days,
            "details": f.details,
            "regulatory_impact": f.regulatory_impact,
            "quantum_algorithm": f.quantum_algorithm,
            "primitive_family": f.primitive_family,
            "post_quantum_effective_bits": f.post_quantum_effective_bits,
            "classical_security_bits": f.classical_security_bits,
            "key_size_bits": f.key_size_bits,
            "components": f.components,
            "detected_by": f.detected_by,
            "inferred": f.inferred,
        }
        for f in findings
    ]

    counts = count_by_severity(finding_dicts)
    risk_score = calculate_org_risk_score(finding_dicts)
    compliance = get_compliance_status(findings)

    # Build CycloneDX 1.6 components
    components = []
    vulnerabilities = []
    for idx, f in enumerate(finding_dicts):
        # Component for each cryptographic asset
        comp = {
            "type": "library",  # Cryptographic algorithms treated as libraries
            "name": f"{f['algorithm']}",
            "version": f"{f.get('key_size_bits', 'unknown')}-bit",
            "description": f"Cryptographic asset: {f['asset_type']} at {f['location']}",
            "purl": f"pkg:generic/lattice/{f['algorithm'].lower().replace(' ', '-')}/{f.get('key_size_bits', 'unknown')}",
            "properties": {
                "quantum_vulnerable": f["quantum_vulnerable"],
                "algorithm": f["algorithm"],
                "risk_level": f["risk_level"],
                "asset_type": f["asset_type"],
                "location": f["location"],
                "break_year_estimate": f["break_year_estimate"] or "unknown",
                "recommended_fix": f["recommended_fix"] or "N/A",
                "fix_standard": f["fix_standard"] or "N/A",
                "effort_days": f["effort_days"] or 0,
                "quantum_algorithm": f.get("quantum_algorithm", "none"),
                "primitive_family": f.get("primitive_family", "unknown"),
                "post_quantum_effective_bits": f.get("post_quantum_effective_bits", 0),
                "classical_security_bits": f.get("classical_security_bits", 0),
                "detected_by": f.get("detected_by", "scanner"),
                "inferred": f.get("inferred", False),
            },
        }
        if f.get("components"):
            comp["components"] = f["components"]
        components.append(comp)

        # Vulnerability entry for quantum-vulnerable findings
        if f["quantum_vulnerable"]:
            vuln = {
                "id": f"LATTICE-{f['id'][:8].upper()}",
                "source": {"name": "Lattice PQC Scanner", "url": "https://lattice.security"},
                "ratings": [
                    {
                        "source": {"name": "Lattice"},
                        "severity": f["risk_level"].upper(),
                        "method": "CVSSv3.1",
                        "vector": _risk_to_cvss_vector(f["risk_level"]),
                    }
                ],
                "cwes": [_cwe_for_algorithm(f["algorithm"])],
                "description": (
                    f"{f['algorithm']} at {f['location']} is vulnerable to quantum attacks "
                    f"via {f.get('quantum_algorithm', 'Shor/Grover')}. "
                    f"Estimated break year: {f['break_year_estimate'] or 'unknown'}. "
                    f"Recommended fix: {f['recommended_fix'] or 'Migrate to PQC standard'}."
                ),
                "recommendations": [
                    {
                        "description": f["recommended_fix"] or f"Migrate to {f['fix_standard'] or 'PQC standard'}",
                    }
                ],
                "affects": [{"ref": f"pkg:generic/lattice/{f['algorithm'].lower().replace(' ', '-')}/{f.get('key_size_bits', 'unknown')}"}],
                "properties": {
                    "quantum_vulnerable": True,
                    "break_year_estimate": f["break_year_estimate"] or "unknown",
                    "effort_days": f["effort_days"] or 0,
                },
            }
            vulnerabilities.append(vuln)

    # Service entry for the scan itself
    services = [
        {
            "name": "Lattice PQC Scan",
            "version": "1.0",
            "description": f"Post-quantum cryptography scan for {scan.domain}",
            "properties": {
                "scan_id": str(scan.id),
                "domain": scan.domain,
                "scan_type": "network" if scan.github_url is None else "hybrid",
                "status": scan.status,
                "risk_score": risk_score,
                "total_assets": len(findings),
                "critical_count": counts["critical"],
                "high_count": counts["high"],
                "medium_count": counts["medium"],
                "low_count": counts["low"],
                "safe_count": counts["safe"],
                "started_at": scan.started_at.isoformat() if scan.started_at else None,
                "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
                "compliance_status": compliance,
            },
        }
    ]

    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "metadata": {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "tools": [
                {
                    "name": "Lattice PQC Scanner",
                    "version": "1.0",
                    "vendor": "Lattice Security",
                }
            ],
            "component": {
                "type": "application",
                "name": f"{scan.domain} Cryptography Inventory",
                "version": "1.0",
                "description": f"Cryptographic Bill of Materials for {scan.domain}",
            },
        },
        "components": components,
        "vulnerabilities": vulnerabilities,
        "services": services,
    }


def _risk_to_cvss_vector(risk_level: str) -> str:
    """Map Lattice risk level to approximate CVSS vector."""
    mapping = {
        "critical": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "high": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:L/A:L",
        "medium": "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:N",
        "low": "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:N",
        "safe": "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:N/I:N/A:N",
    }
    return mapping.get(risk_level, "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:N/I:N/A:N")


def _cwe_for_algorithm(algorithm: str) -> int:
    """Map algorithm to relevant CWE for quantum vulnerability."""
    algo_lower = algorithm.lower()
    if "rsa" in algo_lower:
        return 327  # Use of a Broken or Risky Cryptographic Algorithm
    if "ecdsa" in algo_lower or "ecdh" in algo_lower:
        return 327
    if "dh" in algo_lower or "dsa" in algo_lower:
        return 327
    if "aes" in algo_lower:
        return 326  # Inadequate Encryption Strength
    if "sha" in algo_lower or "md5" in algo_lower:
        return 327
    return 327  # Default: Use of a Broken or Risky Cryptographic Algorithm