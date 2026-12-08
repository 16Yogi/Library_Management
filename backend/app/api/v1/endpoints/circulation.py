from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user, require_admin
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models import AuditLog, Notification, SystemSetting, User
from app.services import circulation, reports
from app.services.platform import setting, update_setting

router = APIRouter(tags=["circulation"])


class IssueIn(BaseModel):
    user_id: int
    copy_id: int
    branch_id: int | None = None
    condition: str = "good"
    remarks: str = ""


class ReturnIn(BaseModel):
    branch_id: int | None = None
    condition: str = "good"
    remarks: str = ""
    damage_amount: Decimal = Decimal("0")


class ReservationIn(BaseModel):
    book_id: int


class NoteIn(BaseModel):
    note: str = ""


class PayIn(BaseModel):
    amount: Decimal
    method: str = "cash"
    reference: str = ""


class WaiveIn(BaseModel):
    amount: Decimal
    reason: str = Field(min_length=3)


class SettingIn(BaseModel):
    value: dict


def _scope_user(actor: User, user_id: int | None) -> int | None:
    if actor.role.name.value == "admin":
        return user_id
    return actor.id


@router.post("/issues", status_code=201)
def issue(body: IssueIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return circulation.issue_copy(db, body.model_dump(), actor, client_ip(request))


@router.get("/issues")
def issues(
    user_id: int | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    return circulation.list_issues(db, _scope_user(actor, user_id), status, page, page_size)


@router.post("/issues/{issue_id}/return")
def return_book(issue_id: int, body: ReturnIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return circulation.return_copy(db, issue_id, body.model_dump(), actor, client_ip(request))


@router.post("/issues/{issue_id}/renew")
def renew(issue_id: int, request: Request, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    return circulation.renew_issue(db, issue_id, actor, client_ip(request))


@router.post("/issues/{issue_id}/lost")
def lost(issue_id: int, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return circulation.mark_lost(db, issue_id, actor, client_ip(request))


@router.get("/users/{user_id}/borrowing-history")
def history(user_id: int, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    if actor.role.name.value != "admin" and actor.id != user_id:
        raise AppError("FORBIDDEN", "Not allowed.", 403)
    return circulation.list_issues(db, user_id, None, 1, 100)


@router.post("/reservations", status_code=201)
def reserve(body: ReservationIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    return circulation.create_reservation(db, body.book_id, actor, client_ip(request))


@router.get("/reservations")
def reservations(status: str | None = None, user_id: int | None = None, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    return circulation.list_reservations(db, _scope_user(actor, user_id), status)


@router.patch("/reservations/{reservation_id}/approve")
def approve(reservation_id: int, body: NoteIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return circulation.decide_reservation(db, reservation_id, True, actor, body.note, client_ip(request))


@router.patch("/reservations/{reservation_id}/reject")
def reject(reservation_id: int, body: NoteIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return circulation.decide_reservation(db, reservation_id, False, actor, body.note, client_ip(request))


@router.post("/reservations/{reservation_id}/cancel")
def cancel(reservation_id: int, request: Request, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    return circulation.cancel_reservation(db, reservation_id, actor, client_ip(request))


@router.get("/fines")
def fines(user_id: int | None = None, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    scoped = _scope_user(actor, user_id)
    return {"items": circulation.list_fines(db, scoped), "balance": reports.member_balance(db, scoped or actor.id) if scoped else None}


@router.post("/fines/{fine_id}/payments")
def pay(fine_id: int, body: PayIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return circulation.pay_fine(db, fine_id, body.amount, actor, body.method, body.reference, client_ip(request))


@router.post("/fines/{fine_id}/waivers")
def waive(fine_id: int, body: WaiveIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return circulation.waive_fine(db, fine_id, body.amount, body.reason, actor, client_ip(request))


@router.get("/notifications")
def notifications(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    rows = db.scalars(select(Notification).where(Notification.user_id == actor.id).order_by(Notification.id.desc()).limit(50)).all()
    return [{"id": row.id, "title": row.title, "body": row.body, "is_read": row.is_read, "created_at": row.created_at.isoformat() if row.created_at else ""} for row in rows]


@router.post("/notifications/{notification_id}/read")
def read_notification(notification_id: int, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    row = db.get(Notification, notification_id)
    if row is None or row.user_id != actor.id:
        raise AppError("NOT_FOUND", "Notification not found.", 404)
    row.is_read = True
    db.commit()
    return {"ok": True}


@router.get("/reports/dashboard")
def dashboard(db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    data = reports.dashboard(db, actor.role.name.value, actor.id)
    if actor.role.name.value != "admin":
        from sqlalchemy import func

        from app.models import BookCopy, CopyStatus

        data["balance"] = reports.member_balance(db, actor.id)
        data["available_copies"] = int(
            db.scalar(select(func.count()).select_from(BookCopy).where(BookCopy.status == CopyStatus.available)) or 0
        )
    return data


@router.get("/reports/issues")
def report_issues(fmt: str = "", status: str | None = None, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    data = circulation.list_issues(db, None, status, 1, 1000)["items"]
    return _maybe_export(data, ["id", "user_name", "book_title", "issued_at", "due_at", "status"], fmt)


@router.get("/reports/overdue")
def report_overdue(fmt: str = "", db: Session = Depends(get_db), _: User = Depends(require_admin)):
    data = circulation.list_issues(db, None, "issued", 1, 1000)["items"]
    from app.services.platform import utcnow

    now = utcnow().isoformat()
    overdue = [row for row in data if row["due_at"] < now]
    return _maybe_export(overdue, ["id", "user_name", "book_title", "due_at", "status"], fmt)


@router.get("/reports/fines")
def report_fines(fmt: str = "", db: Session = Depends(get_db), _: User = Depends(require_admin)):
    data = circulation.list_fines(db, None)
    return _maybe_export(data, ["id", "user_id", "fine_type", "amount", "paid", "waived", "balance", "charge_date"], fmt)


@router.get("/reports/reservations")
def report_reservations(fmt: str = "", db: Session = Depends(get_db), _: User = Depends(require_admin)):
    data = circulation.list_reservations(db, None, None)
    return _maybe_export(data, ["id", "user_name", "book_title", "status", "reserved_at"], fmt)


@router.get("/reports/inventory")
def report_inventory(fmt: str = "", db: Session = Depends(get_db), _: User = Depends(require_admin)):
    from app.services.catalog import list_books

    data = list_books(db, "", None, 1, 1000)["items"]
    flat = [
        {"id": row["id"], "isbn": row["isbn"], "title": row["title"], "copies": row["copy_count"], "available": row["available_count"]}
        for row in data
    ]
    return _maybe_export(flat, ["id", "isbn", "title", "copies", "available"], fmt)


def _maybe_export(data, columns, fmt: str):
    if fmt in ("csv", "xlsx"):
        content, media, name = reports.export_table(data, columns, fmt)
        return Response(content=content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})
    return {"items": data}


@router.get("/audit-logs")
def audit_logs(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(200)).all()
    return [
        {
            "id": row.id,
            "user_id": row.user_id,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "ip_address": row.ip_address,
            "changes": row.changes,
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows
    ]


@router.get("/settings")
def get_settings(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.scalars(select(SystemSetting).order_by(SystemSetting.key)).all()
    return [{"key": row.key, "value": row.value} for row in rows]


@router.put("/settings/{key}")
def put_setting(key: str, body: SettingIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    row = update_setting(db, key, body.value, actor.id, client_ip(request))
    return {"key": row.key, "value": row.value}


@router.get("/settings/public/loan-policy")
def loan_policy(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return {
        "loan_days": setting(db, "loan_days"),
        "loan_limit": setting(db, "loan_limit"),
        "fine_per_day": setting(db, "fine_per_day"),
    }
