import enum
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class RoleName(str, enum.Enum):
    admin = "admin"
    teacher = "teacher"
    student = "student"


class CopyStatus(str, enum.Enum):
    available = "available"
    issued = "issued"
    reserved = "reserved"
    lost = "lost"
    damaged = "damaged"
    retired = "retired"


class CopyCondition(str, enum.Enum):
    good = "good"
    fair = "fair"
    poor = "poor"
    damaged = "damaged"


class IssueStatus(str, enum.Enum):
    issued = "issued"
    returned = "returned"
    lost = "lost"


class ReservationStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    ready = "ready"
    fulfilled = "fulfilled"
    rejected = "rejected"
    expired = "expired"
    cancelled = "cancelled"


class FineType(str, enum.Enum):
    overdue = "overdue"
    lost = "lost"
    damage = "damage"


ACTIVE_RESERVATIONS = (
    ReservationStatus.pending,
    ReservationStatus.approved,
    ReservationStatus.ready,
)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[RoleName] = mapped_column(Enum(RoleName, name="role_name"), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    failed_login_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    role: Mapped[Role] = relationship(back_populates="users")
    profile: Mapped["UserProfile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")


class UserProfile(Base, TimestampMixin):
    __tablename__ = "user_profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), default="")
    member_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    user: Mapped[User] = relationship(back_populates="profile")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    family_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class Author(Base, TimestampMixin):
    __tablename__ = "authors"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)


class Publisher(Base, TimestampMixin):
    __tablename__ = "publishers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)


class Category(Base, TimestampMixin):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)


class Book(Base, TimestampMixin):
    __tablename__ = "books"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    isbn: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    subtitle: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    publisher_id: Mapped[int | None] = mapped_column(ForeignKey("publishers.id"), nullable=True)
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"), nullable=True)
    edition: Mapped[str] = mapped_column(String(40), default="")
    language: Mapped[str] = mapped_column(String(40), default="English")
    publication_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cover_image: Mapped[str] = mapped_column(String(500), default="")
    replacement_cost: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    publisher: Mapped[Publisher | None] = relationship()
    category: Mapped[Category | None] = relationship()
    authors: Mapped[list["BookAuthor"]] = relationship(back_populates="book", cascade="all, delete-orphan")
    copies: Mapped[list["BookCopy"]] = relationship(back_populates="book")


class BookAuthor(Base):
    __tablename__ = "book_authors"
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    book: Mapped[Book] = relationship(back_populates="authors")
    author: Mapped[Author] = relationship()


class LibraryBranch(Base, TimestampMixin):
    __tablename__ = "library_branches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    address: Mapped[str] = mapped_column(String(300), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BookCopy(Base, TimestampMixin):
    __tablename__ = "book_copies"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False, index=True)
    accession_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    barcode: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    branch_id: Mapped[int] = mapped_column(ForeignKey("library_branches.id"), nullable=False)
    shelf_location: Mapped[str] = mapped_column(String(80), default="")
    condition: Mapped[CopyCondition] = mapped_column(Enum(CopyCondition, name="copy_condition"), default=CopyCondition.good)
    status: Mapped[CopyStatus] = mapped_column(Enum(CopyStatus, name="copy_status"), default=CopyStatus.available, index=True)
    book: Mapped[Book] = relationship(back_populates="copies")
    branch: Mapped[LibraryBranch] = relationship()


class BookIssue(Base, TimestampMixin):
    __tablename__ = "book_issues"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False)
    copy_id: Mapped[int] = mapped_column(ForeignKey("book_copies.id"), nullable=False, index=True)
    issued_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    issue_branch_id: Mapped[int] = mapped_column(ForeignKey("library_branches.id"), nullable=False)
    issued_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    status: Mapped[IssueStatus] = mapped_column(Enum(IssueStatus, name="issue_status"), default=IssueStatus.issued, index=True)
    issue_condition: Mapped[CopyCondition] = mapped_column(Enum(CopyCondition, name="issue_condition"))
    remarks: Mapped[str] = mapped_column(Text, default="")
    renewal_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    book: Mapped[Book] = relationship()
    copy: Mapped[BookCopy] = relationship()
    issued_by: Mapped[User] = relationship(foreign_keys=[issued_by_id])
    issue_branch: Mapped[LibraryBranch] = relationship()
    return_record: Mapped["BookReturn | None"] = relationship(back_populates="issue", uselist=False)
    renewals: Mapped[list["BookRenewal"]] = relationship(back_populates="issue")


class BookReturn(Base):
    __tablename__ = "book_returns"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("book_issues.id"), unique=True, nullable=False)
    received_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    return_branch_id: Mapped[int] = mapped_column(ForeignKey("library_branches.id"), nullable=False)
    returned_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    return_condition: Mapped[CopyCondition] = mapped_column(Enum(CopyCondition, name="return_condition"))
    remarks: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    issue: Mapped[BookIssue] = relationship(back_populates="return_record")
    received_by: Mapped[User] = relationship()
    return_branch: Mapped[LibraryBranch] = relationship()


class BookRenewal(Base):
    __tablename__ = "book_renewals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    issue_id: Mapped[int] = mapped_column(ForeignKey("book_issues.id"), nullable=False, index=True)
    previous_due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    new_due_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    renewed_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    issue: Mapped[BookIssue] = relationship(back_populates="renewals")


class BookReservation(Base, TimestampMixin):
    __tablename__ = "book_reservations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id"), nullable=False, index=True)
    copy_id: Mapped[int | None] = mapped_column(ForeignKey("book_copies.id"), nullable=True)
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(ReservationStatus, name="reservation_status"), default=ReservationStatus.pending, index=True
    )
    reserved_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decision_note: Mapped[str] = mapped_column(Text, default="")
    user: Mapped[User] = relationship(foreign_keys=[user_id])
    book: Mapped[Book] = relationship()
    copy: Mapped[BookCopy | None] = relationship()


class Fine(Base):
    __tablename__ = "fines"
    __table_args__ = (UniqueConstraint("issue_id", "fine_type", "charge_date", name="uq_fine_accrual"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    issue_id: Mapped[int | None] = mapped_column(ForeignKey("book_issues.id"), nullable=True, index=True)
    fine_type: Mapped[FineType] = mapped_column(Enum(FineType, name="fine_type"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    charge_date: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    payments: Mapped[list["FinePayment"]] = relationship(back_populates="fine")
    adjustments: Mapped[list["FineAdjustment"]] = relationship(back_populates="fine")


class FinePayment(Base):
    __tablename__ = "fine_payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fine_id: Mapped[int] = mapped_column(ForeignKey("fines.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    method: Mapped[str] = mapped_column(String(40), default="cash")
    reference: Mapped[str] = mapped_column(String(80), default="")
    received_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    paid_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")
    fine: Mapped[Fine] = relationship(back_populates="payments")


class FineAdjustment(Base):
    __tablename__ = "fine_adjustments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fine_id: Mapped[int] = mapped_column(ForeignKey("fines.id"), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    adjusted_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    fine: Mapped[Fine] = relationship(back_populates="adjustments")


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(40), default="")
    ip_address: Mapped[str] = mapped_column(String(64), default="")
    changes: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    value: Mapped[dict] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)
