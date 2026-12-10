"""Findings router — unified findings across all scans for kanban/remediation."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import Finding, Scan, User
from routers.auth import get_current_user

router = APIRouter(prefix="/findings", tags=["findings"])


@router.get("")
def list_findings(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    severity: str | None = Query(None),
    asset_type: str | None = Query(None),
    quantum_vulnerable: bool | None = Query(None),
    search: str | None = Query(None),
    status: str | None = Query(None),
    scan_id: str | None = Query(None),
    limit: int = Query(500, le=1000),
    offset: int = Query(0, ge=0),
):
    """List findings across all user's scans with filters."""
    query = db.query(Finding).join(Scan).filter(Scan.user_id == user.id)

    if severity:
        query = query.filter(Finding.risk_level == severity)
    if asset_type:
        query = query.filter(Finding.asset_type == asset_type)
    if quantum_vulnerable is not None:
        query = query.filter(Finding.quantum_vulnerable == quantum_vulnerable)
    if status:
        query = query.filter(Finding.status == status)
    if scan_id:
        query = query.filter(Finding.scan_id == scan_id)
    if search:
        query = query.filter(
            Finding.location.ilike(f"%{search}%") | Finding.algorithm.ilike(f"%{search}%")
        )

    total = query.count()
    findings = query.order_by(Finding.risk_level.desc()).offset(offset).limit(limit).all()

    return {
        "findings": [
            {
                "id": str(f.id),
                "scan_id": str(f.scan_id),
                "asset_type": f.asset_type,
                "location": f.location,
                "algorithm": f.algorithm,
                "risk_level": f.risk_level,
                "quantum_vulnerable": f.quantum_vulnerable,
                "quantum_algorithm": f.quantum_algorithm,
                "primitive_family": f.primitive_family,
                "break_year_estimate": f.break_year_estimate,
                "recommended_fix": f.recommended_fix,
                "fix_standard": f.fix_standard,
                "effort_days": f.effort_days,
                "details": f.details,
                "regulatory_impact": f.regulatory_impact,
                "status": f.status,
                "details": f.details,
            }
            for f in findings
        ],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


@router.patch("/{finding_id}")
def update_finding(
    finding_id: str,
    status: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Update finding status (for kanban drag-drop)."""
    finding = db.query(Finding).join(Scan).filter(
        Finding.id == finding_id, Scan.user_id == user.id
    ).first()
    if not finding:
        raise HTTPException(status_code=404, detail="Finding not found")

    valid_statuses = ["open", "in_progress", "review", "verified", "wont_fix"]
    if status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Must be one of: {valid_statuses}")

    finding.status = status
    db.commit()
    return {"id": str(finding.id), "status": finding.status}