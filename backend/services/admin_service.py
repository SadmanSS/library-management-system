import csv
import io
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from models import AuditLog, Book, Borrowing, Group, GroupMember, Profile, UserSessionRecord
from schemas import RoleUpdate
from services.audit_service import log_audit_event


def get_overview_stats(session: Session) -> dict:
    seven_days_ago = datetime.now(timezone.utc) - timedelta(days=7)
    return {
        "total_users": session.scalar(select(func.count(Profile.auth_user_id))) or 0,
        "banned_users": session.scalar(select(func.count(Profile.auth_user_id)).where(Profile.is_banned.is_(True))) or 0,
        "total_books": session.scalar(select(func.count(Book.id))) or 0,
        "total_borrowings": session.scalar(select(func.count(Borrowing.id))) or 0,
        "total_groups": session.scalar(select(func.count(Group.id))) or 0,
        "new_users_7d": session.scalar(select(func.count(Profile.auth_user_id)).where(Profile.created_at >= seven_days_ago)) or 0,
        "new_books_7d": session.scalar(select(func.count(Book.id)).where(Book.created_at >= seven_days_ago)) or 0,
        "new_groups_7d": session.scalar(select(func.count(Group.id)).where(Group.created_at >= seven_days_ago)) or 0,
    }


def _user_filter_query(q: str | None, role: str | None, status: str | None):
    stmt = select(Profile)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Profile.email.ilike(pattern), Profile.full_name.ilike(pattern)))
    if role and role != "all":
        stmt = stmt.where(Profile.role == role)
    if status == "banned":
        stmt = stmt.where(Profile.is_banned.is_(True))
    elif status == "active":
        stmt = stmt.where(Profile.is_banned.is_(False))
    return stmt


def list_users_paginated(
    session: Session,
    q: str | None = None,
    role: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    base = _user_filter_query(q, role, status)
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
    items = session.scalars(
        base.order_by(Profile.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def get_user_detail(auth_user_id: str, session: Session) -> dict:
    profile = session.get(Profile, auth_user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="User profile not found")

    borrowings = session.scalars(
        select(Borrowing).where(Borrowing.user_id == auth_user_id).order_by(Borrowing.borrowed_at.desc())
    ).all()
    member_group_ids = select(GroupMember.group_id).where(GroupMember.user_id == auth_user_id)
    groups = session.scalars(
        select(Group).where(or_(Group.owner_id == auth_user_id, Group.id.in_(member_group_ids)))
    ).all()
    now = datetime.now(timezone.utc)
    sessions = session.scalars(
        select(UserSessionRecord)
        .where(
            UserSessionRecord.user_id == auth_user_id,
            UserSessionRecord.revoked_at.is_(None),
            UserSessionRecord.expires_at > now,
        )
        .order_by(UserSessionRecord.last_active_at.desc())
    ).all()
    activity = session.scalars(
        select(AuditLog)
        .where(or_(AuditLog.actor_id == auth_user_id, AuditLog.target_id == auth_user_id))
        .order_by(AuditLog.created_at.desc())
        .limit(25)
    ).all()
    return {
        "profile": profile,
        "borrowings": [
            {
                "id": b.id,
                "book_id": b.book_id,
                "borrower_name": b.borrower_name,
                "due_date": b.due_date.isoformat(),
                "status": b.status,
                "borrowed_at": b.borrowed_at.isoformat(),
            }
            for b in borrowings
        ],
        "groups": [{"id": g.id, "name": g.name, "is_owner": g.owner_id == auth_user_id} for g in groups],
        "sessions": [
            {
                "id": s.id,
                "device_name": s.device_name,
                "ip_address": s.ip_address,
                "last_active": s.last_active_at.isoformat(),
            }
            for s in sessions
        ],
        "recent_activity": activity,
    }


def update_user_role(
    auth_user_id: str,
    role_update: RoleUpdate,
    current_profile: Profile,
    session: Session,
    req: Request | None = None,
) -> Profile:
    if auth_user_id == current_profile.auth_user_id:
        raise HTTPException(status_code=400, detail="You cannot change your own role")
    profile = session.get(Profile, auth_user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="User profile not found")
    old_role = profile.role
    profile.role = role_update.role
    session.commit()
    session.refresh(profile)
    log_audit_event(
        session,
        event_type="role_change",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="user",
        target_id=profile.auth_user_id,
        details=f"Changed role for {profile.email} from {old_role} to {profile.role}",
        req=req,
    )
    return profile


def ban_user(
    auth_user_id: str,
    reason: str,
    current_profile: Profile,
    session: Session,
    req: Request | None = None,
) -> Profile:
    if auth_user_id == current_profile.auth_user_id:
        raise HTTPException(status_code=400, detail="You cannot ban yourself")
    profile = session.get(Profile, auth_user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="User profile not found")
    if profile.role == "admin":
        raise HTTPException(status_code=400, detail="You cannot ban another admin")

    now = datetime.now(timezone.utc)
    profile.is_banned = True
    profile.ban_reason = reason.strip()
    profile.banned_at = now
    active_sessions = session.scalars(
        select(UserSessionRecord).where(
            UserSessionRecord.user_id == auth_user_id,
            UserSessionRecord.revoked_at.is_(None),
        )
    ).all()
    for s in active_sessions:
        s.revoked_at = now
    session.commit()
    session.refresh(profile)
    log_audit_event(
        session,
        event_type="ban",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="user",
        target_id=profile.auth_user_id,
        details=f"Banned {profile.email}: {profile.ban_reason}",
        req=req,
    )
    return profile


def unban_user(
    auth_user_id: str,
    current_profile: Profile,
    session: Session,
    req: Request | None = None,
) -> Profile:
    profile = session.get(Profile, auth_user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="User profile not found")
    profile.is_banned = False
    profile.ban_reason = None
    profile.banned_at = None
    profile.failed_login_attempts = 0
    profile.locked_until = None
    session.commit()
    session.refresh(profile)
    log_audit_event(
        session,
        event_type="unban",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="user",
        target_id=profile.auth_user_id,
        details=f"Unbanned {profile.email}",
        req=req,
    )
    return profile


def revoke_user_sessions(
    auth_user_id: str,
    current_profile: Profile,
    session: Session,
    req: Request | None = None,
) -> dict:
    profile = session.get(Profile, auth_user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="User profile not found")
    now = datetime.now(timezone.utc)
    active = session.scalars(
        select(UserSessionRecord).where(
            UserSessionRecord.user_id == auth_user_id,
            UserSessionRecord.revoked_at.is_(None),
        )
    ).all()
    for s in active:
        s.revoked_at = now
    session.commit()
    log_audit_event(
        session,
        event_type="logout",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="user",
        target_id=auth_user_id,
        details=f"Admin revoked {len(active)} session(s) for {profile.email}",
        req=req,
    )
    return {"revoked_count": len(active)}


def bulk_ban_users(
    user_ids: list[str],
    reason: str,
    current_profile: Profile,
    session: Session,
    req: Request | None = None,
) -> dict:
    count = 0
    for uid in user_ids:
        if uid == current_profile.auth_user_id:
            continue
        p = session.get(Profile, uid)
        if p and p.role != "admin" and not p.is_banned:
            ban_user(uid, reason, current_profile, session, req)
            count += 1
    return {"updated": count}


def bulk_unban_users(
    user_ids: list[str],
    current_profile: Profile,
    session: Session,
    req: Request | None = None,
) -> dict:
    count = 0
    for uid in user_ids:
        p = session.get(Profile, uid)
        if p and p.is_banned:
            unban_user(uid, current_profile, session, req)
            count += 1
    return {"updated": count}


def list_moderation_records(session: Session, q: str | None = None) -> dict:
    book_stmt = select(Book)
    if q:
        pat = f"%{q.strip()}%"
        book_stmt = book_stmt.where(or_(Book.title.ilike(pat), Book.author.ilike(pat), Book.isbn.ilike(pat)))
    books = session.scalars(book_stmt.order_by(Book.created_at.desc())).all()

    group_stmt = select(Group)
    if q:
        pat = f"%{q.strip()}%"
        group_stmt = group_stmt.where(Group.name.ilike(pat))
    groups = session.scalars(group_stmt.order_by(Group.created_at.desc())).all()

    return {
        "books": [
            {
                "id": b.id,
                "title": b.title,
                "author": b.author,
                "isbn": b.isbn,
                "category": b.category,
                "available_copies": b.available_copies,
                "total_copies": b.total_copies,
            }
            for b in books
        ],
        "groups": [
            {
                "id": g.id,
                "name": g.name,
                "description": g.description,
                "owner_id": g.owner_id,
                "created_at": g.created_at.isoformat(),
            }
            for g in groups
        ],
    }


def delete_book_admin(book_id: int, current_profile: Profile, session: Session, req: Request | None = None) -> None:
    book = session.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    title = book.title
    session.delete(book)
    session.commit()
    log_audit_event(
        session,
        event_type="delete",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="book",
        target_id=str(book_id),
        details=f"Deleted book '{title}'",
        req=req,
    )


def bulk_delete_books(ids: list[int], current_profile: Profile, session: Session, req: Request | None = None) -> dict:
    deleted = 0
    for bid in ids:
        book = session.get(Book, bid)
        if book:
            session.delete(book)
            deleted += 1
    session.commit()
    if deleted:
        log_audit_event(
            session,
            event_type="delete",
            actor_id=current_profile.auth_user_id,
            actor_email=current_profile.email,
            target_type="book",
            details=f"Bulk deleted {deleted} book(s): {ids}",
            req=req,
        )
    return {"deleted": deleted}


def delete_group_admin(group_id: int, current_profile: Profile, session: Session, req: Request | None = None) -> None:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    name = group.name
    session.delete(group)
    session.commit()
    log_audit_event(
        session,
        event_type="delete",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="group",
        target_id=str(group_id),
        details=f"Deleted group '{name}'",
        req=req,
    )


def bulk_delete_groups(ids: list[int], current_profile: Profile, session: Session, req: Request | None = None) -> dict:
    deleted = 0
    for gid in ids:
        group = session.get(Group, gid)
        if group:
            session.delete(group)
            deleted += 1
    session.commit()
    if deleted:
        log_audit_event(
            session,
            event_type="delete",
            actor_id=current_profile.auth_user_id,
            actor_email=current_profile.email,
            target_type="group",
            details=f"Bulk deleted {deleted} group(s): {ids}",
            req=req,
        )
    return {"deleted": deleted}


def _audit_filter_query(event_type: str | None, q: str | None):
    stmt = select(AuditLog)
    if event_type and event_type != "all":
        stmt = stmt.where(AuditLog.event_type == event_type)
    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                AuditLog.actor_email.ilike(pat),
                AuditLog.ip_address.ilike(pat),
                AuditLog.details.ilike(pat),
            )
        )
    return stmt


def list_audit_logs(
    session: Session,
    event_type: str | None = None,
    q: str | None = None,
    page: int = 1,
    page_size: int = 30,
) -> dict:
    base = _audit_filter_query(event_type, q)
    total = session.scalar(select(func.count()).select_from(base.subquery())) or 0
    items = session.scalars(
        base.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def get_security_summary(session: Session) -> dict:
    by_ip = session.execute(
        select(AuditLog.ip_address, func.count(AuditLog.id).label("attempts"))
        .where(AuditLog.event_type == "failed_login", AuditLog.ip_address.is_not(None))
        .group_by(AuditLog.ip_address)
        .order_by(func.count(AuditLog.id).desc())
        .limit(20)
    ).all()
    by_account = session.execute(
        select(AuditLog.actor_email, func.count(AuditLog.id).label("attempts"))
        .where(AuditLog.event_type == "failed_login", AuditLog.actor_email.is_not(None))
        .group_by(AuditLog.actor_email)
        .order_by(func.count(AuditLog.id).desc())
        .limit(20)
    ).all()
    return {
        "failed_by_ip": [{"ip_address": row[0], "attempts": row[1]} for row in by_ip],
        "failed_by_account": [{"email": row[0], "attempts": row[1]} for row in by_account],
    }


def _to_csv(headers: list[str], rows: list[list]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue()


def export_users_csv(
    session: Session,
    current_profile: Profile,
    q: str | None = None,
    role: str | None = None,
    status: str | None = None,
    req: Request | None = None,
) -> str:
    users = session.scalars(_user_filter_query(q, role, status).order_by(Profile.created_at.desc())).all()
    log_audit_event(
        session,
        event_type="export",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="users_csv",
        details=f"Exported {len(users)} users (q={q}, role={role}, status={status})",
        req=req,
    )
    return _to_csv(
        ["auth_user_id", "email", "full_name", "role", "is_banned", "ban_reason", "created_at"],
        [
            [u.auth_user_id, u.email, u.full_name or "", u.role, u.is_banned, u.ban_reason or "", u.created_at.isoformat()]
            for u in users
        ],
    )


def export_records_csv(
    session: Session,
    current_profile: Profile,
    q: str | None = None,
    req: Request | None = None,
) -> str:
    data = list_moderation_records(session, q=q)
    books = data["books"]
    log_audit_event(
        session,
        event_type="export",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="records_csv",
        details=f"Exported {len(books)} books (q={q})",
        req=req,
    )
    return _to_csv(
        ["id", "title", "author", "isbn", "category", "available_copies", "total_copies"],
        [[b["id"], b["title"], b["author"], b["isbn"], b["category"], b["available_copies"], b["total_copies"]] for b in books],
    )


def export_activity_csv(
    session: Session,
    current_profile: Profile,
    event_type: str | None = None,
    q: str | None = None,
    req: Request | None = None,
) -> str:
    logs = session.scalars(_audit_filter_query(event_type, q).order_by(AuditLog.created_at.desc())).all()
    log_audit_event(
        session,
        event_type="export",
        actor_id=current_profile.auth_user_id,
        actor_email=current_profile.email,
        target_type="activity_csv",
        details=f"Exported {len(logs)} audit logs (event_type={event_type}, q={q})",
        req=req,
    )
    return _to_csv(
        ["id", "event_type", "actor_email", "target_type", "target_id", "ip_address", "browser", "details", "created_at"],
        [
            [
                l.id,
                l.event_type,
                l.actor_email or "",
                l.target_type or "",
                l.target_id or "",
                l.ip_address or "",
                l.browser or "",
                l.details or "",
                l.created_at.isoformat(),
            ]
            for l in logs
        ],
    )
