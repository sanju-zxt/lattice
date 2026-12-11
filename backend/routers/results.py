"""Results router - scan findings + CBOM + compliance summary."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import Scan, Finding, User
from routers.auth import get_current_user
from engines.cbom_generator import generate_cbom
from engines.risk_scorer import count_by_severity
from engines.crypto_classifier import enrich_findings

router = APIRouter(prefix="/results", tags=["results"])


def _own_scan(scan_id: str, user: User, db: Session) -> Scan:
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    if str(scan.user_id) != str(user.id):
        raise HTTPException(status_code=403, detail="Not your scan")
    return scan


@router.get("/{scan_id}")
def get_results(
    scan_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scan = _own_scan(scan_id, user, db)
    findings = db.query(Finding).filter(Finding.scan_id == scan.id).all()
    base_findings = [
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
        }
        for f in findings
    ]
    base_findings = enrich_findings(base_findings)
    base = {
        "scan_id": str(scan.id),
        "domain": scan.domain,
        "status": scan.status,
        "risk_score": scan.risk_score or 0,
        "total_assets": scan.total_assets or 0,
        "critical_count": scan.critical_count or 0,
        "high_count": scan.high_count or 0,
        "medium_count": scan.medium_count or 0,
        "low_count": scan.low_count or 0,
        "safe_count": scan.safe_count or 0,
        "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
        "findings": base_findings,
    }
    base["summary"] = count_by_severity(base_findings)
    return base


@router.get("/{scan_id}/cbom")
def get_cbom(
    scan_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scan = _own_scan(scan_id, user, db)
    findings = db.query(Finding).filter(Finding.scan_id == scan.id).all()
    return generate_cbom(scan, findings)


@router.get("/{scan_id}/compliance")
def get_compliance(
    scan_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scan = _own_scan(scan_id, user, db)
    findings = db.query(Finding).filter(Finding.scan_id == scan.id).all()
    from utils.compliance_mapper import get_compliance_status
    return get_compliance_status(findings)
