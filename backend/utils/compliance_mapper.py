from datetime import datetime

COMPLIANCE_DEADLINES = {
    "CNSA_2.0": {
        "name": "NSA CNSA 2.0",
        "deadline": "2027-01-01",
        "full_migration": "2030-01-01",
        "description": "All new US national security systems must use quantum-safe algorithms",
        "source": "NSA.gov"
    },
    "EU_PQC": {
        "name": "EU PQC Mandate",
        "deadline": "2026-12-31",
        "description": "EU high risk sectors must begin PQC transition",
        "source": "European Commission"
    },
    "NIST": {
        "name": "NIST Full Migration",
        "deadline": "2030-01-01",
        "description": "Full migration away from RSA and ECDSA required",
        "source": "NIST.gov"
    },
    "HIPAA_PQC": {
        "name": "HIPAA PQC Guidance",
        "deadline": "2027-01-01",
        "description": "Healthcare systems must adopt quantum-safe encryption",
        "source": "HHS.gov"
    }
}

def get_compliance_status(findings):
    has_critical = any(
        f.risk_level == "critical" for f in findings
    )
    status = {}
    for key, deadline in COMPLIANCE_DEADLINES.items():
        status[key] = {
            "name": deadline["name"],
            "deadline": deadline["deadline"],
            "status": "NON_COMPLIANT" if has_critical else "AT_RISK",
            "days_remaining": (
                datetime.strptime(deadline["deadline"], "%Y-%m-%d") - datetime.utcnow()
            ).days
        }
    return status