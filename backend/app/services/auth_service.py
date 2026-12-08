import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, hash_token, new_token, verify_password
from app.models import PasswordResetToken, RefreshToken, Role, RoleName, User, UserProfile
from app.services.platform import audit, utcnow


def seed_admin(db: Session) -> None:
    settings = get_settings()
    if db.scalar(select(Role).limit(1)) is None:
        for name, description in (
            (RoleName.admin, "Full system access"),
            (RoleName.teacher, "Faculty member"),
            (RoleName.student, "Student member"),
        ):
            db.add(Role(name=name, description=description))
        db.flush()
    if db.scalar(select(User).where(User.email == settings.admin_email)) is None:
        role = db.scalar(select(Role).where(Role.name == RoleName.admin))
        user = User(email=settings.admin_email, password_hash=hash_password(settings.admin_password), role_id=role.id)
        db.add(user)
        db.flush()
        db.add(UserProfile(user_id=user.id, full_name=settings.admin_name, member_code="ADMIN-001"))
    db.commit()


def _user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).options(joinedload(User.role), joinedload(User.profile)).where(User.email == email))


def login(db: Session, email: str, password: str, ip: str) -> dict:
    settings = get_settings()
    user = _user_by_email(db, email.lower().strip())
    now = utcnow()
    if user and user.locked_until and user.locked_until > now:
        raise AppError("ACCOUNT_LOCKED", "Too many attempts. Try again later.", 429)
    if user is None or not user.is_active or not verify_password(user.password_hash, password):
        if user is not None:
            user.failed_login_count += 1
            if user.failed_login_count >= settings.login_max_attempts:
                user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
                user.failed_login_count = 0
            db.commit()
        raise AppError("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    raw_refresh = new_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            family_id=secrets.token_hex(16),
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    audit(db, user.id, "auth.login", "user", str(user.id), ip, {})
    db.commit()
    return _tokens(user, raw_refresh)


def refresh(db: Session, raw_refresh: str, ip: str) -> dict:
    settings = get_settings()
    now = utcnow()
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
    if row is None or row.revoked_at is not None or row.expires_at <= now:
        if row is not None and row.revoked_at is not None:
            _revoke_family(db, row.family_id)
            db.commit()
        raise AppError("INVALID_REFRESH", "Refresh token is invalid.", 401)
    user = db.scalar(select(User).options(joinedload(User.role), joinedload(User.profile)).where(User.id == row.user_id))
    if user is None or not user.is_active:
        raise AppError("INVALID_REFRESH", "Refresh token is invalid.", 401)
    row.revoked_at = now
    raw_new = new_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_new),
            family_id=row.family_id,
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    audit(db, user.id, "auth.refresh", "user", str(user.id), ip, {})
    db.commit()
    return _tokens(user, raw_new)


def logout(db: Session, raw_refresh: str, user_id: int, ip: str) -> None:
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_refresh)))
    if row is not None and row.revoked_at is None:
        row.revoked_at = utcnow()
    audit(db, user_id, "auth.logout", "user", str(user_id), ip, {})
    db.commit()


def forgot_password(db: Session, email: str) -> str | None:
    """Always returns None to the API. The raw token is returned here only for tests and logs."""
    user = _user_by_email(db, email.lower().strip())
    if user is None or not user.is_active:
        return None
    settings = get_settings()
    raw = new_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            expires_at=utcnow() + timedelta(minutes=settings.reset_token_minutes),
        )
    )
    db.commit()
    return raw


def reset_password(db: Session, raw: str, password: str, ip: str) -> None:
    row = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_token(raw)))
    now = utcnow()
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise AppError("INVALID_RESET", "Reset token is invalid or expired.", 400)
    user = db.get(User, row.user_id)
    user.password_hash = hash_password(password)
    user.failed_login_count = 0
    user.locked_until = None
    row.used_at = now
    _revoke_user_tokens(db, user.id)
    audit(db, user.id, "auth.reset_password", "user", str(user.id), ip, {})
    db.commit()


def _revoke_family(db: Session, family_id: str) -> None:
    now = utcnow()
    rows = db.scalars(select(RefreshToken).where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)))
    for row in rows:
        row.revoked_at = now


def _revoke_user_tokens(db: Session, user_id: int) -> None:
    now = utcnow()
    rows = db.scalars(select(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)))
    for row in rows:
        row.revoked_at = now


def _tokens(user: User, refresh_token: str) -> dict:
    return {
        "access_token": create_access_token(user.id, user.role.name.value),
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": public_user(user),
    }


def public_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role.name.value,
        "is_active": user.is_active,
        "full_name": user.profile.full_name if user.profile else "",
        "phone": user.profile.phone if user.profile else "",
        "member_code": user.profile.member_code if user.profile else "",
    }
