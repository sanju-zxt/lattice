"""Proxy router — register Lattice PQC proxy domains, status, DNS instructions."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import User, ProxyRecord
from routers.auth import get_current_user
from security.proxy_manager import proxy_manager

router = APIRouter(prefix="/proxy", tags=["proxy"])


class AddProxyRequest(BaseModel):
    domain: str
    origin_server: str
    origin_port: str = "443"


class RemoveProxyRequest(BaseModel):
    domain: str


@router.post("/add")
def add_proxy(req: AddProxyRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        rec = proxy_manager.add_domain(req.domain, req.origin_server, req.origin_port)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    db.add(ProxyRecord(
        user_id=user.id, domain=req.domain, origin_server=req.origin_server,
        algorithm=rec.get("algorithm", "X25519MLKEM768"),
        status="active",
    ))
    db.commit()
    return rec


@router.get("/list")
def list_proxies(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    records = db.query(ProxyRecord).filter(ProxyRecord.user_id == user.id).all()
    return {
        "proxies": [p.domain for p in records],
        "count": len(records),
        "proxy_configs": proxy_manager.list_proxies(),
    }


@router.get("/{domain}")
def proxy_status(domain: str, user: User = Depends(get_current_user)):
    return proxy_manager.get_proxy_status(domain)


@router.delete("/{domain}")
def remove_proxy(domain: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    proxy_manager.remove_domain(domain)
    db.query(ProxyRecord).filter(
        ProxyRecord.user_id == user.id, ProxyRecord.domain == domain
    ).delete()
    db.commit()
    return {"domain": domain, "status": "removed"}