from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from rbac import Permissions, require_permission
from database import get_session
from models import Profile
from schemas import BookCreate, BookRead
from services import book_service

router = APIRouter(prefix="/api/books", tags=["books"])


@router.post("", response_model=BookRead, status_code=status.HTTP_201_CREATED)
def create_book(
    book: BookCreate,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.BOOK_CREATE)),
):
    """Create a new book in the catalog."""
    return book_service.create_book(book, session)


@router.post("/with-cover", response_model=BookRead, status_code=status.HTTP_201_CREATED)
def create_book_with_cover(
    title: str = Form(...),
    author: str = Form(...),
    isbn: str = Form(...),
    category: str = Form(...),
    total_copies: int = Form(...),
    description: str | None = Form(None),
    available_copies: int | None = Form(None),
    cover: UploadFile = File(...),
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.BOOK_CREATE)),
):
    """Create a new book with an uploaded cover image."""
    return book_service.create_book_with_cover(
        title=title,
        author=author,
        isbn=isbn,
        category=category,
        total_copies=total_copies,
        description=description,
        available_copies=available_copies,
        cover=cover,
        session=session,
    )


@router.get("", response_model=list[BookRead])
def list_books(session: Session = Depends(get_session)):
    """List all books in the catalog."""
    return book_service.list_books(session)


@router.get("/{book_id}", response_model=BookRead)
def get_book(book_id: int, session: Session = Depends(get_session)):
    """Retrieve a single book by ID."""
    return book_service.get_book(book_id, session)


@router.put("/{book_id}", response_model=BookRead)
def update_book(
    book_id: int,
    book: BookCreate,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.BOOK_CREATE)),
):
    """Update an existing book."""
    return book_service.update_book(book_id, book, session)


@router.put("/{book_id}/with-cover", response_model=BookRead)
def update_book_with_cover(
    book_id: int,
    title: str = Form(...),
    author: str = Form(...),
    isbn: str = Form(...),
    category: str = Form(...),
    total_copies: int = Form(...),
    available_copies: int | None = Form(None),
    description: str | None = Form(None),
    cover: UploadFile = File(...),
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.BOOK_CREATE)),
):
    """Update an existing book and replace its cover image."""
    return book_service.update_book_with_cover(
        book_id=book_id,
        title=title,
        author=author,
        isbn=isbn,
        category=category,
        total_copies=total_copies,
        available_copies=available_copies,
        description=description,
        cover=cover,
        session=session,
    )


@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    book_id: int,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.BOOK_CREATE)),
):
    """Delete a book by ID."""
    book_service.delete_book(book_id, session)
