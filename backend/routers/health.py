from fastapi import APIRouter

from database import check_database_connection

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check():
    """Return basic API health status."""
    return {"status": "ok"}


@router.get("/health/database")
@router.get("/database")
def database_health_check():
    """Verify database connectivity."""
    check_database_connection()
    return {"status": "ok", "database": "connected"}
