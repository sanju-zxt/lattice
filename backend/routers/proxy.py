"""Proxy router — register Lattice PQC proxy domains, status, DNS instructions."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import User, ProxyRecord
from routers.auth import get_current_user
from security.proxy_manager import DEFAULT_KEX, proxy_manager

router = APIRouter(prefix="/proxy", tags=["proxy"])


class AddProxyRequest(BaseModel):
    domain: str
    origin_server: str
    origin_port: str = "443"
    kex: str = DEFAULT_KEX


class RemoveProxyRequest(BaseModel):
    domain: str


@router.post("/add")
def add_proxy(req: AddProxyRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        rec = proxy_manager.add_domain(
            req.domain, req.origin_server, req.origin_port,
            kex=req.kex, user_id=str(user.id),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    if rec.get("status") != "already-registered":
        db.add(ProxyRecord(
            user_id=user.id, domain=rec["domain"], origin_server=req.origin_server,
            algorithm=rec.get("requested_kex", DEFAULT_KEX),
            status=rec.get("status", "configured"),
        ))
        db.commit()
    return rec


@router.get("/list")
def list_proxies(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Scoped to the caller: the registry is per-tenant, not global."""
    records = db.query(ProxyRecord).filter(ProxyRecord.user_id == user.id).all()
    return {
        "proxies": [p.domain for p in records],
        "count": len(records),
        "proxy_configs": proxy_manager.list_proxies(user_id=str(user.id)),
    }


@router.get("/{domain}")
def proxy_status(domain: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Ownership is confirmed against this user's row first, so a domain that
    # exists for someone else is indistinguishable from one that never existed.
    owned = db.query(ProxyRecord).filter(
        ProxyRecord.user_id == user.id, ProxyRecord.domain == domain.lower()
    ).first()
    if owned is None:
        raise HTTPException(status_code=404, detail="Proxy not found")
    return proxy_manager.get_proxy_status(domain, user_id=str(user.id))


@router.delete("/{domain}")
def remove_proxy(domain: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    removed = proxy_manager.remove_domain(domain, user_id=str(user.id))
    if removed.get("status") != "removed":
        raise HTTPException(status_code=404, detail="Proxy not found")
    db.query(ProxyRecord).filter(
        ProxyRecord.user_id == user.id, ProxyRecord.domain == domain.lower()
    ).delete()
    db.commit()
    return removed