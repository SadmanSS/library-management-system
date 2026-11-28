from fastapi import APIRouter, Depends

from auth import require_roles
from models import Profile
from services import schedule_service

router = APIRouter(prefix="/api/schedule", tags=["schedule"])


@router.get("")
def get_schedule():
    """Return the library opening hours and exception schedule."""
    return schedule_service.get_schedule()


@router.put("")
def update_schedule(
    schedule: dict,
    _: Profile = Depends(require_roles("admin", "librarian")),
):
    """Update the library opening hours and exception schedule."""
    return schedule_service.update_schedule(schedule)
