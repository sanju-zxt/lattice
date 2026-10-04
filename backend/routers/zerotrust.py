"""Zero Trust router — enroll workloads, issue ML-DSA-65 proofs, enforce policy.

Backs the Zero Trust layer. The frontend previously kept enrolled services in
React state only; every route here touches the real identity store.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

import base64
import json
import logging
import os

from database.connection import get_db
from database.models import User, ServiceIdentity
from routers.auth import get_current_user
from security.zero_trust import zero_trust, POLICY, evaluate_credential
from utils import crypto

router = APIRouter(prefix="/zerotrust", tags=["zerotrust"])

log = logging.getLogger("lattice.zerotrust")

# AAD binds a sealed key to its purpose, so a sealed ML-KEM key cannot be
# substituted for a sealed ML-DSA key in the same column.
_IDENTITY_AAD = b"lattice:zerotrust:identity-secret"
_KEM_AAD = b"lattice:zerotrust:kem-secret"


def _master_key() -> str:
    """The at-rest key material, or fail loudly rather than store secrets in the clear.

    ``LATTICE_MASTER_KEY`` is treated as raw passphrase material and base64url
    encoded here, because the sealing primitive derives its AES key by HKDF over
    the decoded bytes. Accepting an arbitrary operator-chosen string avoids
    failing at the first enrollment with a bare padding error.
    """
    raw = os.getenv("LATTICE_MASTER_KEY", "").strip()
    if not raw:
        raise HTTPException(
            status_code=503,
            detail=(
                "LATTICE_MASTER_KEY is not set, so workload identity secrets cannot "
                "be sealed at rest. Refusing to store them in plaintext."
            ),
        )
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _seal(master: str, plaintext: str, aad: bytes) -> str:
    envelope = crypto.encrypt_data(master, plaintext, aad=aad)
    return json.dumps(envelope, separators=(",", ":"))


def _unseal(master: str, envelope_json: str, aad: bytes) -> str:
    envelope = json.loads(envelope_json)
    return crypto.decrypt_data(
        master,
        envelope["nonce"],
        envelope["ciphertext"],
        envelope["tag"],
        aad=aad,
    )


class EnrollRequest(BaseModel):
    service_name: str


class AttestRequest(BaseModel):
    service_name: str
    audience: str = "lattice"


class PolicyCheckRequest(BaseModel):
    algorithm: str


class SessionRequest(BaseModel):
    caller: str
    callee: str


def _persist(db: Session, user: User, service_name: str) -> None:
    """Store the identity, with both secret keys sealed under the master key."""
    master = _master_key()
    secrets = zero_trust.server_secrets(service_name)
    public = zero_trust.public_identity(service_name)
    db.add(
        ServiceIdentity(
            user_id=user.id,
            service_name=public["service_name"],
            identity_public_key=public["identity_public_key"],
            kem_public_key=public["kem_public_key"],
            identity_secret_key=_seal(master, secrets["identity_secret_key"], _IDENTITY_AAD),
            kem_secret_key=_seal(master, secrets["kem_secret_key"], _KEM_AAD),
            status=public["status"],
        )
    )
    db.commit()


def restore_identities(db: Session) -> int:
    """Reload enrolled workloads into the process after a restart.

    Without this, every identity is lost on restart and previously issued proofs
    stop verifying, which would make the layer look broken rather than empty.
    Returns the number of identities restored.
    """
    master = _master_key()
    rows = db.query(ServiceIdentity).filter(ServiceIdentity.status == "active").all()
    restored = 0
    for row in rows:
        try:
            identity_secret = _unseal(master, row.identity_secret_key, _IDENTITY_AAD)
            kem_secret = _unseal(master, row.kem_secret_key, _KEM_AAD)
        except Exception as exc:  # noqa: BLE001 - one bad row must not block startup
            log.warning(
                "zerotrust: could not restore %s (%s): %s", row.service_name, row.id, exc
            )
            continue
        zero_trust.restore(
            service_name=row.service_name,
            identity_public_key=row.identity_public_key,
            identity_secret_key=identity_secret,
            kem_public_key=row.kem_public_key,
            kem_secret_key=kem_secret,
            enrolled_at=row.enrolled_at.isoformat() if row.enrolled_at else None,
            attestation_count=row.attestation_count or 0,
        )
        restored += 1
    return restored


def _owned(db: Session, user: User, service_name: str) -> ServiceIdentity:
    """Fetch an identity, enforcing that it belongs to the calling user.

    Without this the routes would operate on the process-global registry, so any
    authenticated user could list, attest with, or open a session against a
    workload enrolled by somebody else.
    """
    row = (
        db.query(ServiceIdentity)
        .filter(
            ServiceIdentity.user_id == user.id,
            ServiceIdentity.service_name == service_name,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Service is not enrolled")
    return row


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
def list_services(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """List the calling user's own workloads only."""
    rows = db.query(ServiceIdentity).filter(ServiceIdentity.user_id == user.id).all()
    names = {row.service_name for row in rows}
    services = [s for s in zero_trust.list_services() if s["service_name"] in names]
    return {"services": sorted(names), "count": len(names),
            "service_details": services}


@router.delete("/services/{service_name}")
def unenroll(service_name: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _owned(db, user, service_name)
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
def attest(req: AttestRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Issue a genuine ML-DSA-65 access proof for an enrolled service."""
    _owned(db, user, req.service_name)
    try:
        return zero_trust.attest(req.service_name, req.audience)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


class VerifyRequest(BaseModel):
    service_name: str
    payload: str
    signature: str
    algorithm: str
    audience: str = "lattice"


@router.post("/verify")
def verify(req: VerifyRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Verify a proof and apply the access policy.

    The audience is enforced: a token minted for another relying party is
    rejected even though its ML-DSA-65 signature is perfectly valid.
    """
    _owned(db, user, req.service_name)
    decision = zero_trust.verify_attestation(
        {
            "service_name": req.service_name,
            "algorithm": req.algorithm,
            "payload": req.payload,
            "signature": req.signature,
        },
        expected_audience=req.audience,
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
def session(req: SessionRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Derive an ML-KEM-768 session secret between two enrolled services."""
    _owned(db, user, req.caller)
    _owned(db, user, req.callee)
    try:
        return zero_trust.negotiate_session(req.caller, req.callee)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))