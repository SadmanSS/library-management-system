"""Centralized Role-Based Access Control (RBAC) and permission helpers."""

from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import get_current_profile
from models import Group, GroupMember, Profile


class Permissions:
    BOOK_CREATE = "book:create"
    BOOK_UPDATE = "book:update"
    BOOK_DELETE = "book:delete"
    BORROW_OWN = "borrow:own"
    BORROW_MANAGE = "borrow:manage"
    GROUP_ACCESS = "group:access"
    ADMIN_DASHBOARD = "admin:dashboard"
    ADMIN_USER_MANAGE = "admin:user_manage"
    ADMIN_USER_BAN = "admin:user_ban"
    ADMIN_CONTENT_MODERATE = "admin:content_moderate"
    ADMIN_AUDIT_VIEW = "admin:audit_view"
    ADMIN_EXPORT = "admin:export"


ROLE_PERMISSIONS: dict[str, set[str]] = {
    "member": {
        Permissions.BORROW_OWN,
        Permissions.GROUP_ACCESS,
    },
    "librarian": {
        Permissions.BOOK_CREATE,
        Permissions.BOOK_UPDATE,
        Permissions.BOOK_DELETE,
        Permissions.BORROW_OWN,
        Permissions.BORROW_MANAGE,
        Permissions.GROUP_ACCESS,
    },
    "admin": {
        Permissions.BOOK_CREATE,
        Permissions.BOOK_UPDATE,
        Permissions.BOOK_DELETE,
        Permissions.BORROW_OWN,
        Permissions.BORROW_MANAGE,
        Permissions.GROUP_ACCESS,
        Permissions.ADMIN_DASHBOARD,
        Permissions.ADMIN_USER_MANAGE,
        Permissions.ADMIN_USER_BAN,
        Permissions.ADMIN_CONTENT_MODERATE,
        Permissions.ADMIN_AUDIT_VIEW,
        Permissions.ADMIN_EXPORT,
    },
}


def has_permission(role: str, permission: str) -> bool:
    """Return True if the given role includes the requested permission."""
    return permission in ROLE_PERMISSIONS.get(role, set())


def require_permission(permission: str) -> Callable:
    """FastAPI dependency enforcing that the current user's role grants `permission`."""
    def dependency(profile: Profile = Depends(get_current_profile)) -> Profile:
        if not has_permission(profile.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return profile

    return dependency


def require_roles(*roles: str) -> Callable:
    """FastAPI dependency enforcing that the current user has one of `roles`."""
    def dependency(profile: Profile = Depends(get_current_profile)) -> Profile:
        if profile.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return profile

    return dependency


def ensure_group_permission(
    group: Group,
    user_id: str,
    action: str,
    session: Session,
) -> GroupMember | None:
    """Verify group-level permission ('view', 'owner', 'create', 'update', 'assign')."""
    if group.owner_id == user_id:
        return None

    if action == "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the group owner can perform this action",
        )

    membership = session.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group.id,
            GroupMember.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this group",
        )

    if action == "view":
        return membership
    if action == "create" and not membership.can_create:
        raise HTTPException(status_code=403, detail="You do not have create permission in this group")
    if action == "update" and not membership.can_update:
        raise HTTPException(status_code=403, detail="You do not have update permission in this group")
    if action == "assign" and not membership.can_assign:
        raise HTTPException(status_code=403, detail="You do not have assign permission in this group")

    return membership
