"""Zero Trust router — enroll workloads, issue ML-DSA-65 proofs, enforce policy.

Backs the Zero Trust layer. The frontend previously kept enrolled services in
React state only; every route here touches the real identity store.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.models import User, ServiceIdentity
from routers.auth import get_current_user
from security.zero_trust import zero_trust, POLICY, evaluate_credential

router = APIRouter(prefix="/zerotrust", tags=["zerotrust"])


class EnrollRequest(BaseModel):
    service_name: str


class AttestRequest(BaseModel):
    service_name: str
    audience: str = "lattice"


class VerifyRequest(BaseModel):
    service_name: str
    payload: str
    signature: str
    algorithm: str


class PolicyCheckRequest(BaseModel):
    algorithm: str


class SessionRequest(BaseModel):
    caller: str
    callee: str


def _persist(db: Session, user: User, service_name: str) -> None:
    secrets = zero_trust.server_secrets(service_name)
    public = zero_trust.public_identity(service_name)
    db.add(
        ServiceIdentity(
            user_id=user.id,
            service_name=public["service_name"],
            identity_public_key=public["identity_public_key"],
            kem_public_key=public["kem_public_key"],
            # Persisted so issued proofs can still be verified after a restart.
            # Never returned by any route.
            identity_secret_key=secrets["identity_secret_key"],
            status=public["status"],
        )
    )
    db.commit()


@router.get("/policy")
def get_policy(user: User = Depends(get_current_user)):
    """The access policy this layer enforces."""
    return POLICY


@router.post("/enroll")
def enroll(req: EnrollRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if zero_trust.is_enrolled(req.service_name):
        raise HTTPException(status_code=409, detail="Service is already enrolled")
    try:
        rec = zero_trust.enroll(req.service_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    _persist(db, user, rec["service_name"])
    return rec


@router.get("/services")
def list_services(user: User = Depends(get_current_user)):
    services = zero_trust.list_services()
    return {"services": [s["service_name"] for s in services], "count": len(services),
            "service_details": services}


@router.delete("/services/{service_name}")
def unenroll(service_name: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    try:
        rec = zero_trust.unenroll(service_name)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    db.query(ServiceIdentity).filter(
        ServiceIdentity.user_id == user.id, ServiceIdentity.service_name == service_name
    ).delete()
    db.commit()
    return rec


@router.post("/attest")
def attest(req: AttestRequest, user: User = Depends(get_current_user)):
    """Issue a genuine ML-DSA-65 access proof for an enrolled service."""
    try:
        return zero_trust.attest(req.service_name, req.audience)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/verify")
def verify(req: VerifyRequest, user: User = Depends(get_current_user)):
    """Verify a proof and apply the access policy."""
    decision = zero_trust.verify_attestation(
        {
            "service_name": req.service_name,
            "algorithm": req.algorithm,
            "payload": req.payload,
            "signature": req.signature,
        }
    )
    return decision


@router.post("/policy/check")
def policy_check(req: PolicyCheckRequest, user: User = Depends(get_current_user)):
    """Ask what the policy would do with a given signature algorithm.

    Exposed so the refusal of classical algorithms is demonstrable without
    having to first enroll a service and mint a token.
    """
    return evaluate_credential(req.algorithm)


@router.post("/session")
def session(req: SessionRequest, user: User = Depends(get_current_user)):
    """Derive an ML-KEM-768 session secret between two enrolled services."""
    try:
        return zero_trust.negotiate_session(req.caller, req.callee)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))