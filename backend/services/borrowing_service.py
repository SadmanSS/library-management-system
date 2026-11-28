from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Book, Borrowing, Profile
from schemas import BorrowingCreate


def create_borrowing(
    borrowing: BorrowingCreate,
    session: Session,
    profile: Profile | None,
) -> Borrowing:
    """Create a borrowing record and decrement available copies atomically."""
    user_id = profile.auth_user_id if isinstance(profile, Profile) else None
    borrower_name = (
        (profile.full_name or "").strip()
        if isinstance(profile, Profile) and profile.full_name
        else borrowing.borrower_name.strip()
    )
    borrower_contact = (
        ((profile.phone or profile.email or "").strip() if isinstance(profile, Profile) else borrowing.borrower_contact.strip())
        or borrowing.borrower_contact.strip()
    )
    if session.in_transaction():
        session.rollback()
    with session.begin():
        book = session.scalar(
            select(Book)
            .where(Book.id == borrowing.book_id)
            .with_for_update()
        )
        if book is None:
            raise HTTPException(status_code=404, detail="Book not found")
        if book.available_copies == 0:
            raise HTTPException(status_code=409, detail="Book is not available")

        book.available_copies -= 1
        db_borrowing = Borrowing(
            book_id=borrowing.book_id,
            borrower_name=borrower_name,
            borrower_contact=borrower_contact,
            due_date=borrowing.due_date,
            user_id=user_id,
        )
        session.add(db_borrowing)
        session.flush()
    session.refresh(db_borrowing)
    return db_borrowing


def get_borrowing(
    borrowing_id: int,
    session: Session,
    profile: Profile | None,
) -> Borrowing:
    """Fetch a borrowing record and enforce member ownership access."""
    borrowing = session.get(Borrowing, borrowing_id)
    if borrowing is None:
        raise HTTPException(status_code=404, detail="Borrowing not found")
    if isinstance(profile, Profile) and profile.role == "member" and borrowing.user_id != profile.auth_user_id:
        raise HTTPException(status_code=403, detail="You can only access your own borrowing records")
    return borrowing


def return_borrowing(
    borrowing_id: int,
    session: Session,
    profile: Profile | None,
) -> Borrowing:
    """Mark a borrowing as returned and restore the book's available copies."""
    if session.in_transaction():
        session.rollback()
    with session.begin():
        borrowing = session.scalar(
            select(Borrowing)
            .where(Borrowing.id == borrowing_id)
            .with_for_update()
        )
        if borrowing is None:
            raise HTTPException(status_code=404, detail="Borrowing not found")
        if isinstance(profile, Profile) and profile.role == "member" and borrowing.user_id != profile.auth_user_id:
            raise HTTPException(status_code=403, detail="You can only return your own borrowing records")
        if borrowing.status == "returned" or borrowing.return_date is not None:
            raise HTTPException(
                status_code=409,
                detail="This borrowing has already been returned",
            )

        book = session.scalar(
            select(Book)
            .where(Book.id == borrowing.book_id)
            .with_for_update()
        )
        if book is None:
            raise HTTPException(status_code=404, detail="Book not found")
        if book.available_copies >= book.total_copies:
            raise HTTPException(
                status_code=409,
                detail="Book availability cannot exceed total copies",
            )

        book.available_copies += 1
        borrowing.status = "returned"
        borrowing.return_date = datetime.now(timezone.utc)
        session.flush()
    session.refresh(borrowing)
    return borrowing


def list_borrowings(session: Session, profile: Profile | None) -> list[Borrowing]:
    """List borrowing records, scoped to the current user for members."""
    query = select(Borrowing).order_by(Borrowing.borrowed_at.desc())
    if isinstance(profile, Profile) and profile.role == "member":
        query = query.where(Borrowing.user_id == profile.auth_user_id)
    return list(session.scalars(query).all())
