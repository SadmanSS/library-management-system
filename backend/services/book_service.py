from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Book, Borrowing
from schemas import BookCreate
from storage import upload_cover_image


def _commit_book(session: Session, db_book: Book) -> Book:
    """Commit book changes and translate ISBN uniqueness violations into HTTP 409."""
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if "isbn" in str(error.orig).lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A book with this ISBN already exists",
            ) from error
        raise
    session.refresh(db_book)
    return db_book


def _upload_and_build_book_schema(
    title: str,
    author: str,
    isbn: str,
    category: str,
    total_copies: int,
    available_copies: int | None,
    description: str | None,
    cover: UploadFile,
) -> tuple[BookCreate, str]:
    """Upload cover image and validate book payload via BookCreate."""
    try:
        cover_url = upload_cover_image(cover.file.read(), cover.content_type or "")
        book = BookCreate(
            title=title,
            author=author,
            isbn=isbn,
            category=category,
            description=description,
            total_copies=total_copies,
            available_copies=available_copies,
        )
    except (ValueError, RuntimeError) as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    return book, cover_url


def create_book(book: BookCreate, session: Session) -> Book:
    """Create a new book record."""
    book_data = book.model_dump(exclude={"available_copies"})
    db_book = Book(
        **book_data,
        available_copies=(
            book.total_copies
            if book.available_copies is None
            else book.available_copies
        ),
    )
    session.add(db_book)
    return _commit_book(session, db_book)


def create_book_with_cover(
    title: str,
    author: str,
    isbn: str,
    category: str,
    total_copies: int,
    description: str | None,
    available_copies: int | None,
    cover: UploadFile,
    session: Session,
) -> Book:
    """Upload a cover image and create a new book record."""
    book, cover_url = _upload_and_build_book_schema(
        title=title,
        author=author,
        isbn=isbn,
        category=category,
        total_copies=total_copies,
        available_copies=available_copies,
        description=description,
        cover=cover,
    )
    db_book = Book(
        **book.model_dump(exclude={"available_copies"}),
        cover_image_url=cover_url,
        available_copies=book.total_copies if book.available_copies is None else book.available_copies,
    )
    session.add(db_book)
    return _commit_book(session, db_book)


def list_books(session: Session) -> list[Book]:
    """Return all books ordered by title."""
    return list(session.scalars(select(Book).order_by(Book.title)).all())


def get_book(book_id: int, session: Session) -> Book:
    """Return a single book by ID or raise 404."""
    book = session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


def update_book(book_id: int, book: BookCreate, session: Session) -> Book:
    """Update an existing book's metadata."""
    db_book = get_book(book_id, session)
    for field, value in book.model_dump(exclude_none=True).items():
        setattr(db_book, field, value)
    if book.available_copies is None:
        db_book.available_copies = min(db_book.available_copies, book.total_copies)
    return _commit_book(session, db_book)


def update_book_with_cover(
    book_id: int,
    title: str,
    author: str,
    isbn: str,
    category: str,
    total_copies: int,
    available_copies: int | None,
    description: str | None,
    cover: UploadFile,
    session: Session,
) -> Book:
    """Update an existing book's metadata and cover image."""
    db_book = get_book(book_id, session)
    book, cover_url = _upload_and_build_book_schema(
        title=title,
        author=author,
        isbn=isbn,
        category=category,
        total_copies=total_copies,
        available_copies=available_copies,
        description=description,
        cover=cover,
    )
    for field, value in book.model_dump(exclude={"available_copies"}).items():
        setattr(db_book, field, value)
    db_book.available_copies = (
        min(db_book.available_copies, book.total_copies)
        if book.available_copies is None
        else book.available_copies
    )
    db_book.cover_image_url = cover_url
    return _commit_book(session, db_book)


def delete_book(book_id: int, session: Session) -> None:
    """Delete a book if it has no borrowing history."""
    db_book = get_book(book_id, session)
    if session.scalar(select(Borrowing.id).where(Borrowing.book_id == book_id).limit(1)) is not None:
        raise HTTPException(status_code=409, detail="Books with borrowing history cannot be deleted")
    session.delete(db_book)
    session.commit()
