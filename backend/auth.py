from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
import secrets
from collections.abc import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from database import get_session
from models import Profile, UserSessionRecord

bearer_scheme = HTTPBearer(auto_error=False)
_password_hasher = PasswordHasher()


def _get_jwt_secret() -> str:
    return os.getenv("JWT_SECRET") or "dev-insecure-jwt-secret-change-in-production"


def _get_pepper() -> str:
    return os.getenv("PASSWORD_PEPPER") or ""


def get_access_token_ttl_minutes() -> int:
    try:
        minutes = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    except ValueError:
        minutes = 15
    return max(1, min(minutes, 15))


def get_refresh_token_ttl_days() -> int:
    try:
        days = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
    except ValueError:
        days = 7
    return max(1, days)


def hash_password(password: str) -> str:
    """Hash a password with Argon2 and the server-side pepper."""
    return _password_hasher.hash(f"{password}{_get_pepper()}")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash + pepper."""
    try:
        return _password_hasher.verify(password_hash, f"{password}{_get_pepper()}")
    except (VerifyMismatchError, Exception):
        return False


def hash_refresh_token(token: str) -> str:
    """Return a SHA-256 hex digest of a refresh token for server-side storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_refresh_token() -> str:
    """Generate a cryptographically random refresh token."""
    return secrets.token_urlsafe(48)


def create_access_token(user_id: str, role: str, session_id: str) -> tuple[str, int]:
    """Create a short-lived signed JWT access token containing user_id, role, and session_id."""
    ttl_minutes = get_access_token_ttl_minutes()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=ttl_minutes)
    payload = {
        "sub": user_id,
        "role": role,
        "sid": session_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, _get_jwt_secret(), algorithm="HS256")
    return token, ttl_minutes * 60


def decode_access_token(token: str) -> dict:
    """Decode and validate a signed JWT access token."""
    try:
        payload = jwt.decode(token, _get_jwt_secret(), algorithms=["HS256"])
    except jwt.ExpiredSignatureError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Access token has expired",
        ) from error
    except jwt.InvalidTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        ) from error

    if payload.get("type") != "access" or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
        )
    return payload


def _supabase_request(
    path: str,
    method: str = "GET",
    payload: dict | None = None,
    token: str | None = None,
) -> dict:
    supabase_url = os.getenv("SUPABASE_URL")
    api_key = os.getenv("SUPABASE_ANON_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not supabase_url or not api_key:
        raise HTTPException(status_code=503, detail="Authentication service is not configured")

    data = json.dumps(payload).encode() if payload is not None else None
    headers = {
        "apikey": api_key,
        "Content-Type": "application/json",
        "User-Agent": "LibraryManagementBackend/1.0",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(f"{supabase_url.rstrip('/')}/auth/v1/{path.lstrip('/')}", data=data, method=method, headers=headers)
    try:
        with urlopen(request, timeout=15) as response:
            response_body = response.read()
            return json.loads(response_body) if response_body else {}
    except HTTPError as error:
        raw = error.read()
        try:
            error_body = json.loads(raw)
            detail = (
                error_body.get("msg")
                or error_body.get("message")
                or error_body.get("error_description")
                or error_body.get("error")
            )
        except (ValueError, KeyError):
            detail = raw.decode(errors="replace")[:300] if raw else None
        raise HTTPException(status_code=error.code, detail=detail or "Authentication request failed") from error
    except URLError as error:
        raise HTTPException(status_code=503, detail="Authentication service is unavailable") from error


def sign_in_supabase(email: str, password: str) -> dict:
    return _supabase_request(
        "token?grant_type=password",
        method="POST",
        payload={"email": email, "password": password},
    )


def send_password_reset(email: str, redirect_to: str | None = None) -> None:
    if not os.getenv("SUPABASE_URL"):
        return
    path = f"recover?redirect_to={redirect_to}" if redirect_to else "recover"
    _supabase_request(path, method="POST", payload={"email": email})


def get_current_profile(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> Profile:
    """Validate the Bearer JWT, verify active session and non-banned status, and return Profile."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    payload = decode_access_token(credentials.credentials)
    user_id = payload["sub"]
    session_id = payload.get("sid")

    profile = session.get(Profile, user_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found")

    if profile.is_banned:
        reason = f": {profile.ban_reason}" if profile.ban_reason else ""
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your account has been banned{reason}",
        )

    if session_id:
        user_session = session.get(UserSessionRecord, session_id)
        now = datetime.now(timezone.utc)
        if user_session is None or user_session.user_id != user_id or user_session.revoked_at is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has been revoked",
            )
        expires_at = user_session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session has expired",
            )
        user_session.last_active_at = now
        session.commit()

    return profile


def require_roles(*roles: str) -> Callable:
    def dependency(profile: Profile = Depends(get_current_profile)) -> Profile:
        if profile.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission to perform this action")
        return profile

    return dependency


def get_owned_profile(
    borrowing_user_id: str,
    profile: Profile,
) -> None:
    if profile.role == "member" and borrowing_user_id != profile.auth_user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own borrowing records")
