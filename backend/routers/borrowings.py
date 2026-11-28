from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from auth import get_current_profile
from database import get_session
from models import Profile
from schemas import BorrowingCreate, BorrowingRead
from services import borrowing_service

router = APIRouter(prefix="/api/borrowings", tags=["borrowings"])


@router.post(
    "",
    response_model=BorrowingRead,
    status_code=status.HTTP_201_CREATED,
)
def create_borrowing(
    borrowing: BorrowingCreate,
    session: Session = Depends(get_session),
    profile: Profile = Depends(get_current_profile),
):
    """Borrow a book and decrement available copies."""
    return borrowing_service.create_borrowing(borrowing, session, profile)


@router.get("/{borrowing_id}", response_model=BorrowingRead)
def get_borrowing(
    borrowing_id: int,
    session: Session = Depends(get_session),
    profile: Profile = Depends(get_current_profile),
):
    """Retrieve a single borrowing record."""
    return borrowing_service.get_borrowing(borrowing_id, session, profile)


@router.post("/{borrowing_id}/return", response_model=BorrowingRead)
def return_borrowing(
    borrowing_id: int,
    session: Session = Depends(get_session),
    profile: Profile = Depends(get_current_profile),
):
    """Return a borrowed book and restore available copies."""
    return borrowing_service.return_borrowing(borrowing_id, session, profile)


@router.get("", response_model=list[BorrowingRead])
def list_borrowings(
    session: Session = Depends(get_session),
    profile: Profile = Depends(get_current_profile),
):
    """List borrowing records."""
    return borrowing_service.list_borrowings(session, profile)
