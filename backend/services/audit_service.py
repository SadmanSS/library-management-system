"""Audit logging helper for recording security and administrative events."""

from fastapi import Request
from sqlalchemy.orm import Session

from models import AuditLog


def extract_client_meta(req: Request | None) -> tuple[str | None, str | None]:
    """Extract client IP address and browser/user-agent from a FastAPI Request."""
    if req is None:
        return None, None
    ip = (
        req.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (req.client.host if req.client else None)
    )
    browser = req.headers.get("x-device-browser") or req.headers.get("user-agent")
    if browser:
        browser = browser[:255]
    return ip, browser


def log_audit_event(
    session: Session,
    *,
    event_type: str,
    actor_id: str | None = None,
    actor_email: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    ip_address: str | None = None,
    browser: str | None = None,
    details: str | None = None,
    req: Request | None = None,
) -> AuditLog:
    """Persist an audit log entry."""
    if req is not None and (ip_address is None or browser is None):
        req_ip, req_browser = extract_client_meta(req)
        ip_address = ip_address or req_ip
        browser = browser or req_browser

    entry = AuditLog(
        event_type=event_type,
        actor_id=actor_id,
        actor_email=actor_email,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        ip_address=ip_address,
        browser=browser,
        details=details[:1000] if details else None,
    )
    session.add(entry)
    session.commit()
    return entry
