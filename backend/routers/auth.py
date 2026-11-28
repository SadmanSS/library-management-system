from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from auth import bearer_scheme, get_current_profile
from database import get_session
from models import Profile
from schemas import (
    ChangePasswordRequest,
    LoginRequest,
    PasswordResetRequest,
    ProfileRead,
    ProfileUpdate,
    RefreshRequest,
    RegisterRequest,
    UserSession,
)
from services import auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    request: RegisterRequest,
    req: Request,
    response: Response,
    session: Session = Depends(get_session),
):
    """Register a new user account, hash password, and issue tokens."""
    return auth_service.register_user(request, req, response, session)


@router.post("/login")
def login(
    request: LoginRequest,
    req: Request,
    response: Response,
    session: Session = Depends(get_session),
):
    """Authenticate a user and return access token + httpOnly refresh cookie."""
    return auth_service.login_user(request, req, response, session)


@router.post("/refresh")
def refresh(
    req: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    session: Session = Depends(get_session),
):
    """Rotate refresh token cookie and return a fresh short-lived access JWT."""
    token = payload.refresh_token if payload else None
    return auth_service.refresh_session(token, req, response, session)


@router.post("/logout")
def logout(
    req: Request,
    response: Response,
    scope: str = Query(default="local"),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
):
    """Log out the current session, other sessions, or all sessions."""
    token = credentials.credentials if credentials else None
    return auth_service.logout_user(token, scope, req, response, session)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    req: Request,
    profile: Profile = Depends(get_current_profile),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
):
    """Change password for the authenticated user (requires current password)."""
    token = credentials.credentials if credentials else None
    return auth_service.change_password(payload, profile, token, req, session)


@router.post("/password-reset")
def password_reset(request: PasswordResetRequest):
    """Send a password reset email if the account exists."""
    return auth_service.request_password_reset(request)


@router.get("/me", response_model=ProfileRead)
def current_profile(profile: Profile = Depends(get_current_profile)):
    """Return the authenticated user's profile."""
    return profile


@router.put("/me", response_model=ProfileRead)
def update_profile(
    update: ProfileUpdate,
    profile: Profile = Depends(get_current_profile),
    session: Session = Depends(get_session),
):
    """Update the authenticated user's profile."""
    return auth_service.update_user_profile(update, profile, session)


@router.delete("/me/avatar", response_model=ProfileRead)
def delete_my_avatar(
    profile: Profile = Depends(get_current_profile),
    session: Session = Depends(get_session),
):
    """Remove the authenticated user's avatar."""
    return auth_service.delete_user_avatar(profile, session)


@router.get("/me/sessions", response_model=list[UserSession])
def list_user_sessions(
    request: Request,
    profile: Profile = Depends(get_current_profile),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
):
    """List active sessions for the authenticated user."""
    token = credentials.credentials if credentials else None
    return auth_service.list_user_sessions(request, profile, token, session)


@router.delete("/me/sessions/{session_id}")
def revoke_user_session(
    session_id: str,
    req: Request,
    profile: Profile = Depends(get_current_profile),
    session: Session = Depends(get_session),
):
    """Revoke a specific active session owned by the authenticated user."""
    return auth_service.revoke_user_session(session_id, profile, req, session)


@router.post("/me/avatar", response_model=ProfileRead)
def upload_my_avatar(
    avatar: UploadFile = File(...),
    profile: Profile = Depends(get_current_profile),
    session: Session = Depends(get_session),
):
    """Upload and set a new avatar image for the authenticated user."""
    return auth_service.upload_user_avatar(avatar, profile, session)
