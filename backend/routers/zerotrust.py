"""Zero Trust router — enroll workloads, issue ML-DSA-65 proofs, enforce policy.

Backs the Zero Trust layer. The frontend previously kept enrolled services in
React state only; every route here touches the real identity store.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

import logging

# Register the Zero Trust tables on the shared SQLAlchemy Base. This import
# must stay at the top: main.py imports this module while building the app,
# which is before the lifespan runs Base.metadata.create_all, so tables defined
# in database/zt_models.py are known to metadata by the time it runs.
from database import zt_models  # noqa: F401
from database.connection import get_db
from database.models import User, ServiceIdentity
from database.zt_models import ZTAuditEvent
from engines import quantum_engine
from routers.auth import get_current_user
from security import secret_store
from security.secret_store import MasterKeyMissing, require_master_key
from security.zero_trust import (
    POLICY,
    REQUIRED_SIGNATURE_ALGORITHM,
    SESSION_KEY_ALGORITHM,
    evaluate_credential,
    zero_trust,
)
from utils import crypto

router = APIRouter(prefix="/zerotrust", tags=["zerotrust"])

log = logging.getLogger("lattice.zerotrust")

# AAD binds a sealed key to its purpose, so a sealed ML-KEM key cannot be
# substituted for a sealed ML-DSA key in the same column.
_IDENTITY_AAD = b"lattice:zerotrust:identity-secret"
_KEM_AAD = b"lattice:zerotrust:kem-secret"


def _master_key() -> str:
    """The at-rest key, or fail loudly rather than store secrets in the clear.

    Thin wrapper so route code reads as policy rather than key derivation; the
    sealing itself lives in security.secret_store, shared with the KMS.
    """
    try:
        return require_master_key()
    except MasterKeyMissing as exc:
        raise HTTPException(status_code=503, detail=str(exc))


def _seal(master: str, plaintext: str, aad: bytes) -> str:
    return secret_store.seal(plaintext, aad, master=master)


def _unseal(master: str, envelope_json: str, aad: bytes) -> str:
    return secret_store.unseal(envelope_json, aad, master=master)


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


def _restore_row(db: Session, row: ServiceIdentity, master: str) -> bool:
    """Load one persisted identity row back into the process registry.

    Shared by the startup restore and by reinstate, so both unseal, validate
    and hydrate identically. Returns False when the row cannot be read; one
    bad row must never take the layer down.
    """
    try:
        identity_secret = _unseal(master, row.identity_secret_key, _IDENTITY_AAD)
        kem_secret = _unseal(master, row.kem_secret_key, _KEM_AAD)
        zero_trust.restore(
            service_name=row.service_name,
            identity_public_key=row.identity_public_key,
            identity_secret_key=identity_secret,
            kem_public_key=row.kem_public_key,
            kem_secret_key=kem_secret,
            enrolled_at=row.enrolled_at.isoformat() if row.enrolled_at else None,
            attestation_count=row.attestation_count or 0,
        )
    except Exception as exc:  # noqa: BLE001 - one bad row must not block startup
        log.warning(
            "zerotrust: could not restore %s (%s): %s", row.service_name, row.id, exc
        )
        return False
    return True


def restore_identities(db: Session) -> int:
    """Reload enrolled workloads into the process after a restart.

    Without this, every identity is lost on restart and previously issued proofs
    stop verifying, which would make the layer look broken rather than empty.
    Revoked rows are filtered out here, so revocation survives a restart too.
    Returns the number of identities restored.
    """
    master = _master_key()
    rows = db.query(ServiceIdentity).filter(ServiceIdentity.status == "active").all()
    return sum(1 for row in rows if _restore_row(db, row, master))


def _audit(
    db: Session,
    user: User,
    event: str,
    outcome: str,
    *,
    service_name: str | None = None,
    resource: str | None = None,
    detail: str | None = None,
) -> None:
    """Append one event to the Zero Trust audit trail.

    The trail is plain rows in PostgreSQL, so it survives a restart exactly the
    way enrolled identities do and stays reviewable by an operator afterwards.
    It is tenant-scoped through ``user_id``: an operator only ever reviews the
    actions taken against their own workloads.
    """
    db.add(
        ZTAuditEvent(
            user_id=user.id,
            service_name=service_name,
            event=event,
            outcome=outcome,
            actor=user.email,
            resource=resource,
            detail=detail,
        )
    )
    db.commit()


def _event_dict(event: ZTAuditEvent) -> dict:
    return {
        "id": str(event.id),
        "service_name": event.service_name,
        "event": event.event,
        "outcome": event.outcome,
        "actor": event.actor,
        "resource": event.resource,
        "detail": event.detail,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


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
    _audit(
        db, user, "enroll", "enrolled", service_name=rec["service_name"],
        detail=f"Keys generated: {rec['identity_algorithm']} identity, "
               f"{rec['session_algorithm']} session",
    )
    return rec


def _algorithm_of(tag: str, expected_kind: str, algorithm: str) -> str:
    """The algorithm a stored public key really is, read from its key tag.

    Not the algorithm we assume was used: the tag is part of the key material
    itself, so a corrupted column reports itself instead of being relabelled.
    """
    try:
        kind = crypto.key_kind(tag)
    except ValueError:
        return "unknown"
    return algorithm if kind == expected_kind else kind


@router.get("/services")
def list_services(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """The caller's workload inventory.

    The database row is authoritative for status and attestation metadata
    (what survives a restart); the process registry supplies what is live right
    now. Previously this listed only registry contents, so a revoked or
    not-yet-restored workload silently vanished from the inventory.
    """
    rows = db.query(ServiceIdentity).filter(ServiceIdentity.user_id == user.id).all()
    rows.sort(key=lambda row: row.service_name)
    details = []
    for row in rows:
        live = (
            zero_trust.public_identity(row.service_name)
            if zero_trust.is_enrolled(row.service_name)
            else None
        )
        identity_algorithm = (
            live["identity_algorithm"]
            if live
            else _algorithm_of(row.identity_public_key, "mldsa-pub", REQUIRED_SIGNATURE_ALGORITHM)
        )
        session_algorithm = (
            live["session_algorithm"]
            if live
            else _algorithm_of(row.kem_public_key, "mlkem-pub", SESSION_KEY_ALGORITHM)
        )
        details.append({
            "service_name": row.service_name,
            "status": row.status,
            "identity_algorithm": identity_algorithm,
            "session_algorithm": session_algorithm,
            "post_quantum_effective_bits": quantum_engine.assess(
                identity_algorithm
            ).post_quantum_effective_bits,
            "attestation_count": row.attestation_count or 0,
            "enrolled_at": row.enrolled_at.isoformat() if row.enrolled_at else None,
            "last_attested_at": row.last_attested_at.isoformat() if row.last_attested_at else None,
            "in_process": live is not None,
        })
    return {
        "services": [row.service_name for row in rows],
        "count": len(rows),
        "service_details": details,
    }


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
    # The workload row is gone, but the trail of what happened to it is not.
    _audit(
        db, user, "unenroll", "removed", service_name=service_name,
        detail="Identity deleted; key material destroyed",
    )
    return rec


@router.post("/attest")
def attest(req: AttestRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Issue a genuine ML-DSA-65 access proof for an enrolled service."""
    row = _owned(db, user, req.service_name)
    if row.status != "active":
        raise HTTPException(status_code=403, detail=f"Service is {row.status}")
    try:
        token = zero_trust.attest(req.service_name, req.audience)
    except ValueError as exc:
        _audit(db, user, "attest", "denied", service_name=req.service_name, detail=str(exc))
        raise HTTPException(status_code=404, detail=str(exc))

    # Persist the attestation metadata: previously the count lived only in the
    # process and last_attested_at was never written, so a restart reset the
    # inventory to "0 proofs, never attested".
    row.last_attested_at = datetime.utcnow()
    row.attestation_count = token["attestation_count"]
    db.commit()
    _audit(
        db, user, "attest", "issued", service_name=req.service_name,
        detail=f"{token['algorithm']} proof for audience {req.audience!r}, "
               f"valid until {token['expires_at']}",
    )
    return token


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
    _audit(
        db, user, "verify",
        "allowed" if decision["allowed"] else "denied",
        service_name=req.service_name,
        detail="; ".join(decision["reasons"]) or "proof verified against the enrolled public key",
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
        result = zero_trust.negotiate_session(req.caller, req.callee)
    except ValueError as exc:
        _audit(db, user, "session", "denied", service_name=req.caller, detail=str(exc))
        raise HTTPException(status_code=404, detail=str(exc))
    except PermissionError as exc:
        _audit(db, user, "session", "denied", service_name=req.caller, detail=str(exc))
        raise HTTPException(status_code=403, detail=str(exc))
    _audit(
        db, user, "session", "derived", service_name=req.caller,
        detail=f"{SESSION_KEY_ALGORITHM} shared secret derived to {req.callee}",
    )
    return result


class AccessRequest(BaseModel):
    service_name: str
    resource: str
    payload: str
    signature: str
    algorithm: str
    audience: str = "lattice"


@router.post("/access")
def access(req: AccessRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """A policy-enforcing gate: may this workload's proof open this resource?

    Unlike ``/verify``, which just reports on a proof, this is the enforcement
    point an operator can point a service at: it requires a proof that is
    currently valid -- right audience, unexpired, signature over the enrolled
    public key, identity neither revoked nor unenrolled -- and records every
    allow and deny in the audit trail with the resource that was requested.
    """
    row = (
        db.query(ServiceIdentity)
        .filter(
            ServiceIdentity.user_id == user.id,
            ServiceIdentity.service_name == req.service_name,
        )
        .first()
    )
    if row is None:
        # Record the attempt before hiding the 404, so probing for workloads
        # that do not belong to this tenant is visible to the operator.
        _audit(
            db, user, "access", "denied",
            service_name=req.service_name, resource=req.resource,
            detail="Service is not enrolled for this tenant",
        )
        raise HTTPException(status_code=404, detail="Service is not enrolled")

    decision = zero_trust.verify_attestation(
        {
            "service_name": req.service_name,
            "algorithm": req.algorithm,
            "payload": req.payload,
            "signature": req.signature,
        },
        expected_audience=req.audience,
    )
    _audit(
        db, user, "access",
        "allowed" if decision["allowed"] else "denied",
        service_name=req.service_name, resource=req.resource,
        detail="; ".join(decision["reasons"]) or "valid proof for this resource",
    )
    return {
        "resource": req.resource,
        "access": "granted" if decision["allowed"] else "denied",
        **decision,
    }


@router.post("/services/{service_name}/revoke")
def revoke(service_name: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Revoke an identity: proofs in circulation stop verifying at once.

    Revocation is persisted, not just in-process: ``restore_identities`` only
    reloads rows whose status is ``active``, so a revoked workload stays dead
    across a restart.
    """
    row = _owned(db, user, service_name)
    if row.status == "revoked":
        raise HTTPException(status_code=409, detail="Service is already revoked")
    if zero_trust.is_enrolled(service_name):
        zero_trust.revoke(service_name)
    row.status = "revoked"
    db.commit()
    _audit(
        db, user, "revoke", "revoked", service_name=service_name,
        detail="Existing proofs are denied, new proofs are refused, "
               "and the identity is skipped at restore",
    )
    return {
        "service_name": service_name,
        "status": "revoked",
        "effect": "proofs no longer verify; the identity is not restored at next startup",
    }


@router.post("/services/{service_name}/reinstate")
def reinstate(service_name: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Return a revoked identity to active service, keeping its key material."""
    row = _owned(db, user, service_name)
    if row.status != "revoked":
        raise HTTPException(status_code=409, detail="Service is not revoked")
    if not zero_trust.is_enrolled(service_name):
        # Revoked rows are skipped by the startup restore, so hydration has to
        # be redone from the persisted (still sealed) row. restore() itself
        # brings the identity back as active, so no further transition runs.
        if not _restore_row(db, row, _master_key()):
            raise HTTPException(
                status_code=500,
                detail="Stored identity material could not be unsealed; re-enroll the service",
            )
    elif zero_trust.public_identity(service_name)["status"] != "active":
        zero_trust.reinstate(service_name)
    row.status = "active"
    db.commit()
    _audit(
        db, user, "reinstate", "reinstated", service_name=service_name,
        detail="Identity returned to active service with its original keys",
    )
    return {"service_name": service_name, "status": "active"}


@router.get("/audit")
def list_audit(
    event: str | None = None,
    service_name: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """The operator-reviewable trail: who attested, revoked, or was denied what.

    Read straight from the database rather than process memory, so the trail
    is identical before and after a restart.
    """
    query = db.query(ZTAuditEvent).filter(ZTAuditEvent.user_id == user.id)
    if event:
        query = query.filter(ZTAuditEvent.event == event)
    if service_name:
        query = query.filter(ZTAuditEvent.service_name == service_name)
    rows = query.order_by(ZTAuditEvent.created_at.desc(), ZTAuditEvent.id.desc()).limit(limit).all()
    return {"events": [_event_dict(row) for row in rows], "count": len(rows)}