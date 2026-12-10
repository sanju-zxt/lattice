"""Dashboard router - aggregate stats for the interactive home view."""
from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import Finding, Scan, User
from routers.auth import get_current_user
from security.agility_layer import agility_layer
from security.cert_authority import lattice_ca
from security.key_manager import key_manager
from security.proxy_manager import proxy_manager

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
def dashboard_stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    scans = db.query(Scan).filter(Scan.user_id == user.id).order_by(Scan.started_at.desc()).limit(100).all()
    total_scans = len(scans)
    completed = [s for s in scans if s.status == "completed"]
    avg_risk = round(sum((s.risk_score or 0) for s in completed) / len(completed), 1) if completed else 0

    finding_counts = (
        db.query(Finding.risk_level, func.count(Finding.id))
        .join(Scan, Finding.scan_id == Scan.id)
        .filter(Scan.user_id == user.id)
        .group_by(Finding.risk_level)
        .all()
    )
    severities = {level: count for level, count in finding_counts}

    try:
        q_counts = (
            db.query(Finding.quantum_vulnerable, func.count(Finding.id))
            .join(Scan, Finding.scan_id == Scan.id)
            .filter(Scan.user_id == user.id)
            .group_by(Finding.quantum_vulnerable)
            .all()
        )
        q_map = {bool(k): v for k, v in q_counts}
        quantum_vuln = q_map.get(True, 0)
    except Exception:
        quantum_vuln = 0

    try:
        crit_q = (
            db.query(func.count(Finding.id))
            .join(Scan, Finding.scan_id == Scan.id)
            .filter(Scan.user_id == user.id, Finding.risk_level == "critical", Finding.quantum_vulnerable == True)  # noqa: E712
            .scalar()
        ) or 0
        high_q = (
            db.query(func.count(Finding.id))
            .join(Scan, Finding.scan_id == Scan.id)
            .filter(Scan.user_id == user.id, Finding.risk_level == "high", Finding.quantum_vulnerable == True)  # noqa: E712
            .scalar()
        ) or 0
    except Exception:
        crit_q, high_q = 0, 0

    last7 = datetime.utcnow() - timedelta(days=7)
    scans7 = db.query(Scan).filter(Scan.user_id == user.id, Scan.started_at >= last7).count()

    recent = []
    for s in scans[:20]:
        fc = (s.critical_count or 0) + (s.high_count or 0) + (s.medium_count or 0) + (s.low_count or 0) + (s.safe_count or 0)
        recent.append(
            {
                "id": str(s.id),
                "scan_id": str(s.id),
                "domain": s.domain,
                "status": s.status,
                "risk_score": s.risk_score,
                "created_at": s.started_at.isoformat() if s.started_at else None,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "findings_count": fc,
                "quantum_vulnerable_findings": 0,
            }
        )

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
        "quantum_vulnerable_findings": quantum_vuln,
        "critical_quantum_findings": crit_q,
        "high_quantum_findings": high_q,
        "certs_found": None,
        "valid_certs": None,
        "expiring_certs": None,
        "recent_scans": recent[:5],
        "all_scans": recent,
        "layers": {
            "sdk_keys": len(key_manager.list_keys()),
            "proxies": len(proxy_manager.list_proxies()),
            "certs_issued": len(lattice_ca.list_certificates()),
            "agility_apps": len(agility_layer.list_apps()),
        },
    }


@router.get("/risk-trend")
def risk_trend(days: int = 30, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    since = datetime.utcnow() - timedelta(days=max(1, min(days, 90)))
    scans = (
        db.query(Scan)
        .filter(Scan.user_id == user.id, Scan.status == "completed", Scan.started_at >= since)
        .order_by(Scan.started_at.asc())
        .all()
    )
    buckets = defaultdict(list)
    for s in scans:
        if s.started_at and s.risk_score is not None:
            d = s.started_at.date().isoformat()
            buckets[d].append(float(s.risk_score))
    trend = []
    for d in sorted(buckets.keys()):
        vals = buckets[d]
        trend.append({"date": d, "avg_risk": round(sum(vals) / len(vals), 1), "count": len(vals)})
    return {"trend": trend}
