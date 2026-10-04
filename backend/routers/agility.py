"""Crypto Agility router — register apps, switch algorithms, migration benefit."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from database.models import User
from routers.auth import get_current_user
from security.agility_layer import agility_layer

router = APIRouter(prefix="/agility", tags=["agility"])


class RegisterAppRequest(BaseModel):
    app_name: str


class UpdateAlgorithmRequest(BaseModel):
    app_name: str
    new_algorithm: str


@router.post("/register")
def register_app(req: RegisterAppRequest, user: User = Depends(get_current_user)):
    try:
        return agility_layer.register_app(req.app_name)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/algorithms")
def list_algorithms(user: User = Depends(get_current_user)):
    from security.agility_layer import APPROVED_SUITES
    return {"algorithms": APPROVED_SUITES}


@router.get("/apps")
def list_apps(user: User = Depends(get_current_user)):
    return agility_layer.list_apps()


@router.post("/update")
def update_algorithm(req: UpdateAlgorithmRequest, user: User = Depends(get_current_user)):
    try:
        return agility_layer.update_algorithm(req.app_name, req.new_algorithm)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/benefit")
def migration_benefit(req: UpdateAlgorithmRequest, user: User = Depends(get_current_user)):
    """Return the estimated benefit of migrating this app's crypto."""
    try:
        return agility_layer.get_migration_benefit(req.app_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))