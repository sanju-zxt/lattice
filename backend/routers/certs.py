"""Certificate Authority router — issue & verify ML-DSA-65 signed certificates."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import User, CertRecord
from routers.auth import get_current_user
from security.cert_authority import lattice_ca

router = APIRouter(prefix="/certs", tags=["certs"])


class IssueCertRequest(BaseModel):
    domain: str
    days: int = 90


class VerifyCertRequest(BaseModel):
    certificate: dict
    signature: str


@router.post("/issue")
def issue_cert(req: IssueCertRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        cert = lattice_ca.issue_certificate(req.domain, req.days)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    db.add(CertRecord(
        user_id=user.id, domain=req.domain, algorithm="ML-DSA-65",
        certificate_pem=cert["certificate_id"], status="active",
    ))
    db.commit()
    return cert


@router.post("/verify")
def verify_cert(req: VerifyCertRequest, user: User = Depends(get_current_user)):
    return lattice_ca.verify_certificate(req.certificate)


@router.get("/ca")
def get_ca_info(user: User = Depends(get_current_user)):
    return lattice_ca.get_ca_info()


@router.get("/list")
def list_certs(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    records = db.query(CertRecord).filter(CertRecord.user_id == user.id).all()
    issued = lattice_ca.list_certificates()
    return {
        "certificates": [r.domain for r in records],
        "count": len(records),
        "issued_details": issued,
    }