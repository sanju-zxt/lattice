"""SDK router — PQC primitives: keygen, sign, verify, KEM, encrypt, decrypt, JWT."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from database.models import User
from routers.auth import get_current_user
from security.pqc_sdk import LatticeSDK

router = APIRouter(prefix="/sdk", tags=["sdk"])
sdk = LatticeSDK()


class KeygenRequest(BaseModel):
    key_type: str = "signing"  # signing | kem


class SignRequest(BaseModel):
    secret_key: str
    message: str


class VerifyRequest(BaseModel):
    public_key: str
    message: str
    signature: str


class EncapsulateRequest(BaseModel):
    public_key: str


class DecapsulateRequest(BaseModel):
    secret_key: str
    ciphertext: str


class EncryptRequest(BaseModel):
    shared_secret: str
    plaintext: str


class DecryptRequest(BaseModel):
    shared_secret: str
    nonce: str
    ciphertext: str
    tag: str


class JwtSignRequest(BaseModel):
    secret_key: str
    claims: dict


class JwtVerifyRequest(BaseModel):
    public_key: str
    token: str


@router.post("/keygen")
def keygen(req: KeygenRequest, user: User = Depends(get_current_user)):
    try:
        return sdk.keygen(req.key_type)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/sign")
def sign(req: SignRequest, user: User = Depends(get_current_user)):
    try:
        return sdk.sign(req.secret_key, req.message)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/verify")
def verify(req: VerifyRequest, user: User = Depends(get_current_user)):
    try:
        return sdk.verify(req.public_key, req.message, req.signature)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/encapsulate")
def encapsulate(req: EncapsulateRequest, user: User = Depends(get_current_user)):
    try:
        return sdk.encapsulate(req.public_key)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/decapsulate")
def decapsulate(req: DecapsulateRequest, user: User = Depends(get_current_user)):
    try:
        return sdk.decapsulate(req.secret_key, req.ciphertext)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/encrypt")
def encrypt(req: EncryptRequest, user: User = Depends(get_current_user)):
    try:
        return sdk.encrypt_data(req.shared_secret, req.plaintext)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/decrypt")
def decrypt(req: DecryptRequest, user: User = Depends(get_current_user)):
    try:
        return sdk.decrypt_data(req.shared_secret, req.nonce, req.ciphertext, req.tag)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/jwt/sign")
def jwt_sign(req: JwtSignRequest, user: User = Depends(get_current_user)):
    try:
        return {"token": sdk.jwt_sign(req.secret_key, req.claims)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/jwt/verify")
def jwt_verify(req: JwtVerifyRequest, user: User = Depends(get_current_user)):
    try:
        return sdk.jwt_verify(req.public_key, req.token)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))