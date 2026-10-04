"""KMS router — key lifecycle: create, list, sign, verify, encapsulate, rotate, revoke.

Private keys are persisted sealed under ``LATTICE_MASTER_KEY`` by
:class:`database.key_store.PostgresKeyStore`, so a key created before a deploy
still works after it. Every operation is scoped to the calling user: key IDs are
unguessable but not secret, so a route that skipped the ownership check would
let any authenticated tenant sign with, rotate, or revoke another's key.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.connection import get_db
from database.key_store import PostgresKeyStore, describe_protection
from database.models import User, KeyRecord
from routers.auth import get_current_user
from security.key_manager import key_manager

router = APIRouter(prefix="/keys", tags=["keys"])


def _store(db: Session) -> PostgresKeyStore:
    """Bind the durable store for the life of this request."""
    return PostgresKeyStore(db)


class CreateKeyRequest(BaseModel):
    key_type: str = "signing"  # signing | kem
    purpose: str = "general"


class SignRequest(BaseModel):
    message: str


class VerifyRequest(BaseModel):
    message: str
    signature: str


class EncryptRequest(BaseModel):
    message: str


class DecryptRequest(BaseModel):
    kem_ciphertext: str
    nonce: str
    ciphertext: str
    tag: str


@router.post("/create")
def create_key(req: CreateKeyRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    store = _store(db)
    owner = str(user.id)
    if req.key_type == "kem":
        rec = key_manager.create_kem_key(req.purpose, user_id=owner)
    else:
        rec = key_manager.create_signing_key(req.purpose, user_id=owner)
    # The store writes the row, sealing the private key; the router no longer
    # inserts a "[memory-only]" placeholder that outlived nothing.
    store.save(key_manager.export_record(rec["key_id"]))
    return {**rec, "at_rest": describe_protection(rec)}


@router.get("/list")
def list_keys(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    records = db.query(KeyRecord).filter(KeyRecord.user_id == user.id).all()
    return {
        "keys": [k.key_id for k in records],
        "count": len(records),
        "key_details": key_manager.list_keys(user_id=str(user.id)),
    }


@router.post("/{key_id}/sign")
def sign(key_id: str, req: SignRequest, db: Session = Depends(get_db),
         user: User = Depends(get_current_user)):
    try:
        return key_manager.sign(key_id, req.message, user_id=str(user.id))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/verify")
def verify(key_id: str, req: VerifyRequest, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    try:
        return key_manager.verify(key_id, req.message, req.signature, user_id=str(user.id))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/encrypt")
def encrypt(key_id: str, req: EncryptRequest, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    try:
        return key_manager.encrypt_with_key(key_id, req.message, user_id=str(user.id))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/decrypt")
def decrypt(key_id: str, req: DecryptRequest, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    try:
        return key_manager.decrypt_with_key(
            key_id, req.kem_ciphertext, req.nonce, req.ciphertext, req.tag,
            user_id=str(user.id),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/rotate")
def rotate(key_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    store = _store(db)
    try:
        result = key_manager.rotate_key(key_id, user_id=str(user.id))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    store.save(key_manager.export_record(result["new_key"]))
    store.save(key_manager.export_record(result["old_key"]))
    return result


@router.post("/{key_id}/revoke")
def revoke(key_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    store = _store(db)
    try:
        result = key_manager.revoke_key(key_id, user_id=str(user.id))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    store.save(key_manager.export_record(key_id))
    return result