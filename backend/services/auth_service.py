from datetime import datetime, timedelta, timezone
import os
import re
import uuid

from fastapi import HTTPException, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    get_refresh_token_ttl_days,
    hash_password,
    hash_refresh_token,
    send_password_reset,
    sign_in_supabase,
    verify_password,
)
from models import Profile, UserSessionRecord
from schemas import (
    ChangePasswordRequest,
    LoginRequest,
    PasswordResetRequest,
    ProfileUpdate,
    RegisterRequest,
    UserSession,
)
from services.audit_service import extract_client_meta, log_audit_event
from storage import upload_avatar_image

REFRESH_COOKIE_NAME = "lms_refresh_token"
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 5


def _is_secure_cookie(req: Request) -> bool:
    return req.url.scheme == "https" or bool(os.getenv("VERCEL"))


def _set_refresh_cookie(response: Response, refresh_token: str, req: Request) -> None:
    max_age = get_refresh_token_ttl_days() * 24 * 60 * 60
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=_is_secure_cookie(req),
        samesite="lax",
        path="/api/auth",
        max_age=max_age,
    )


def _clear_refresh_cookie(response: Response, req: Request) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path="/api/auth",
        httponly=True,
        secure=_is_secure_cookie(req),
        samesite="lax",
    )


def _get_session_id_from_token(token: str | None) -> str | None:
    if not token:
        return None
    try:
        payload = decode_access_token(token)
        return payload.get("sid")
    except HTTPException:
        return None


def parse_user_agent(ua_str: str | None) -> dict[str, str]:
    """Parse a User-Agent string into device type, browser, OS, and display name."""
    if not ua_str:
        return {
            "device_type": "Laptop",
            "browser": "Web Browser",
            "os": "Desktop",
            "device_name": "Laptop • Web Browser",
        }

    ua = ua_str.lower()
    is_mobile = any(x in ua for x in ("mobile", "mobi", "iphone", "ipod", "android", "phone"))
    is_tablet = any(x in ua for x in ("ipad", "tablet")) or ("android" in ua and "mobile" not in ua)

    if "iphone" in ua or "ipod" in ua:
        os_name, dev_type = "iOS", "Phone"
    elif "ipad" in ua:
        os_name, dev_type = "iPadOS", "Tablet"
    elif "android" in ua:
        os_name = "Android"
        dev_type = "Tablet" if is_tablet else "Phone"
    elif "windows" in ua:
        os_name = "Windows"
        dev_type = "Laptop" if ("touch" in ua or "portable" in ua or "notebook" in ua) else "Desktop / Laptop"
    elif "macintosh" in ua or "mac os" in ua:
        os_name, dev_type = "macOS", "Laptop"
    elif "linux" in ua and not is_mobile:
        os_name, dev_type = "Linux", "Desktop"
    else:
        os_name = "Desktop"
        dev_type = "Phone" if is_mobile else "Laptop"

    if "edg/" in ua or "edge/" in ua:
        browser_name = "Microsoft Edge"
    elif "opr/" in ua or "opera" in ua:
        browser_name = "Opera"
    elif "brave" in ua:
        browser_name = "Brave"
    elif "crios" in ua or ("chrome" in ua and "safari" in ua):
        browser_name = "Google Chrome"
    elif "fxios" in ua or "firefox" in ua:
        browser_name = "Mozilla Firefox"
    elif "safari" in ua and "chrome" not in ua:
        browser_name = "Apple Safari"
    else:
        browser_name = "Web Browser"

    return {
        "device_type": dev_type,
        "browser": browser_name,
        "os": os_name,
        "device_name": f"{dev_type} • {browser_name}",
    }


def _create_session_tokens(
    profile: Profile,
    req: Request,
    response: Response,
    session: Session,
) -> tuple[str, int, str]:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=get_refresh_token_ttl_days())
    session_id = str(uuid.uuid4())
    refresh_token = generate_refresh_token()

    client_ua = req.headers.get("x-device-user-agent") or req.headers.get("user-agent")
    parsed = parse_user_agent(client_ua)
    ip_address, _ = extract_client_meta(req)

    device_type = req.headers.get("x-device-type") or parsed["device_type"]
    browser = req.headers.get("x-device-browser") or parsed["browser"]
    os_name = req.headers.get("x-device-os") or parsed["os"]

    session.add(
        UserSessionRecord(
            id=session_id,
            user_id=profile.auth_user_id,
            refresh_token_hash=hash_refresh_token(refresh_token),
            device_name=f"{device_type} • {browser}",
            device_type=device_type,
            browser=browser,
            os=os_name,
            ip_address=ip_address,
            created_at=now,
            last_active_at=now,
            expires_at=expires_at,
        )
    )
    session.commit()

    access_token, expires_in = create_access_token(profile.auth_user_id, profile.role, session_id)
    _set_refresh_cookie(response, refresh_token, req)
    return access_token, expires_in, session_id


def _validate_password_strength(password: str) -> None:
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise HTTPException(
            status_code=400,
            detail="Password must be at least 8 characters and include both letters and numbers",
        )


def register_user(request: RegisterRequest, req: Request, response: Response, session: Session) -> dict:
    """Validate registration details, hash password with Argon2+pepper, create profile and session."""
    email = request.email.strip().lower()
    if not request.full_name or not request.full_name.strip():
        raise HTTPException(status_code=400, detail="Full name is required.")
    if not request.phone or not request.phone.strip():
        raise HTTPException(status_code=400, detail="Mobile number is required.")
    _validate_password_strength(request.password)

    existing = session.scalar(select(Profile).where(Profile.email == email))
    if existing is not None:
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    initial_admin = os.getenv("INITIAL_ADMIN_EMAIL", "").strip().lower()
    profile = Profile(
        auth_user_id=str(uuid.uuid4()),
        email=email,
        full_name=request.full_name.strip(),
        phone=request.phone.strip(),
        role="admin" if initial_admin and email == initial_admin else "member",
        password_hash=hash_password(request.password),
    )
    session.add(profile)
    try:
        session.commit()
        session.refresh(profile)
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists") from error

    access_token, expires_in, _ = _create_session_tokens(profile, req, response, session)
    log_audit_event(
        session,
        event_type="register",
        actor_id=profile.auth_user_id,
        actor_email=profile.email,
        target_type="user",
        target_id=profile.auth_user_id,
        details="User registered",
        req=req,
    )
    return {
        "access_token": access_token,
        "expires_in": expires_in,
        "user": {"id": profile.auth_user_id, "email": profile.email, "role": profile.role},
        "message": "Registration successful.",
    }


def login_user(request: LoginRequest, req: Request, response: Response, session: Session) -> dict:
    """Authenticate a user with Argon2+pepper, enforce lockout/ban, and issue JWT + refresh cookie."""
    email = request.email.strip().lower()
    profile = session.scalar(select(Profile).where(Profile.email == email))
    now = datetime.now(timezone.utc)

    if profile is not None and profile.locked_until is not None:
        locked_until = profile.locked_until
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            log_audit_event(
                session,
                event_type="failed_login",
                actor_id=profile.auth_user_id,
                actor_email=email,
                details="Login blocked due to temporary account lockout",
                req=req,
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Please try again in a few minutes.",
            )

    authenticated = False
    if profile is not None and profile.password_hash:
        authenticated = verify_password(request.password, profile.password_hash)
    elif os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_ANON_KEY"):
        # One-time migration path for existing Supabase Auth accounts
        try:
            supa = sign_in_supabase(email, request.password)
            supa_user = supa.get("user") or {}
            if profile is None and supa_user.get("id"):
                initial_admin = os.getenv("INITIAL_ADMIN_EMAIL", "").strip().lower()
                meta = supa_user.get("user_metadata") or {}
                profile = Profile(
                    auth_user_id=supa_user["id"],
                    email=email,
                    full_name=meta.get("full_name"),
                    phone=meta.get("phone"),
                    avatar_url=meta.get("avatar_url"),
                    role="admin" if initial_admin and email == initial_admin else "member",
                )
                session.add(profile)
            if profile is not None:
                profile.password_hash = hash_password(request.password)
                session.commit()
                session.refresh(profile)
                authenticated = True
        except HTTPException:
            authenticated = False

    if not authenticated or profile is None:
        if profile is not None:
            profile.failed_login_attempts += 1
            if profile.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
                profile.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            session.commit()
        log_audit_event(
            session,
            event_type="failed_login",
            actor_id=profile.auth_user_id if profile else None,
            actor_email=email,
            details="Invalid email or password",
            req=req,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid login credentials")

    if profile.is_banned:
        reason = f": {profile.ban_reason}" if profile.ban_reason else ""
        log_audit_event(
            session,
            event_type="failed_login",
            actor_id=profile.auth_user_id,
            actor_email=profile.email,
            details=f"Banned account login attempt{reason}",
            req=req,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your account has been banned{reason}",
        )

    profile.failed_login_attempts = 0
    profile.locked_until = None
    session.commit()

    access_token, expires_in, _ = _create_session_tokens(profile, req, response, session)
    log_audit_event(
        session,
        event_type="login",
        actor_id=profile.auth_user_id,
        actor_email=profile.email,
        target_type="user",
        target_id=profile.auth_user_id,
        details="Successful login",
        req=req,
    )
    return {
        "access_token": access_token,
        "expires_in": expires_in,
        "user": {"id": profile.auth_user_id, "email": profile.email, "role": profile.role},
    }


def refresh_session(
    refresh_token: str | None,
    req: Request,
    response: Response,
    session: Session,
) -> dict:
    """Validate and rotate the httpOnly refresh token, returning a new short-lived access JWT."""
    token_value = refresh_token or req.cookies.get(REFRESH_COOKIE_NAME)
    if not token_value:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing")

    token_hash = hash_refresh_token(token_value)
    user_session = session.scalar(
        select(UserSessionRecord).where(UserSessionRecord.refresh_token_hash == token_hash)
    )
    now = datetime.now(timezone.utc)
    if user_session is None or user_session.revoked_at is not None:
        _clear_refresh_cookie(response, req)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or revoked refresh token")

    expires_at = user_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        _clear_refresh_cookie(response, req)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has expired")

    profile = session.get(Profile, user_session.user_id)
    if profile is None:
        _clear_refresh_cookie(response, req)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found")
    if profile.is_banned:
        user_session.revoked_at = now
        session.commit()
        _clear_refresh_cookie(response, req)
        reason = f": {profile.ban_reason}" if profile.ban_reason else ""
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Your account has been banned{reason}")

    # Rotate refresh token
    new_refresh = generate_refresh_token()
    user_session.refresh_token_hash = hash_refresh_token(new_refresh)
    user_session.last_active_at = now
    user_session.expires_at = now + timedelta(days=get_refresh_token_ttl_days())
    session.commit()

    access_token, expires_in = create_access_token(profile.auth_user_id, profile.role, user_session.id)
    _set_refresh_cookie(response, new_refresh, req)
    return {"access_token": access_token, "expires_in": expires_in}


def logout_user(
    token: str | None,
    scope: str,
    req: Request,
    response: Response,
    session: Session,
) -> dict:
    """Revoke current, other, or all sessions and clear refresh cookie when appropriate."""
    valid_scopes = {"local", "others", "global"}
    target_scope = scope if scope in valid_scopes else "local"
    now = datetime.now(timezone.utc)

    current_session_id = _get_session_id_from_token(token)
    user_id = None
    if token:
        try:
            user_id = decode_access_token(token).get("sub")
        except HTTPException:
            user_id = None

    if not current_session_id:
        cookie_token = req.cookies.get(REFRESH_COOKIE_NAME)
        if cookie_token:
            rec = session.scalar(
                select(UserSessionRecord).where(
                    UserSessionRecord.refresh_token_hash == hash_refresh_token(cookie_token)
                )
            )
            if rec:
                current_session_id = rec.id
                user_id = rec.user_id

    if user_id:
        if target_scope == "local" and current_session_id:
            rec = session.get(UserSessionRecord, current_session_id)
            if rec and rec.revoked_at is None:
                rec.revoked_at = now
        elif target_scope == "others" and current_session_id:
            others = session.scalars(
                select(UserSessionRecord).where(
                    UserSessionRecord.user_id == user_id,
                    UserSessionRecord.id != current_session_id,
                    UserSessionRecord.revoked_at.is_(None),
                )
            ).all()
            for item in others:
                item.revoked_at = now
        elif target_scope == "global":
            all_sessions = session.scalars(
                select(UserSessionRecord).where(
                    UserSessionRecord.user_id == user_id,
                    UserSessionRecord.revoked_at.is_(None),
                )
            ).all()
            for item in all_sessions:
                item.revoked_at = now
        session.commit()

        profile = session.get(Profile, user_id)
        log_audit_event(
            session,
            event_type="logout",
            actor_id=user_id,
            actor_email=profile.email if profile else None,
            details=f"Logged out ({target_scope})",
            req=req,
        )

    if target_scope in ("local", "global"):
        _clear_refresh_cookie(response, req)

    return {"message": f"Logged out ({target_scope})", "scope": target_scope}


def change_password(
    payload: ChangePasswordRequest,
    profile: Profile,
    token: str | None,
    req: Request,
    session: Session,
) -> dict:
    """Verify current password, validate new password, update hash, and revoke other sessions."""
    if not profile.password_hash or not verify_password(payload.current_password, profile.password_hash):
        log_audit_event(
            session,
            event_type="failed_login",
            actor_id=profile.auth_user_id,
            actor_email=profile.email,
            details="Failed password change: incorrect current password",
            req=req,
        )
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=400, detail="New password must be different from the current password")
    _validate_password_strength(payload.new_password)

    profile.password_hash = hash_password(payload.new_password)
    current_sid = _get_session_id_from_token(token)
    now = datetime.now(timezone.utc)
    other_sessions = session.scalars(
        select(UserSessionRecord).where(
            UserSessionRecord.user_id == profile.auth_user_id,
            UserSessionRecord.revoked_at.is_(None),
        )
    ).all()
    for item in other_sessions:
        if item.id != current_sid:
            item.revoked_at = now
    session.commit()

    log_audit_event(
        session,
        event_type="password_change",
        actor_id=profile.auth_user_id,
        actor_email=profile.email,
        target_type="user",
        target_id=profile.auth_user_id,
        details="Password changed successfully",
        req=req,
    )
    return {"message": "Password updated successfully"}


def request_password_reset(request: PasswordResetRequest) -> dict:
    send_password_reset(request.email, request.redirect_to)
    return {"message": "If an account exists for that email, a password reset link has been sent."}


def update_user_profile(update: ProfileUpdate, profile: Profile, session: Session) -> Profile:
    if update.full_name is not None:
        profile.full_name = update.full_name
    if update.phone is not None:
        profile.phone = update.phone
    if update.avatar_url is not None:
        profile.avatar_url = update.avatar_url
    session.commit()
    session.refresh(profile)
    return profile


def delete_user_avatar(profile: Profile, session: Session) -> Profile:
    profile.avatar_url = None
    session.commit()
    session.refresh(profile)
    return profile


def list_user_sessions(
    request: Request,
    profile: Profile,
    token: str | None,
    session: Session,
) -> list[UserSession]:
    """List active, non-revoked sessions for the authenticated user."""
    current_sid = _get_session_id_from_token(token)
    now = datetime.now(timezone.utc)
    rows = session.scalars(
        select(UserSessionRecord)
        .where(
            UserSessionRecord.user_id == profile.auth_user_id,
            UserSessionRecord.revoked_at.is_(None),
            UserSessionRecord.expires_at > now,
        )
        .order_by(UserSessionRecord.last_active_at.desc())
    ).all()

    return [
        UserSession(
            id=row.id,
            device_name=row.device_name,
            device_type=row.device_type,
            browser=row.browser,
            os=row.os,
            ip_address=row.ip_address,
            last_active=row.last_active_at.isoformat(),
            is_current=row.id == current_sid,
        )
        for row in rows
    ]


def revoke_user_session(
    session_id: str,
    profile: Profile,
    req: Request,
    session: Session,
) -> dict:
    """Revoke a specific session owned by the authenticated user."""
    rec = session.get(UserSessionRecord, session_id)
    if rec is None or rec.user_id != profile.auth_user_id:
        raise HTTPException(status_code=404, detail="Session not found")
    if rec.revoked_at is None:
        rec.revoked_at = datetime.now(timezone.utc)
        session.commit()
        log_audit_event(
            session,
            event_type="logout",
            actor_id=profile.auth_user_id,
            actor_email=profile.email,
            target_type="session",
            target_id=session_id,
            details="Revoked specific session",
            req=req,
        )
    return {"message": "Session revoked"}


def upload_user_avatar(avatar: UploadFile, profile: Profile, session: Session) -> Profile:
    if not avatar or not avatar.filename:
        raise HTTPException(status_code=400, detail="Avatar image is required")
    public_url = upload_avatar_image(avatar)
    profile.avatar_url = public_url
    session.commit()
    session.refresh(profile)
    return profile
