from fastapi import APIRouter, Depends, Request
from typing import Annotated

from pydantic import BaseModel, Field

EmailAddress = Annotated[str, Field(min_length=3, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user
from app.core.database import get_db
from app.models import User
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: EmailAddress
    password: str


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotIn(BaseModel):
    email: EmailAddress


class ResetIn(BaseModel):
    token: str
    password: str = Field(min_length=8)


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    return auth_service.login(db, body.email, body.password, client_ip(request))


@router.post("/refresh")
def refresh(body: RefreshIn, request: Request, db: Session = Depends(get_db)):
    return auth_service.refresh(db, body.refresh_token, client_ip(request))


@router.post("/logout")
def logout(body: RefreshIn, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    auth_service.logout(db, body.refresh_token, user.id, client_ip(request))
    return {"ok": True}


@router.post("/forgot-password")
def forgot(body: ForgotIn, db: Session = Depends(get_db)):
    auth_service.forgot_password(db, body.email)
    return {"ok": True, "message": "If the account exists, a reset token was created."}


@router.post("/reset-password")
def reset(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    auth_service.reset_password(db, body.token, body.password, client_ip(request))
    return {"ok": True}
