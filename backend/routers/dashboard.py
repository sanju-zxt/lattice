"""Dashboard router — aggregate stats for the interactive home view."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta
from database.connection import get_db
from database.models import User, Scan, Finding, KeyRecord, ProxyRecord, CertRecord
from routers.auth import get_current_user
from security.key_manager import key_manager
from security.proxy_manager import proxy_manager
from security.cert_authority import lattice_ca
from security.agility_layer import agility_layer

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
def dashboard_stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    scans = db.query(Scan).filter(Scan.user_id == user.id).order_by(Scan.started_at.desc()).limit(100).all()
    total_scans = len(scans)
    completed = [s for s in scans if s.status == "completed"]
    avg_risk = round(sum(s.risk_score or 0 for s in completed) / len(completed), 1) if completed else 0

    finding_counts = (
        db.query(Finding.risk_level, func.count(Finding.id))
        .join(Scan, Finding.scan_id == Scan.id)
        .filter(Scan.user_id == user.id)
        .group_by(Finding.risk_level)
        .all()
    )
    severities = {level: count for level, count in finding_counts}

    last7 = datetime.utcnow() - timedelta(days=7)
    scans7 = db.query(Scan).filter(Scan.user_id == user.id, Scan.started_at >= last7).count()

    return {
        "total_scans": total_scans,
        "completed_scans": len(completed),
        "scans_last_7_days": scans7,
        "avg_risk_score": avg_risk,
        "critical_findings": severities.get("critical", 0),
        "high_findings": severities.get("high", 0),
        "medium_findings": severities.get("medium", 0),
        "low_findings": severities.get("low", 0),
        "total_findings": sum(severities.values()),
        "recent_scans": [
            {
                "id": str(s.id),
                "domain": s.domain,
                "status": s.status,
                "risk_score": s.risk_score,
                "created_at": s.started_at.isoformat() if s.started_at else None,
            }
            for s in scans[:5]
        ],
        "layers": {
            "sdk_keys": len(key_manager.list_keys()),
            "proxies": len(proxy_manager.list_proxies()),
            "certs_issued": len(lattice_ca.list_certificates()),
            "agility_apps": len(agility_layer.list_apps()),
        },
    }