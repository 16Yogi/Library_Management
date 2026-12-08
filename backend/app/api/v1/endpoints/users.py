from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.api.v1.endpoints.auth import EmailAddress
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user, require_admin
from app.core.database import get_db
from app.models import User
from app.services import users as user_service

router = APIRouter(prefix="/users", tags=["users"])


class UserIn(BaseModel):
    email: EmailAddress
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2)
    phone: str = ""
    member_code: str = Field(min_length=2)
    role: str


class UserUpdate(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    role: str | None = None
    password: str | None = Field(default=None, min_length=8)


class StatusIn(BaseModel):
    is_active: bool


@router.get("")
def list_users(
    q: str = "",
    role: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return user_service.list_users(db, q, role, page, page_size)


@router.post("", status_code=201)
def create_user(body: UserIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return user_service.create_user(db, body.model_dump(), actor.id, client_ip(request))


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    from app.services.auth_service import public_user

    return public_user(user)


@router.get("/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    if actor.role.name.value != "admin" and actor.id != user_id:
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "Not allowed."})
    return user_service.get_user(db, user_id)


@router.put("/{user_id}")
def update_user(user_id: int, body: UserUpdate, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return user_service.update_user(db, user_id, body.model_dump(exclude_unset=True), actor.id, client_ip(request))


@router.patch("/{user_id}/status")
def set_status(user_id: int, body: StatusIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return user_service.set_status(db, user_id, body.is_active, actor.id, client_ip(request))
