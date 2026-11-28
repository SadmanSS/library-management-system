from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from database import get_session
from models import Profile
from rbac import Permissions, require_permission
from schemas import BanRequest, BulkIntIdsRequest, BulkUserIdsRequest, ProfileRead, RoleUpdate
from services import admin_service

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/stats")
def overview_stats(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.ADMIN_DASHBOARD)),
):
    return admin_service.get_overview_stats(session)


@router.get("/users")
def list_users(
    q: str | None = Query(default=None),
    role: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.ADMIN_USER_MANAGE)),
):
    data = admin_service.list_users_paginated(session, q=q, role=role, status=status_filter, page=page, page_size=page_size)
    data["items"] = [ProfileRead.model_validate(u) for u in data["items"]]
    return data


@router.get("/users/{auth_user_id}")
def get_user_detail(
    auth_user_id: str,
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.ADMIN_USER_MANAGE)),
):
    detail = admin_service.get_user_detail(auth_user_id, session)
    detail["profile"] = ProfileRead.model_validate(detail["profile"])
    return detail


@router.patch("/users/{auth_user_id}/role", response_model=ProfileRead)
def update_user_role(
    auth_user_id: str,
    role: RoleUpdate,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_USER_MANAGE)),
):
    return admin_service.update_user_role(auth_user_id, role, current, session, req)


@router.post("/users/{auth_user_id}/ban", response_model=ProfileRead)
def ban_user(
    auth_user_id: str,
    payload: BanRequest,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_USER_BAN)),
):
    return admin_service.ban_user(auth_user_id, payload.reason, current, session, req)


@router.post("/users/{auth_user_id}/unban", response_model=ProfileRead)
def unban_user(
    auth_user_id: str,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_USER_BAN)),
):
    return admin_service.unban_user(auth_user_id, current, session, req)


@router.post("/users/{auth_user_id}/revoke-sessions")
def revoke_sessions(
    auth_user_id: str,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_USER_MANAGE)),
):
    return admin_service.revoke_user_sessions(auth_user_id, current, session, req)


@router.post("/users/bulk-ban")
def bulk_ban(
    payload: BulkUserIdsRequest,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_USER_BAN)),
):
    return admin_service.bulk_ban_users(payload.user_ids, payload.reason or "Bulk ban by administrator", current, session, req)


@router.post("/users/bulk-unban")
def bulk_unban(
    payload: BulkUserIdsRequest,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_USER_BAN)),
):
    return admin_service.bulk_unban_users(payload.user_ids, current, session, req)


@router.get("/records")
def list_records(
    q: str | None = Query(default=None),
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.ADMIN_CONTENT_MODERATE)),
):
    return admin_service.list_moderation_records(session, q=q)


@router.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_book(
    book_id: int,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_CONTENT_MODERATE)),
):
    admin_service.delete_book_admin(book_id, current, session, req)


@router.post("/books/bulk-delete")
def bulk_delete_books(
    payload: BulkIntIdsRequest,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_CONTENT_MODERATE)),
):
    return admin_service.bulk_delete_books(payload.ids, current, session, req)


@router.delete("/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(
    group_id: int,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_CONTENT_MODERATE)),
):
    admin_service.delete_group_admin(group_id, current, session, req)


@router.post("/groups/bulk-delete")
def bulk_delete_groups(
    payload: BulkIntIdsRequest,
    req: Request,
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_CONTENT_MODERATE)),
):
    return admin_service.bulk_delete_groups(payload.ids, current, session, req)


@router.get("/audit-logs")
def list_audit_logs(
    event_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.ADMIN_AUDIT_VIEW)),
):
    return admin_service.list_audit_logs(session, event_type=event_type, q=q, page=page, page_size=page_size)


@router.get("/security")
def security_summary(
    session: Session = Depends(get_session),
    _: Profile = Depends(require_permission(Permissions.ADMIN_AUDIT_VIEW)),
):
    return admin_service.get_security_summary(session)


@router.get("/export/users")
def export_users(
    req: Request,
    q: str | None = Query(default=None),
    role: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_EXPORT)),
):
    csv_text = admin_service.export_users_csv(session, current, q=q, role=role, status=status_filter, req=req)
    return Response(content=csv_text, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=users.csv"})


@router.get("/export/records")
def export_records(
    req: Request,
    q: str | None = Query(default=None),
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_EXPORT)),
):
    csv_text = admin_service.export_records_csv(session, current, q=q, req=req)
    return Response(content=csv_text, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=records.csv"})


@router.get("/export/activity")
def export_activity(
    req: Request,
    event_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
    session: Session = Depends(get_session),
    current: Profile = Depends(require_permission(Permissions.ADMIN_EXPORT)),
):
    csv_text = admin_service.export_activity_csv(session, current, event_type=event_type, q=q, req=req)
    return Response(content=csv_text, media_type="text/csv", headers={"Content-Disposition": "attachment; filename=activity.csv"})
