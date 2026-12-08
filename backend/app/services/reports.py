import csv
import io
from decimal import Decimal

from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import (
    Book,
    BookCopy,
    BookIssue,
    BookReservation,
    CopyStatus,
    Fine,
    FinePayment,
    IssueStatus,
    ReservationStatus,
    Role,
    RoleName,
    User,
    UserProfile,
)
from app.services.circulation import fine_dict, issue_dict, reservation_dict
from app.services.platform import utcnow


def dashboard(db: Session, role: str, user_id: int) -> dict:
    if role != "admin":
        issues = db.scalars(
            select(BookIssue).options(joinedload(BookIssue.book), joinedload(BookIssue.user).joinedload(User.profile), joinedload(BookIssue.user).joinedload(User.role), joinedload(BookIssue.return_record)).where(BookIssue.user_id == user_id)
        ).unique().all()
        open_issues = [row for row in issues if row.status == IssueStatus.issued]
        now = utcnow()
        pending = db.scalar(
            select(func.count()).select_from(BookReservation).where(
                BookReservation.user_id == user_id,
                BookReservation.status.in_(("pending", "approved", "ready")),
            )
        )
        return {
            "issued": len(open_issues),
            "overdue": sum(1 for row in open_issues if row.due_at < now),
            "pending_requests": int(pending or 0),
            "history": [issue_dict(row) for row in issues[:8]],
            "due_soon": [issue_dict(row) for row in open_issues if row.due_at >= now][:8],
        }
    now = utcnow()
    users = db.scalar(select(func.count()).select_from(User)) or 0
    students = db.scalar(select(func.count()).select_from(User).join(Role, User.role_id == Role.id).where(Role.name == RoleName.student)) or 0
    teachers = db.scalar(select(func.count()).select_from(User).join(Role, User.role_id == Role.id).where(Role.name == RoleName.teacher)) or 0
    books = db.scalar(select(func.count()).select_from(Book)) or 0
    copies = db.scalar(select(func.count()).select_from(BookCopy)) or 0
    available = db.scalar(select(func.count()).select_from(BookCopy).where(BookCopy.status == CopyStatus.available)) or 0
    issued = db.scalar(select(func.count()).select_from(BookIssue).where(BookIssue.status == IssueStatus.issued)) or 0
    overdue = db.scalar(
        select(func.count()).select_from(BookIssue).where(BookIssue.status == IssueStatus.issued, BookIssue.due_at < now)
    ) or 0
    pending = db.scalar(select(func.count()).select_from(BookReservation).where(BookReservation.status == ReservationStatus.pending)) or 0
    fine_total = db.scalar(select(func.coalesce(func.sum(Fine.amount), 0))) or 0
    paid_total = db.scalar(select(func.coalesce(func.sum(FinePayment.amount), 0))) or 0
    popular = db.execute(
        select(Book.title, func.count(BookIssue.id).label("loans"))
        .join(BookIssue, BookIssue.book_id == Book.id)
        .group_by(Book.id, Book.title)
        .order_by(func.count(BookIssue.id).desc())
        .limit(5)
    ).all()
    active = db.execute(
        select(UserProfile.full_name, func.count(BookIssue.id).label("loans"))
        .join(User, User.id == UserProfile.user_id)
        .join(BookIssue, BookIssue.user_id == User.id)
        .group_by(User.id, UserProfile.full_name)
        .order_by(func.count(BookIssue.id).desc())
        .limit(5)
    ).all()
    return {
        "users": int(users),
        "students": int(students),
        "teachers": int(teachers),
        "books": int(books),
        "copies": int(copies),
        "available": int(available),
        "issued": int(issued),
        "overdue": int(overdue),
        "pending_requests": int(pending),
        "fines_charged": str(fine_total),
        "fines_collected": str(paid_total),
        "most_borrowed": [{"title": title, "loans": loans} for title, loans in popular],
        "most_active": [{"name": name, "loans": loans} for name, loans in active],
    }


def _rows(items: list[dict], columns: list[str]) -> list[list]:
    return [[item.get(column, "") for column in columns] for item in items]


def export_table(items: list[dict], columns: list[str], fmt: str) -> tuple[bytes, str, str]:
    if fmt == "xlsx":
        book = Workbook()
        sheet = book.active
        sheet.append(columns)
        for row in _rows(items, columns):
            sheet.append(row)
        buffer = io.BytesIO()
        book.save(buffer)
        return buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "report.xlsx"
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns)
    writer.writerows(_rows(items, columns))
    return buffer.getvalue().encode("utf-8"), "text/csv", "report.csv"


def member_balance(db: Session, user_id: int) -> str:
    fines = db.scalars(select(Fine).options(joinedload(Fine.payments), joinedload(Fine.adjustments)).where(Fine.user_id == user_id)).unique().all()
    total = Decimal("0.00")
    for fine in fines:
        total += Decimal(fine_dict(fine)["balance"])
    return str(total)
