"""Scan orchestration router — start scans, poll progress, run scanner tasks."""
import asyncio
import logging
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import Scan, Finding, User, ScanSchedule
from routers.auth import get_current_user
from engines.risk_scorer import calculate_org_risk_score
from scanners.network_scanner import scan_network
from scanners.cert_scanner import scan_certificates
from scanners.code_scanner import scan_code
from scanners.container_scanner import scan_containers
from apscheduler.triggers.cron import CronTrigger

router = APIRouter(prefix="/scan", tags=["scan"])
logger = logging.getLogger(__name__)


class ScanRequest(BaseModel):
    domain: Optional[str] = None
    github_url: Optional[str] = None
    scan_network: bool = True
    scan_code: bool = False
    scan_certs: bool = True
    scan_containers: bool = False


class ScheduleCreate(BaseModel):
    domain: str
    frequency: str = Field(..., description="Cron expression, e.g. '0 2 * * *' for daily at 2 AM")
    depth: str = Field(default="standard", pattern="^(quick|standard|deep)$")
    enabled: bool = True


class ScheduleResponse(BaseModel):
    id: str
    domain: str
    frequency: str
    depth: str
    enabled: bool
    next_run: Optional[datetime]
    created_at: datetime


class ScanHistoryResponse(BaseModel):
    scans: list
    total: int
    page: int
    page_size: int


@router.post("/schedule", response_model=ScheduleResponse)
def create_schedule(
    req: ScheduleCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Create a scheduled scan."""
    try:
        CronTrigger.from_crontab(req.frequency)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid cron expression: {e}")

    # Compute next_run from cron
    trigger = CronTrigger.from_crontab(req.frequency)
    next_run = trigger.get_next_fire_time(None, datetime.utcnow())

    schedule = ScanSchedule(
        user_id=user.id,
        domain=req.domain,
        frequency=req.frequency,
        depth=req.depth,
        enabled=req.enabled,
        next_run=next_run,
    )
    db.add(schedule)
    db.commit()
    db.refresh(schedule)

    return ScheduleResponse(
        id=str(schedule.id),
        domain=schedule.domain,
        frequency=schedule.frequency,
        depth=schedule.depth,
        enabled=schedule.enabled,
        next_run=schedule.next_run,
        created_at=schedule.created_at,
    )


@router.get("/schedules", response_model=list[ScheduleResponse])
def list_schedules(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List all scheduled scans for the current user."""
    schedules = db.query(ScanSchedule).filter(ScanSchedule.user_id == user.id).order_by(desc(ScanSchedule.created_at)).all()
    return [
        ScheduleResponse(
            id=str(s.id),
            domain=s.domain,
            frequency=s.frequency,
            depth=s.depth,
            enabled=s.enabled,
            next_run=s.next_run,
            created_at=s.created_at,
        )
        for s in schedules
    ]


@router.delete("/schedule/{schedule_id}")
def delete_schedule(
    schedule_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Delete a scheduled scan."""
    schedule = db.query(ScanSchedule).filter(
        ScanSchedule.id == schedule_id,
        ScanSchedule.user_id == user.id,
    ).first()
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    db.delete(schedule)
    db.commit()
    return {"message": "Schedule deleted"}


@router.delete("/{scan_id}")
def delete_scan(
    scan_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Delete a scan and its findings (owner only)."""
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    if str(scan.user_id) != str(user.id):
        raise HTTPException(status_code=403, detail="Not your scan")
    db.query(Finding).filter(Finding.scan_id == scan.id).delete(synchronize_session=False)
    db.delete(scan)
    db.commit()
    return {"message": "Scan deleted"}


@router.get("/history", response_model=ScanHistoryResponse)
def scan_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None, description="Filter by status: pending, running, completed, failed"),
    domain: Optional[str] = Query(None, description="Filter by domain (partial match)"),
    date_from: Optional[datetime] = Query(None, description="Filter scans started after this date"),
    date_to: Optional[datetime] = Query(None, description="Filter scans started before this date"),
    risk_min: Optional[float] = Query(None, ge=0, le=100, description="Minimum risk score"),
    risk_max: Optional[float] = Query(None, ge=0, le=100, description="Maximum risk score"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get paginated scan history with filters."""
    query = db.query(Scan).filter(Scan.user_id == user.id)

    if status:
        query = query.filter(Scan.status == status)
    if domain:
        query = query.filter(Scan.domain.ilike(f"%{domain}%"))
    if date_from:
        query = query.filter(Scan.started_at >= date_from)
    if date_to:
        query = query.filter(Scan.started_at <= date_to)
    if risk_min is not None:
        query = query.filter(Scan.risk_score >= risk_min)
    if risk_max is not None:
        query = query.filter(Scan.risk_score <= risk_max)

    total = query.count()
    scans = query.order_by(desc(Scan.started_at)).offset((page - 1) * page_size).limit(page_size).all()

    return ScanHistoryResponse(
        scans=[
            {
                "scan_id": str(s.id),
                "domain": s.domain,
                "status": s.status,
                "risk_score": s.risk_score,
                "total_assets": s.total_assets,
                "critical_count": s.critical_count,
                "high_count": s.high_count,
                "medium_count": s.medium_count,
                "low_count": s.low_count,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            }
            for s in scans
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/start")
def start_scan(
    req: ScanRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not req.domain and not req.github_url:
        raise HTTPException(status_code=400, detail="Provide at least a domain or GitHub URL")

    scan = Scan(
        user_id=user.id,
        domain=req.domain or req.github_url.split("/")[-1] or "unknown",
        github_url=req.github_url,
        status="pending",
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)

    scan_id = str(scan.id)
    background_tasks.add_task(run_scan_pipeline, scan_id, req.model_dump())
    logger.info("Started scan %s for %s", scan_id, req.domain or req.github_url)
    return {"scan_id": scan_id, "status": "queued", "message": "Scan started"}


@router.get("/{scan_id}")
def get_scan_status(
    scan_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    scan = db.query(Scan).filter(Scan.id == scan_id).first()
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    if str(scan.user_id) != str(user.id):
        raise HTTPException(status_code=403, detail="Not your scan")
    return {
        "scan_id": str(scan.id),
        "domain": scan.domain,
        "status": scan.status,
        "risk_score": scan.risk_score,
        "network_progress": float(scan.network_progress or 0),
        "code_progress": float(scan.code_progress or 0),
        "cert_progress": float(scan.cert_progress or 0),
        "container_progress": float(scan.container_progress or 0),
        "started_at": scan.started_at.isoformat() if scan.started_at else None,
        "created_at": scan.created_at.isoformat() if scan.created_at else None,
        "completed_at": scan.completed_at.isoformat() if scan.completed_at else None,
    }


async def run_scan_pipeline(scan_id: str, req: dict):
    """Execute the scan pipeline in the background, updating progress live."""
    import datetime
    import shutil
    import tempfile

    from database.connection import SessionLocal
    from database.models import Finding as FindingModel
    from engines.risk_scorer import count_by_severity, score_breakdown

    # Only pass fields that are actually columns, so extra diagnostic keys on a
    # finding (items_checked, inferred, components, ...) cannot break the insert.
    columns = {c.name for c in FindingModel.__table__.columns}

    db = SessionLocal()
    checkout: str | None = None
    try:
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        if not scan:
            return
        scan.status = "running"
        db.commit()

        domain = req.get("domain")
        github_url = req.get("github_url")

        findings: list[dict] = []

        # A repository is cloned at most once and shared by the code and
        # container scanners, which both need files on disk to say anything true.
        if github_url and (req.get("scan_code") or req.get("scan_containers")):
            checkout = tempfile.mkdtemp(prefix="lattice-scan-")
            try:
                await asyncio.to_thread(_clone_repo, github_url, checkout)
            except Exception as exc:  # noqa: BLE001
                logger.warning("clone of %s failed: %s", github_url, exc)
                shutil.rmtree(checkout, ignore_errors=True)
                checkout = None

        # -- Container scan (Dockerfiles + manifests) ---------------------
        if req.get("scan_containers"):
            scan.container_progress = 10
            db.commit()
            findings.extend(await scan_containers(github_url or domain, local_path=checkout))
            scan.container_progress = 100
            db.commit()

        # -- Code scan (semgrep / regex) ---------------------------------
        if req.get("scan_code"):
            scan.code_progress = 10
            db.commit()
            findings.extend(await scan_code(github_url, local_path=checkout))
            scan.code_progress = 100
            db.commit()

        # -- Certificate scan (crt.sh) ------------------------------------
        if req.get("scan_certs"):
            scan.cert_progress = 10
            db.commit()
            findings.extend(await scan_certificates(domain))
            scan.cert_progress = 100
            db.commit()

        # -- Network scan (sslyze / TLS) ----------------------------------
        if req.get("scan_network"):
            scan.network_progress = 10
            db.commit()
            findings.extend(await scan_network(domain))
            scan.network_progress = 100
            db.commit()

        # Persist only real vulnerability findings and coverage gaps. Verified
        # clean notes are kept too, so the audit trail proves what was examined.
        for finding in findings:
            db.add(FindingModel(scan_id=scan.id,
                                **{k: v for k, v in finding.items() if k in columns}))
        db.commit()

        counts = count_by_severity(findings)
        breakdown = score_breakdown(findings)
        scan.critical_count = counts["critical"]
        scan.high_count = counts["high"]
        scan.medium_count = counts["medium"]
        scan.low_count = counts["low"]
        scan.safe_count = counts["safe"]
        scan.total_assets = counts["total"]
        scan.risk_score = breakdown["risk_score"]
        scan.risk_breakdown = breakdown
        scan.status = "completed"
        scan.completed_at = datetime.datetime.utcnow()
        db.commit()
        logger.info("Completed scan %s risk=%s (%d assets, %d Shor-exposed)",
                    scan_id, scan.risk_score, counts["total"], counts["shor_broken"])
    except Exception as e:
        scan = db.query(Scan).filter(Scan.id == scan_id).first()
        if scan:
            scan.status = "failed"
            db.commit()
        logger.error("Scan %s failed: %s", scan_id, str(e))
    finally:
        if checkout:
            shutil.rmtree(checkout, ignore_errors=True)
        db.close()


def _clone_repo(url: str, dest: str) -> None:
    from git import Repo

    Repo.clone_from(url, dest, depth=1)