"""KMS router — key lifecycle: create, list, sign, verify, encapsulate, rotate, revoke."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database.connection import get_db
from database.models import User, KeyRecord
from routers.auth import get_current_user
from security.key_manager import key_manager

router = APIRouter(prefix="/keys", tags=["keys"])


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
    if req.key_type == "kem":
        rec = key_manager.create_kem_key(req.purpose)
    else:
        rec = key_manager.create_signing_key(req.purpose)
    db.add(KeyRecord(
        user_id=user.id, key_id=rec["key_id"], key_type=rec["key_type"],
        algorithm=rec["algorithm"], purpose=rec["purpose"],
        public_key=rec["public_key"], encrypted_private_key="[memory-only]",
    ))
    db.commit()
    return rec


@router.get("/list")
def list_keys(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    records = db.query(KeyRecord).filter(KeyRecord.user_id == user.id).all()
    return {
        "keys": [k.key_id for k in records],
        "count": len(records),
        "key_details": key_manager.list_keys(),
    }


@router.post("/{key_id}/sign")
def sign(key_id: str, req: SignRequest, user: User = Depends(get_current_user)):
    try:
        return key_manager.sign(key_id, req.message)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/verify")
def verify(key_id: str, req: VerifyRequest, user: User = Depends(get_current_user)):
    try:
        return key_manager.verify(key_id, req.message, req.signature)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/encrypt")
def encrypt(key_id: str, req: EncryptRequest, user: User = Depends(get_current_user)):
    try:
        return key_manager.encrypt_with_key(key_id, req.message)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/decrypt")
def decrypt(key_id: str, req: DecryptRequest, user: User = Depends(get_current_user)):
    try:
        return key_manager.decrypt_with_key(
            key_id, req.kem_ciphertext, req.nonce, req.ciphertext, req.tag
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/rotate")
def rotate(key_id: str, user: User = Depends(get_current_user)):
    try:
        return key_manager.rotate_key(key_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{key_id}/revoke")
def revoke(key_id: str, user: User = Depends(get_current_user)):
    try:
        return key_manager.revoke_key(key_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))