from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.models import AuditLog, Notification, SystemSetting

DEFAULT_SETTINGS = {
    "currency": {"code": "INR"},
    "loan_days": {"student": 14, "teacher": 30},
    "loan_limit": {"student": 3, "teacher": 5},
    "fine_per_day": {"student": "5.00", "teacher": "2.00"},
    "grace_days": {"days": 2},
    "max_renewals": {"count": 1},
    "reservation_hold_hours": {"hours": 48},
    "max_active_reservations": {"count": 2},
    "lost_processing_fee": {"amount": "50.00"},
    "fine_block_threshold": {"amount": "100.00"},
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def seed_settings(db: Session) -> None:
    existing = {row.key for row in db.scalars(select(SystemSetting))}
    for key, value in DEFAULT_SETTINGS.items():
        if key not in existing:
            db.add(SystemSetting(key=key, value=value))
    db.commit()


def setting(db: Session, key: str) -> dict:
    row = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
    if row is None:
        return DEFAULT_SETTINGS[key]
    return row.value


def update_setting(db: Session, key: str, value: dict, actor_id: int, ip: str) -> SystemSetting:
    if key not in DEFAULT_SETTINGS:
        raise AppError("UNKNOWN_SETTING", "Unknown setting", 404)
    row = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
    before = None if row is None else row.value
    if row is None:
        row = SystemSetting(key=key, value=value)
        db.add(row)
    else:
        row.value = value
    audit(db, actor_id, "settings.update", "system_setting", key, ip, {"before": before, "after": value})
    db.commit()
    db.refresh(row)
    return row


def audit(db: Session, user_id: int | None, action: str, entity_type: str, entity_id: str, ip: str, changes: dict) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            ip_address=ip or "",
            changes=changes,
        )
    )


def notify(db: Session, user_id: int, title: str, body: str) -> None:
    db.add(Notification(user_id=user_id, title=title, body=body))


def money(value: str | int | float | Decimal) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def add_days(moment: datetime, days: int) -> datetime:
    return moment + timedelta(days=days)
