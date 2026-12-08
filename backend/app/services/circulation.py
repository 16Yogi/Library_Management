from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppError
from app.models import (
    ACTIVE_RESERVATIONS,
    Book,
    BookCopy,
    BookIssue,
    BookRenewal,
    BookReservation,
    BookReturn,
    CopyCondition,
    CopyStatus,
    Fine,
    FineAdjustment,
    FinePayment,
    FineType,
    IssueStatus,
    ReservationStatus,
    RoleName,
    User,
)
from app.services.platform import add_days, audit, money, notify, setting, utcnow


def _role_name(user: User) -> str:
    return user.role.name.value


def _lock_user(db: Session, user_id: int) -> User:
    user = db.scalar(select(User).options(joinedload(User.role), joinedload(User.profile)).where(User.id == user_id).with_for_update())
    if user is None or not user.is_active:
        raise AppError("USER_INACTIVE", "Member is inactive or missing.", 400)
    if user.role.name not in (RoleName.student, RoleName.teacher):
        raise AppError("NOT_A_MEMBER", "Books can be issued only to students and teachers.", 400)
    return user


def _outstanding(db: Session, user_id: int) -> Decimal:
    fines = db.scalars(select(Fine).options(joinedload(Fine.payments), joinedload(Fine.adjustments)).where(Fine.user_id == user_id)).unique().all()
    total = Decimal("0.00")
    for fine in fines:
        paid = sum((payment.amount for payment in fine.payments), Decimal("0.00"))
        waived = sum((item.amount for item in fine.adjustments), Decimal("0.00"))
        total += fine.amount - paid - waived
    return total


def issue_copy(db: Session, data: dict, actor: User, ip: str) -> dict:
    now = utcnow()
    user = _lock_user(db, data["user_id"])
    copy = db.scalar(select(BookCopy).where(BookCopy.id == data["copy_id"]).with_for_update())
    if copy is None:
        raise AppError("NOT_FOUND", "Copy not found.", 404)
    if copy.status != CopyStatus.available and copy.status != CopyStatus.reserved:
        raise AppError("COPY_NOT_AVAILABLE", "This copy is not available to issue.", 409)
    if copy.status == CopyStatus.reserved:
        ready = db.scalar(
            select(BookReservation).where(
                BookReservation.copy_id == copy.id,
                BookReservation.status == ReservationStatus.ready,
            )
        )
        if ready is None or ready.user_id != user.id:
            raise AppError("COPY_RESERVED", "This copy is held for another member.", 409)
    active = db.scalar(
        select(func.count()).select_from(BookIssue).where(BookIssue.user_id == user.id, BookIssue.status == IssueStatus.issued)
    )
    limit = int(setting(db, "loan_limit")[_role_name(user)])
    if active >= limit:
        raise AppError("BORROW_LIMIT_REACHED", f"Borrowing limit of {limit} has been reached.", 409)
    duplicate = db.scalar(
        select(BookIssue).where(BookIssue.copy_id == copy.id, BookIssue.status == IssueStatus.issued)
    )
    if duplicate is not None:
        raise AppError("DUPLICATE_ISSUE", "This copy already has an active loan.", 409)
    balance = _outstanding(db, user.id)
    threshold = money(setting(db, "fine_block_threshold")["amount"])
    if balance >= threshold:
        raise AppError("FINES_BLOCKING", "Outstanding fines block new loans.", 409)
    days = int(setting(db, "loan_days")[_role_name(user)])
    issue = BookIssue(
        user_id=user.id,
        book_id=copy.book_id,
        copy_id=copy.id,
        issued_by_id=actor.id,
        issue_branch_id=data.get("branch_id") or copy.branch_id,
        issued_at=now,
        due_at=add_days(now, days),
        status=IssueStatus.issued,
        issue_condition=CopyCondition(data.get("condition") or copy.condition.value),
        remarks=data.get("remarks") or "",
    )
    copy.status = CopyStatus.issued
    db.add(issue)
    db.flush()
    ready_rows = db.scalars(
        select(BookReservation).where(BookReservation.copy_id == copy.id, BookReservation.status == ReservationStatus.ready)
    ).all()
    for row in ready_rows:
        if row.user_id == user.id:
            row.status = ReservationStatus.fulfilled
    audit(db, actor.id, "issue.create", "book_issue", str(issue.id), ip, {"copy_id": copy.id, "user_id": user.id})
    notify(db, user.id, "Book issued", f"A book was issued to you. Due {issue.due_at.date().isoformat()}.")
    db.commit()
    return issue_dict(_load_issue(db, issue.id))


def return_copy(db: Session, issue_id: int, data: dict, actor: User, ip: str) -> dict:
    issue = db.scalar(select(BookIssue).where(BookIssue.id == issue_id).with_for_update())
    if issue is None:
        raise AppError("NOT_FOUND", "Loan not found.", 404)
    if issue.status != IssueStatus.issued:
        raise AppError("LOAN_CLOSED", "This loan is already closed.", 409)
    copy = db.scalar(select(BookCopy).where(BookCopy.id == issue.copy_id).with_for_update())
    now = utcnow()
    condition = CopyCondition(data.get("condition") or "good")
    db.add(
        BookReturn(
            issue_id=issue.id,
            received_by_id=actor.id,
            return_branch_id=data.get("branch_id") or issue.issue_branch_id,
            returned_at=now,
            return_condition=condition,
            remarks=data.get("remarks") or "",
        )
    )
    issue.status = IssueStatus.returned
    _accrue_overdue(db, issue, now.date())
    if condition == CopyCondition.damaged:
        copy.status = CopyStatus.damaged
        copy.condition = CopyCondition.damaged
        _add_fine(db, issue, FineType.damage, money(data.get("damage_amount") or "0"), now.date(), "Damage charge on return")
    else:
        _assign_or_release(db, copy)
    audit(db, actor.id, "issue.return", "book_issue", str(issue.id), ip, {"condition": condition.value})
    notify(db, issue.user_id, "Book returned", "Your loan was closed.")
    db.commit()
    return issue_dict(_load_issue(db, issue.id))


def renew_issue(db: Session, issue_id: int, actor: User, ip: str) -> dict:
    issue = db.scalar(select(BookIssue).where(BookIssue.id == issue_id).with_for_update())
    if issue is None or issue.status != IssueStatus.issued:
        raise AppError("LOAN_CLOSED", "Only an open loan can be renewed.", 409)
    if actor.role.name != RoleName.admin and actor.id != issue.user_id:
        raise AppError("FORBIDDEN", "You cannot renew this loan.", 403)
    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == issue.user_id))
    max_renewals = int(setting(db, "max_renewals")["count"])
    if issue.renewal_count >= max_renewals:
        raise AppError("RENEWAL_NOT_ALLOWED", "Renewal limit reached.", 409)
    if utcnow() > issue.due_at:
        raise AppError("RENEWAL_NOT_ALLOWED", "Overdue loans cannot be renewed.", 409)
    waiting = db.scalar(
        select(func.count()).select_from(BookReservation).where(
            BookReservation.book_id == issue.book_id,
            BookReservation.status.in_([ReservationStatus.pending, ReservationStatus.approved, ReservationStatus.ready]),
            BookReservation.user_id != issue.user_id,
        )
    )
    if waiting:
        raise AppError("RENEWAL_NOT_ALLOWED", "Another member is waiting for this title.", 409)
    if _outstanding(db, issue.user_id) > 0:
        raise AppError("RENEWAL_NOT_ALLOWED", "Clear outstanding fines before renewal.", 409)
    days = int(setting(db, "loan_days")[user.role.name.value])
    previous = issue.due_at
    issue.due_at = add_days(issue.due_at, days)
    issue.renewal_count += 1
    db.add(BookRenewal(issue_id=issue.id, previous_due_at=previous, new_due_at=issue.due_at, renewed_by_id=actor.id))
    audit(db, actor.id, "issue.renew", "book_issue", str(issue.id), ip, {"previous_due": previous.isoformat(), "new_due": issue.due_at.isoformat()})
    db.commit()
    return issue_dict(_load_issue(db, issue.id))


def mark_lost(db: Session, issue_id: int, actor: User, ip: str) -> dict:
    issue = db.scalar(select(BookIssue).where(BookIssue.id == issue_id).with_for_update())
    if issue is None or issue.status != IssueStatus.issued:
        raise AppError("LOAN_CLOSED", "Only an open loan can be marked lost.", 409)
    copy = db.scalar(select(BookCopy).where(BookCopy.id == issue.copy_id).with_for_update())
    book = db.get(Book, issue.book_id)
    fee = money(setting(db, "lost_processing_fee")["amount"])
    amount = money(book.replacement_cost) + fee
    issue.status = IssueStatus.lost
    copy.status = CopyStatus.lost
    _add_fine(db, issue, FineType.lost, amount, utcnow().date(), "Lost copy replacement")
    audit(db, actor.id, "issue.lost", "book_issue", str(issue.id), ip, {"amount": str(amount)})
    notify(db, issue.user_id, "Book marked lost", f"A replacement charge of {amount} was added.")
    db.commit()
    return issue_dict(_load_issue(db, issue.id))


def _accrue_overdue(db: Session, issue: BookIssue, as_of) -> None:
    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == issue.user_id))
    grace = int(setting(db, "grace_days")["days"])
    rate = money(setting(db, "fine_per_day")[user.role.name.value])
    overdue_days = (as_of - issue.due_at.date()).days - grace
    if overdue_days <= 0 or rate <= 0:
        return
    existing = {
        row.charge_date
        for row in db.scalars(select(Fine).where(Fine.issue_id == issue.id, Fine.fine_type == FineType.overdue)).all()
    }
    start = issue.due_at.date() + timedelta(days=grace + 1)
    day = start
    while day <= as_of:
        if day not in existing:
            _add_fine(db, issue, FineType.overdue, rate, day, "Daily overdue accrual")
        day = day + timedelta(days=1)


def _add_fine(db: Session, issue: BookIssue, fine_type: FineType, amount: Decimal, charge_date, notes: str) -> None:
    if amount <= 0:
        return
    db.add(Fine(user_id=issue.user_id, issue_id=issue.id, fine_type=fine_type, amount=amount, charge_date=charge_date, notes=notes))


def _assign_or_release(db: Session, copy: BookCopy) -> None:
    waiting = db.scalar(
        select(BookReservation)
        .where(
            BookReservation.book_id == copy.book_id,
            BookReservation.status == ReservationStatus.approved,
        )
        .order_by(BookReservation.reserved_at, BookReservation.id)
        .with_for_update()
    )
    if waiting is None:
        copy.status = CopyStatus.available
        return
    hours = int(setting(db, "reservation_hold_hours")["hours"])
    waiting.status = ReservationStatus.ready
    waiting.copy_id = copy.id
    waiting.expires_at = utcnow() + timedelta(hours=hours)
    copy.status = CopyStatus.reserved
    notify(db, waiting.user_id, "Reserved book is ready", "Your reservation is ready for pickup.")


def create_reservation(db: Session, book_id: int, user: User, ip: str) -> dict:
    book = db.get(Book, book_id)
    if book is None or not book.is_active:
        raise AppError("NOT_FOUND", "Book not found.", 404)
    available = db.scalar(
        select(func.count()).select_from(BookCopy).where(BookCopy.book_id == book_id, BookCopy.status == CopyStatus.available)
    )
    if available:
        raise AppError("COPIES_AVAILABLE", "Available copies should be requested for issue instead of reserved.", 409)
    duplicate = db.scalar(
        select(BookReservation).where(
            BookReservation.user_id == user.id,
            BookReservation.book_id == book_id,
            BookReservation.status.in_(ACTIVE_RESERVATIONS),
        )
    )
    if duplicate:
        raise AppError("DUPLICATE_RESERVATION", "You already have an active reservation for this title.", 409)
    cap = int(setting(db, "max_active_reservations")["count"])
    current = db.scalar(
        select(func.count()).select_from(BookReservation).where(
            BookReservation.user_id == user.id,
            BookReservation.status.in_(ACTIVE_RESERVATIONS),
        )
    )
    if current >= cap:
        raise AppError("RESERVATION_LIMIT", "Active reservation limit reached.", 409)
    row = BookReservation(user_id=user.id, book_id=book_id, status=ReservationStatus.pending, reserved_at=utcnow())
    db.add(row)
    db.flush()
    audit(db, user.id, "reservation.create", "book_reservation", str(row.id), ip, {"book_id": book_id})
    db.commit()
    return reservation_dict(_load_reservation(db, row.id))


def decide_reservation(db: Session, reservation_id: int, approve: bool, actor: User, note: str, ip: str) -> dict:
    row = db.scalar(select(BookReservation).where(BookReservation.id == reservation_id).with_for_update())
    if row is None:
        raise AppError("NOT_FOUND", "Reservation not found.", 404)
    if row.status != ReservationStatus.pending:
        raise AppError("RESERVATION_CLOSED", "Only a pending reservation can be decided.", 409)
    row.decided_by_id = actor.id
    row.decision_note = note or ""
    if not approve:
        row.status = ReservationStatus.rejected
        notify(db, row.user_id, "Reservation rejected", note or "Your reservation was rejected.")
    else:
        copy = db.scalar(
            select(BookCopy).where(BookCopy.book_id == row.book_id, BookCopy.status == CopyStatus.available).with_for_update()
        )
        if copy is None:
            row.status = ReservationStatus.approved
            notify(db, row.user_id, "Reservation approved", "You are in the queue for this title.")
        else:
            hours = int(setting(db, "reservation_hold_hours")["hours"])
            row.status = ReservationStatus.ready
            row.copy_id = copy.id
            row.expires_at = utcnow() + timedelta(hours=hours)
            copy.status = CopyStatus.reserved
            notify(db, row.user_id, "Reserved book is ready", "Pick up your reserved copy before the hold expires.")
    audit(db, actor.id, "reservation.approve" if approve else "reservation.reject", "book_reservation", str(row.id), ip, {})
    db.commit()
    return reservation_dict(_load_reservation(db, row.id))


def cancel_reservation(db: Session, reservation_id: int, actor: User, ip: str) -> dict:
    row = db.scalar(select(BookReservation).where(BookReservation.id == reservation_id).with_for_update())
    if row is None:
        raise AppError("NOT_FOUND", "Reservation not found.", 404)
    if actor.role.name != RoleName.admin and actor.id != row.user_id:
        raise AppError("FORBIDDEN", "You cannot cancel this reservation.", 403)
    if row.status not in ACTIVE_RESERVATIONS:
        raise AppError("RESERVATION_CLOSED", "Reservation is already closed.", 409)
    if row.copy_id and row.status == ReservationStatus.ready:
        copy = db.scalar(select(BookCopy).where(BookCopy.id == row.copy_id).with_for_update())
        if copy is not None:
            copy.status = CopyStatus.available
            _assign_or_release(db, copy)
    row.status = ReservationStatus.cancelled
    audit(db, actor.id, "reservation.cancel", "book_reservation", str(row.id), ip, {})
    db.commit()
    return reservation_dict(_load_reservation(db, row.id))


def expire_reservations(db: Session) -> int:
    now = utcnow()
    rows = db.scalars(
        select(BookReservation).where(BookReservation.status == ReservationStatus.ready, BookReservation.expires_at < now)
    ).all()
    count = 0
    for row in rows:
        locked = db.scalar(select(BookReservation).where(BookReservation.id == row.id).with_for_update())
        if locked is None or locked.status != ReservationStatus.ready:
            continue
        locked.status = ReservationStatus.expired
        if locked.copy_id:
            copy = db.scalar(select(BookCopy).where(BookCopy.id == locked.copy_id).with_for_update())
            if copy is not None and copy.status == CopyStatus.reserved:
                _assign_or_release(db, copy)
        notify(db, locked.user_id, "Reservation expired", "The hold on your reserved copy expired.")
        count += 1
    db.commit()
    return count


def accrue_open_overdues(db: Session) -> int:
    today = utcnow().date()
    issues = db.scalars(select(BookIssue).where(BookIssue.status == IssueStatus.issued, BookIssue.due_at < utcnow())).all()
    count = 0
    for issue in issues:
        before = db.scalar(select(func.count()).select_from(Fine).where(Fine.issue_id == issue.id, Fine.fine_type == FineType.overdue))
        _accrue_overdue(db, issue, today)
        after = db.scalar(select(func.count()).select_from(Fine).where(Fine.issue_id == issue.id, Fine.fine_type == FineType.overdue))
        count += int(after or 0) - int(before or 0)
    db.commit()
    return count


def remind_due_soon(db: Session) -> int:
    from app.models import Notification

    now = utcnow()
    horizon = now + timedelta(days=2)
    issues = db.scalars(
        select(BookIssue).where(BookIssue.status == IssueStatus.issued, BookIssue.due_at >= now, BookIssue.due_at <= horizon)
    ).all()
    sent = 0
    for issue in issues:
        title = f"Due date reminder {issue.id} {now.date().isoformat()}"
        exists = db.scalar(select(Notification.id).where(Notification.user_id == issue.user_id, Notification.title == title))
        if exists:
            continue
        notify(db, issue.user_id, title, f"Loan {issue.id} is due on {issue.due_at.date().isoformat()}.")
        sent += 1
    db.commit()
    return sent


def pay_fine(db: Session, fine_id: int, amount: Decimal, actor: User, method: str, reference: str, ip: str) -> dict:
    fine = db.scalar(select(Fine).options(joinedload(Fine.payments), joinedload(Fine.adjustments)).where(Fine.id == fine_id).with_for_update())
    if fine is None:
        raise AppError("NOT_FOUND", "Fine not found.", 404)
    paid = sum((payment.amount for payment in fine.payments), Decimal("0.00"))
    waived = sum((item.amount for item in fine.adjustments), Decimal("0.00"))
    due = fine.amount - paid - waived
    if amount <= 0 or amount > due:
        raise AppError("INVALID_PAYMENT", "Payment must be greater than zero and not above the balance.", 400)
    db.add(
        FinePayment(
            fine_id=fine.id,
            user_id=fine.user_id,
            amount=amount,
            method=method or "cash",
            reference=reference or "",
            received_by_id=actor.id,
            paid_at=utcnow(),
        )
    )
    audit(db, actor.id, "fine.payment", "fine", str(fine.id), ip, {"amount": str(amount)})
    db.commit()
    return fine_dict(_load_fine(db, fine.id))


def waive_fine(db: Session, fine_id: int, amount: Decimal, reason: str, actor: User, ip: str) -> dict:
    fine = db.scalar(select(Fine).options(joinedload(Fine.payments), joinedload(Fine.adjustments)).where(Fine.id == fine_id).with_for_update())
    if fine is None:
        raise AppError("NOT_FOUND", "Fine not found.", 404)
    paid = sum((payment.amount for payment in fine.payments), Decimal("0.00"))
    waived = sum((item.amount for item in fine.adjustments), Decimal("0.00"))
    due = fine.amount - paid - waived
    if amount <= 0 or amount > due:
        raise AppError("INVALID_WAIVER", "Waiver must be greater than zero and not above the balance.", 400)
    db.add(FineAdjustment(fine_id=fine.id, amount=amount, reason=reason, adjusted_by_id=actor.id))
    audit(db, actor.id, "fine.waive", "fine", str(fine.id), ip, {"amount": str(amount), "reason": reason})
    db.commit()
    return fine_dict(_load_fine(db, fine.id))


def _load_issue(db: Session, issue_id: int) -> BookIssue:
    return db.scalar(
        select(BookIssue)
        .options(
            joinedload(BookIssue.user).joinedload(User.profile),
            joinedload(BookIssue.user).joinedload(User.role),
            joinedload(BookIssue.book),
            joinedload(BookIssue.copy),
            joinedload(BookIssue.return_record),
        )
        .where(BookIssue.id == issue_id)
    )


def issue_dict(issue: BookIssue) -> dict:
    returned = issue.return_record.returned_at.isoformat() if issue.return_record else None
    return {
        "id": issue.id,
        "user_id": issue.user_id,
        "user_name": issue.user.profile.full_name if issue.user and issue.user.profile else "",
        "user_role": issue.user.role.name.value if issue.user and issue.user.role else "",
        "book_id": issue.book_id,
        "book_title": issue.book.title if issue.book else "",
        "copy_id": issue.copy_id,
        "issued_at": issue.issued_at.isoformat(),
        "due_at": issue.due_at.isoformat(),
        "returned_at": returned,
        "status": issue.status.value,
        "renewal_count": issue.renewal_count,
        "issue_condition": issue.issue_condition.value,
        "return_condition": issue.return_record.return_condition.value if issue.return_record else None,
        "remarks": issue.remarks,
    }


def list_issues(db: Session, user_id: int | None, status: str | None, page: int, page_size: int) -> dict:
    stmt = select(BookIssue).options(
        joinedload(BookIssue.user).joinedload(User.profile),
        joinedload(BookIssue.user).joinedload(User.role),
        joinedload(BookIssue.book),
        joinedload(BookIssue.return_record),
    )
    if user_id:
        stmt = stmt.where(BookIssue.user_id == user_id)
    if status:
        stmt = stmt.where(BookIssue.status == IssueStatus(status))
    rows = db.scalars(stmt.order_by(BookIssue.id.desc())).unique().all()
    start = (page - 1) * page_size
    return {"total": len(rows), "items": [issue_dict(row) for row in rows[start : start + page_size]]}


def _load_reservation(db: Session, reservation_id: int) -> BookReservation:
    return db.scalar(
        select(BookReservation)
        .options(joinedload(BookReservation.user).joinedload(User.profile), joinedload(BookReservation.book))
        .where(BookReservation.id == reservation_id)
    )


def reservation_dict(row: BookReservation) -> dict:
    return {
        "id": row.id,
        "user_id": row.user_id,
        "user_name": row.user.profile.full_name if row.user and row.user.profile else "",
        "book_id": row.book_id,
        "book_title": row.book.title if row.book else "",
        "copy_id": row.copy_id,
        "status": row.status.value,
        "reserved_at": row.reserved_at.isoformat(),
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "decision_note": row.decision_note,
    }


def list_reservations(db: Session, user_id: int | None, status: str | None) -> list[dict]:
    stmt = select(BookReservation).options(
        joinedload(BookReservation.user).joinedload(User.profile), joinedload(BookReservation.book)
    )
    if user_id:
        stmt = stmt.where(BookReservation.user_id == user_id)
    if status:
        stmt = stmt.where(BookReservation.status == ReservationStatus(status))
    return [reservation_dict(row) for row in db.scalars(stmt.order_by(BookReservation.id.desc())).unique().all()]


def _load_fine(db: Session, fine_id: int) -> Fine:
    return db.scalar(select(Fine).options(joinedload(Fine.payments), joinedload(Fine.adjustments)).where(Fine.id == fine_id))


def fine_dict(fine: Fine) -> dict:
    paid = sum((payment.amount for payment in fine.payments), Decimal("0.00"))
    waived = sum((item.amount for item in fine.adjustments), Decimal("0.00"))
    return {
        "id": fine.id,
        "user_id": fine.user_id,
        "issue_id": fine.issue_id,
        "fine_type": fine.fine_type.value,
        "amount": str(fine.amount),
        "paid": str(paid),
        "waived": str(waived),
        "balance": str(fine.amount - paid - waived),
        "charge_date": fine.charge_date.isoformat(),
        "notes": fine.notes,
    }


def list_fines(db: Session, user_id: int | None) -> list[dict]:
    stmt = select(Fine).options(joinedload(Fine.payments), joinedload(Fine.adjustments))
    if user_id:
        stmt = stmt.where(Fine.user_id == user_id)
    return [fine_dict(row) for row in db.scalars(stmt.order_by(Fine.id.desc())).unique().all()]
