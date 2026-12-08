from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppError
from app.core.security import hash_password
from app.models import Role, RoleName, User, UserProfile
from app.services.auth_service import public_user
from app.services.platform import audit


def list_users(db: Session, q: str, role: str | None, page: int, page_size: int) -> dict:
    stmt = select(User).options(joinedload(User.role), joinedload(User.profile)).order_by(User.id.desc())
    if role:
        stmt = stmt.join(User.role).where(Role.name == RoleName(role))
    if q:
        like = f"%{q}%"
        stmt = stmt.join(User.profile).where(or_(User.email.ilike(like), UserProfile.full_name.ilike(like), UserProfile.member_code.ilike(like)))
    rows = db.scalars(stmt).unique().all()
    start = (page - 1) * page_size
    return {"total": len(rows), "items": [public_user(row) for row in rows[start : start + page_size]]}


def create_user(db: Session, data: dict, actor_id: int, ip: str) -> dict:
    email = data["email"].lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise AppError("EMAIL_TAKEN", "Email is already registered.", 409)
    if db.scalar(select(UserProfile).where(UserProfile.member_code == data["member_code"])):
        raise AppError("MEMBER_CODE_TAKEN", "Member code is already in use.", 409)
    role = db.scalar(select(Role).where(Role.name == RoleName(data["role"])))
    if role is None:
        raise AppError("UNKNOWN_ROLE", "Role does not exist.", 400)
    user = User(email=email, password_hash=hash_password(data["password"]), role_id=role.id, is_active=True)
    db.add(user)
    db.flush()
    db.add(UserProfile(user_id=user.id, full_name=data["full_name"], phone=data.get("phone") or "", member_code=data["member_code"]))
    audit(db, actor_id, "user.create", "user", str(user.id), ip, {"email": email, "role": data["role"]})
    db.commit()
    db.refresh(user)
    user = db.scalar(select(User).options(joinedload(User.role), joinedload(User.profile)).where(User.id == user.id))
    return public_user(user)


def get_user(db: Session, user_id: int) -> dict:
    user = db.scalar(select(User).options(joinedload(User.role), joinedload(User.profile)).where(User.id == user_id))
    if user is None:
        raise AppError("NOT_FOUND", "User not found.", 404)
    return public_user(user)


def update_user(db: Session, user_id: int, data: dict, actor_id: int, ip: str) -> dict:
    user = db.scalar(select(User).options(joinedload(User.role), joinedload(User.profile)).where(User.id == user_id))
    if user is None:
        raise AppError("NOT_FOUND", "User not found.", 404)
    before = public_user(user)
    if "full_name" in data and data["full_name"] is not None:
        user.profile.full_name = data["full_name"]
    if "phone" in data and data["phone"] is not None:
        user.profile.phone = data["phone"]
    if data.get("role"):
        role = db.scalar(select(Role).where(Role.name == RoleName(data["role"])))
        user.role_id = role.id
        user.role = role
    if data.get("password"):
        user.password_hash = hash_password(data["password"])
    audit(db, actor_id, "user.update", "user", str(user.id), ip, {"before": before})
    db.commit()
    db.refresh(user)
    return public_user(user)


def set_status(db: Session, user_id: int, is_active: bool, actor_id: int, ip: str) -> dict:
    user = db.scalar(select(User).options(joinedload(User.role), joinedload(User.profile)).where(User.id == user_id))
    if user is None:
        raise AppError("NOT_FOUND", "User not found.", 404)
    user.is_active = is_active
    audit(db, actor_id, "user.deactivate" if not is_active else "user.activate", "user", str(user.id), ip, {"is_active": is_active})
    db.commit()
    return public_user(user)
