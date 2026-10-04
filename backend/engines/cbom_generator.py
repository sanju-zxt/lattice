import json
import uuid
from datetime import datetime
from engines.risk_scorer import calculate_org_risk_score, count_by_severity
from utils.compliance_mapper import get_compliance_status

def generate_cbom(scan, findings):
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
            "regulatory_impact": f.regulatory_impact
        }
        for f in findings
    ]
    counts = count_by_severity(finding_dicts)
    risk_score = calculate_org_risk_score(finding_dicts)
    compliance = get_compliance_status(findings)
    phase1 = [f for f in finding_dicts if f["risk_level"] == "critical"]
    phase2 = [f for f in finding_dicts if f["risk_level"] == "high"]
    phase3 = [f for f in finding_dicts if f["risk_level"] == "medium"]
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "metadata": {
            "timestamp": datetime.utcnow().isoformat(),
            "generator": "Lattice PQC Scanner v1.0",
            "organization": {"domain": scan.domain},
            "scan_id": str(scan.id),
            "quantum_risk_score": risk_score,
            "compliance_status": compliance
        },
        "cryptographic_assets": finding_dicts,
        "summary": {
            "total_assets": len(findings),
            "critical": counts["critical"],
            "high": counts["high"],
            "medium": counts["medium"],
            "low": counts["low"],
            "quantum_safe": counts["safe"],
            "overall_risk_score": risk_score,
            "compliance_status": "NON_COMPLIANT" if counts["critical"] > 0 else "AT_RISK"
        },
        "migration_roadmap": {
            "phase_1": {"title": "Fix Critical", "timeframe": "0-30 days", "items": phase1[:10]},
            "phase_2": {"title": "Fix High", "timeframe": "30-90 days", "items": phase2[:10]},
            "phase_3": {"title": "Fix Medium", "timeframe": "90-180 days", "items": phase3[:10]},
            "phase_4": {"title": "Enable Lattice Layer", "timeframe": "Instant", "items": [
                "Enable Lattice Proxy — zero code change, quantum safe in 10 minutes",
                "Install Lattice SDK — one import, entire codebase quantum safe",
                "Issue Lattice Certificate — ML-DSA-65, quantum safe for 30 years",
                "Enable Lattice KMS — quantum safe key management via API",
                "Enable Lattice Zero Trust — every internal connection quantum safe",
                "Enable Lattice Agility — future proof forever, auto-updates"
            ]}
        }
    }