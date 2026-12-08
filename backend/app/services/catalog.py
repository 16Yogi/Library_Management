from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AppError
from app.models import Author, Book, BookAuthor, BookCopy, Category, CopyCondition, CopyStatus, LibraryBranch, Publisher
from app.services.platform import audit


def _book_dict(book: Book) -> dict:
    available = sum(1 for copy in book.copies if copy.status == CopyStatus.available)
    return {
        "id": book.id,
        "isbn": book.isbn,
        "title": book.title,
        "subtitle": book.subtitle,
        "description": book.description,
        "publisher": None if book.publisher is None else {"id": book.publisher.id, "name": book.publisher.name},
        "category": None if book.category is None else {"id": book.category.id, "name": book.category.name},
        "authors": [{"id": link.author.id, "name": link.author.name} for link in sorted(book.authors, key=lambda item: item.position)],
        "edition": book.edition,
        "language": book.language,
        "publication_year": book.publication_year,
        "pages": book.pages,
        "cover_image": book.cover_image,
        "replacement_cost": str(book.replacement_cost),
        "is_active": book.is_active,
        "copy_count": len(book.copies),
        "available_count": available,
    }


def _load_book(db: Session, book_id: int) -> Book:
    book = db.scalar(
        select(Book)
        .options(
            joinedload(Book.publisher),
            joinedload(Book.category),
            joinedload(Book.authors).joinedload(BookAuthor.author),
            joinedload(Book.copies),
        )
        .where(Book.id == book_id)
    )
    if book is None:
        raise AppError("NOT_FOUND", "Book not found.", 404)
    return book


def list_books(db: Session, q: str, category_id: int | None, page: int, page_size: int) -> dict:
    stmt = select(Book).options(
        joinedload(Book.publisher),
        joinedload(Book.category),
        joinedload(Book.authors).joinedload(BookAuthor.author),
        joinedload(Book.copies),
    )
    if category_id:
        stmt = stmt.where(Book.category_id == category_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.outerjoin(Book.authors).outerjoin(BookAuthor.author).where(
            or_(Book.title.ilike(like), Book.isbn.ilike(like), Author.name.ilike(like))
        )
    rows = db.scalars(stmt.order_by(Book.title)).unique().all()
    start = (page - 1) * page_size
    return {"total": len(rows), "items": [_book_dict(row) for row in rows[start : start + page_size]]}


def create_book(db: Session, data: dict, actor_id: int, ip: str) -> dict:
    if db.scalar(select(Book).where(Book.isbn == data["isbn"])):
        raise AppError("ISBN_TAKEN", "ISBN already exists.", 409)
    book = Book(
        isbn=data["isbn"],
        title=data["title"],
        subtitle=data.get("subtitle") or "",
        description=data.get("description") or "",
        publisher_id=data.get("publisher_id"),
        category_id=data.get("category_id"),
        edition=data.get("edition") or "",
        language=data.get("language") or "English",
        publication_year=data.get("publication_year"),
        pages=data.get("pages"),
        replacement_cost=data.get("replacement_cost") or 0,
    )
    db.add(book)
    db.flush()
    for index, author_id in enumerate(data.get("author_ids") or [], start=1):
        db.add(BookAuthor(book_id=book.id, author_id=author_id, position=index))
    audit(db, actor_id, "book.create", "book", str(book.id), ip, {"isbn": book.isbn, "title": book.title})
    db.commit()
    return _book_dict(_load_book(db, book.id))


def update_book(db: Session, book_id: int, data: dict, actor_id: int, ip: str) -> dict:
    book = _load_book(db, book_id)
    before = {"title": book.title, "isbn": book.isbn}
    for field in ("title", "subtitle", "description", "edition", "language", "publication_year", "pages", "publisher_id", "category_id", "is_active", "replacement_cost"):
        if field in data and data[field] is not None:
            setattr(book, field, data[field])
    if data.get("author_ids") is not None:
        book.authors.clear()
        db.flush()
        for index, author_id in enumerate(data["author_ids"], start=1):
            book.authors.append(BookAuthor(author_id=author_id, position=index))
    audit(db, actor_id, "book.update", "book", str(book.id), ip, {"before": before, "after": {"title": book.title}})
    db.commit()
    return _book_dict(_load_book(db, book.id))


def deactivate_book(db: Session, book_id: int, actor_id: int, ip: str) -> dict:
    book = _load_book(db, book_id)
    book.is_active = False
    audit(db, actor_id, "book.deactivate", "book", str(book.id), ip, {})
    db.commit()
    return _book_dict(_load_book(db, book.id))


def copy_dict(copy: BookCopy) -> dict:
    return {
        "id": copy.id,
        "book_id": copy.book_id,
        "accession_number": copy.accession_number,
        "barcode": copy.barcode,
        "branch_id": copy.branch_id,
        "branch_name": copy.branch.name if copy.branch else "",
        "shelf_location": copy.shelf_location,
        "condition": copy.condition.value,
        "status": copy.status.value,
    }


def add_copy(db: Session, book_id: int, data: dict, actor_id: int, ip: str) -> dict:
    _load_book(db, book_id)
    if db.scalar(select(BookCopy).where(BookCopy.accession_number == data["accession_number"])):
        raise AppError("ACCESSION_TAKEN", "Accession number already exists.", 409)
    if db.scalar(select(BookCopy).where(BookCopy.barcode == data["barcode"])):
        raise AppError("BARCODE_TAKEN", "Barcode already exists.", 409)
    copy = BookCopy(
        book_id=book_id,
        accession_number=data["accession_number"],
        barcode=data["barcode"],
        branch_id=data["branch_id"],
        shelf_location=data.get("shelf_location") or "",
        condition=CopyCondition(data.get("condition") or "good"),
        status=CopyStatus.available,
    )
    db.add(copy)
    db.flush()
    audit(db, actor_id, "copy.create", "book_copy", str(copy.id), ip, {"book_id": book_id, "barcode": copy.barcode})
    db.commit()
    db.refresh(copy)
    copy = db.scalar(select(BookCopy).options(joinedload(BookCopy.branch)).where(BookCopy.id == copy.id))
    return copy_dict(copy)


def list_copies(db: Session, book_id: int) -> list[dict]:
    rows = db.scalars(select(BookCopy).options(joinedload(BookCopy.branch)).where(BookCopy.book_id == book_id)).all()
    return [copy_dict(row) for row in rows]


def simple_create(db: Session, model, name: str, actor_id: int, ip: str, entity: str):
    if db.scalar(select(model).where(model.name == name)):
        raise AppError("DUPLICATE", f"{entity} already exists.", 409)
    row = model(name=name)
    db.add(row)
    db.flush()
    audit(db, actor_id, f"{entity}.create", entity, str(row.id), ip, {"name": name})
    db.commit()
    db.refresh(row)
    return {"id": row.id, "name": row.name}


def list_named(db: Session, model) -> list[dict]:
    return [{"id": row.id, "name": row.name} for row in db.scalars(select(model).order_by(model.name)).all()]


def ensure_branch(db: Session) -> None:
    if db.scalar(select(func.count()).select_from(LibraryBranch)) == 0:
        db.add(LibraryBranch(name="Main", code="MAIN", address="Main campus"))
        db.commit()


def list_branches(db: Session) -> list[dict]:
    rows = db.scalars(select(LibraryBranch).order_by(LibraryBranch.name)).all()
    return [{"id": row.id, "name": row.name, "code": row.code, "address": row.address, "is_active": row.is_active} for row in rows]
