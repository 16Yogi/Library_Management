from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import client_ip, get_current_user, require_admin
from app.core.database import get_db
from app.models import Author, Category, Publisher, User
from app.services import catalog

router = APIRouter(tags=["catalog"])


class NamedIn(BaseModel):
    name: str = Field(min_length=2)


class BookIn(BaseModel):
    isbn: str = Field(min_length=10, max_length=20)
    title: str = Field(min_length=1)
    subtitle: str = ""
    description: str = ""
    publisher_id: int | None = None
    category_id: int | None = None
    author_ids: list[int] = []
    edition: str = ""
    language: str = "English"
    publication_year: int | None = None
    pages: int | None = None
    replacement_cost: Decimal = Decimal("0")


class BookUpdate(BaseModel):
    title: str | None = None
    subtitle: str | None = None
    description: str | None = None
    publisher_id: int | None = None
    category_id: int | None = None
    author_ids: list[int] | None = None
    edition: str | None = None
    language: str | None = None
    publication_year: int | None = None
    pages: int | None = None
    replacement_cost: Decimal | None = None
    is_active: bool | None = None


class CopyIn(BaseModel):
    accession_number: str
    barcode: str
    branch_id: int
    shelf_location: str = ""
    condition: str = "good"


@router.get("/books")
def list_books(
    q: str = "",
    category_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return catalog.list_books(db, q, category_id, page, page_size)


@router.post("/books", status_code=201)
def create_book(body: BookIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return catalog.create_book(db, body.model_dump(), actor.id, client_ip(request))


@router.get("/books/{book_id}")
def get_book(book_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return catalog._book_dict(catalog._load_book(db, book_id))


@router.put("/books/{book_id}")
def update_book(book_id: int, body: BookUpdate, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return catalog.update_book(db, book_id, body.model_dump(exclude_unset=True), actor.id, client_ip(request))


@router.delete("/books/{book_id}")
def delete_book(book_id: int, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return catalog.deactivate_book(db, book_id, actor.id, client_ip(request))


@router.get("/books/{book_id}/copies")
def list_copies(book_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return catalog.list_copies(db, book_id)


@router.post("/books/{book_id}/copies", status_code=201)
def add_copy(book_id: int, body: CopyIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return catalog.add_copy(db, book_id, body.model_dump(), actor.id, client_ip(request))


@router.get("/authors")
def authors(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return catalog.list_named(db, Author)


@router.post("/authors", status_code=201)
def add_author(body: NamedIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return catalog.simple_create(db, Author, body.name, actor.id, client_ip(request), "author")


@router.get("/publishers")
def publishers(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return catalog.list_named(db, Publisher)


@router.post("/publishers", status_code=201)
def add_publisher(body: NamedIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return catalog.simple_create(db, Publisher, body.name, actor.id, client_ip(request), "publisher")


@router.get("/categories")
def categories(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return catalog.list_named(db, Category)


@router.post("/categories", status_code=201)
def add_category(body: NamedIn, request: Request, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    return catalog.simple_create(db, Category, body.name, actor.id, client_ip(request), "category")


@router.get("/branches")
def branches(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return catalog.list_branches(db)
