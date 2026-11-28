from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from models import Book, Group, GroupBook, GroupMember, Profile
from rbac import ensure_group_permission
from schemas import (
    GroupBookAssign,
    GroupBookCreate,
    GroupBookRead,
    GroupBookUpdate,
    GroupCreate,
    GroupDetail,
    GroupMemberAdd,
    GroupMemberRead,
    GroupMemberUpdate,
    GroupSummary,
    GroupUpdate,
)


def _build_group_summary(group: Group, user_id: str, session: Session) -> GroupSummary:
    owner = session.get(Profile, group.owner_id)
    member_count = session.scalar(
        select(func.count(GroupMember.id)).where(GroupMember.group_id == group.id)
    ) or 0
    item_count = session.scalar(
        select(func.count(GroupBook.id)).where(GroupBook.group_id == group.id)
    ) or 0
    is_owner = group.owner_id == user_id
    if is_owner:
        perms = {"create": True, "update": True, "assign": True}
    else:
        membership = session.scalar(
            select(GroupMember).where(
                GroupMember.group_id == group.id,
                GroupMember.user_id == user_id,
            )
        )
        perms = {
            "create": bool(membership and membership.can_create),
            "update": bool(membership and membership.can_update),
            "assign": bool(membership and membership.can_assign),
        }
    return GroupSummary(
        id=group.id,
        name=group.name,
        description=group.description,
        owner_id=group.owner_id,
        owner_name=(owner.full_name or owner.email) if owner else None,
        member_count=member_count,
        item_count=item_count,
        is_owner=is_owner,
        my_permissions=perms,
        created_at=group.created_at,
    )


def _build_item_read(item: GroupBook, session: Session) -> GroupBookRead:
    book = session.get(Book, item.book_id)
    creator = session.get(Profile, item.created_by_id)
    assignee = session.get(Profile, item.assigned_to_id) if item.assigned_to_id else None
    return GroupBookRead(
        id=item.id,
        group_id=item.group_id,
        book_id=item.book_id,
        book_title=book.title if book else "Unknown Book",
        book_author=book.author if book else "Unknown Author",
        notes=item.notes,
        status=item.status,
        created_by_id=item.created_by_id,
        created_by_name=(creator.full_name or creator.email) if creator else None,
        assigned_to_id=item.assigned_to_id,
        assigned_to_name=(assignee.full_name or assignee.email) if assignee else None,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def list_my_groups(profile: Profile, session: Session) -> list[GroupSummary]:
    """List groups owned by or shared with the authenticated user."""
    member_group_ids = select(GroupMember.group_id).where(GroupMember.user_id == profile.auth_user_id)
    groups = session.scalars(
        select(Group)
        .where(or_(Group.owner_id == profile.auth_user_id, Group.id.in_(member_group_ids)))
        .order_by(Group.created_at.desc())
    ).all()
    return [_build_group_summary(g, profile.auth_user_id, session) for g in groups]


def create_group(payload: GroupCreate, profile: Profile, session: Session) -> GroupDetail:
    group = Group(
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        owner_id=profile.auth_user_id,
    )
    session.add(group)
    session.commit()
    session.refresh(group)
    return get_group_detail(group.id, profile, session)


def get_group_detail(group_id: int, profile: Profile, session: Session) -> GroupDetail:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "view", session)

    summary = _build_group_summary(group, profile.auth_user_id, session)
    member_rows = session.scalars(
        select(GroupMember).where(GroupMember.group_id == group.id).order_by(GroupMember.joined_at.asc())
    ).all()
    members = []
    for m in member_rows:
        u = session.get(Profile, m.user_id)
        if u:
            members.append(
                GroupMemberRead(
                    id=m.id,
                    user_id=m.user_id,
                    email=u.email,
                    full_name=u.full_name,
                    can_create=m.can_create,
                    can_update=m.can_update,
                    can_assign=m.can_assign,
                    joined_at=m.joined_at,
                )
            )
    item_rows = session.scalars(
        select(GroupBook).where(GroupBook.group_id == group.id).order_by(GroupBook.created_at.desc())
    ).all()
    items = [_build_item_read(item, session) for item in item_rows]
    return GroupDetail(**summary.model_dump(), members=members, items=items)


def update_group(group_id: int, payload: GroupUpdate, profile: Profile, session: Session) -> GroupSummary:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "owner", session)

    group.name = payload.name.strip()
    group.description = payload.description.strip() if payload.description else None
    session.commit()
    session.refresh(group)
    return _build_group_summary(group, profile.auth_user_id, session)


def delete_group(group_id: int, profile: Profile, session: Session) -> None:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "owner", session)
    session.delete(group)
    session.commit()


def add_member(group_id: int, payload: GroupMemberAdd, profile: Profile, session: Session) -> GroupMemberRead:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "owner", session)

    target = session.scalar(select(Profile).where(Profile.email == payload.email.strip().lower()))
    if target is None:
        raise HTTPException(status_code=404, detail="User with this email was not found")
    if target.auth_user_id == group.owner_id:
        raise HTTPException(status_code=400, detail="The group owner already has full permissions")

    existing = session.scalar(
        select(GroupMember).where(GroupMember.group_id == group.id, GroupMember.user_id == target.auth_user_id)
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="User is already a member of this group")

    member = GroupMember(
        group_id=group.id,
        user_id=target.auth_user_id,
        can_create=payload.can_create,
        can_update=payload.can_update,
        can_assign=payload.can_assign,
    )
    session.add(member)
    session.commit()
    session.refresh(member)
    return GroupMemberRead(
        id=member.id,
        user_id=target.auth_user_id,
        email=target.email,
        full_name=target.full_name,
        can_create=member.can_create,
        can_update=member.can_update,
        can_assign=member.can_assign,
        joined_at=member.joined_at,
    )


def update_member_permissions(
    group_id: int,
    user_id: str,
    payload: GroupMemberUpdate,
    profile: Profile,
    session: Session,
) -> GroupMemberRead:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "owner", session)

    member = session.scalar(
        select(GroupMember).where(GroupMember.group_id == group.id, GroupMember.user_id == user_id)
    )
    if member is None:
        raise HTTPException(status_code=404, detail="Group member not found")
    member.can_create = payload.can_create
    member.can_update = payload.can_update
    member.can_assign = payload.can_assign
    session.commit()
    session.refresh(member)
    target = session.get(Profile, user_id)
    return GroupMemberRead(
        id=member.id,
        user_id=member.user_id,
        email=target.email if target else "",
        full_name=target.full_name if target else None,
        can_create=member.can_create,
        can_update=member.can_update,
        can_assign=member.can_assign,
        joined_at=member.joined_at,
    )


def remove_member(group_id: int, user_id: str, profile: Profile, session: Session) -> None:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "owner", session)

    member = session.scalar(
        select(GroupMember).where(GroupMember.group_id == group.id, GroupMember.user_id == user_id)
    )
    if member is None:
        raise HTTPException(status_code=404, detail="Group member not found")
    session.delete(member)
    session.commit()


def add_group_item(
    group_id: int,
    payload: GroupBookCreate,
    profile: Profile,
    session: Session,
) -> GroupBookRead:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "create", session)

    book = session.get(Book, payload.book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")

    if payload.assigned_to_id:
        ensure_group_permission(group, profile.auth_user_id, "assign", session)

    item = GroupBook(
        group_id=group.id,
        book_id=payload.book_id,
        notes=payload.notes.strip() if payload.notes else None,
        status=payload.status,
        created_by_id=profile.auth_user_id,
        assigned_to_id=payload.assigned_to_id,
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return _build_item_read(item, session)


def update_group_item(
    group_id: int,
    item_id: int,
    payload: GroupBookUpdate,
    profile: Profile,
    session: Session,
) -> GroupBookRead:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "update", session)

    item = session.get(GroupBook, item_id)
    if item is None or item.group_id != group.id:
        raise HTTPException(status_code=404, detail="Group item not found")

    if payload.notes is not None:
        item.notes = payload.notes.strip() or None
    if payload.status is not None:
        item.status = payload.status
    session.commit()
    session.refresh(item)
    return _build_item_read(item, session)


def assign_group_item(
    group_id: int,
    item_id: int,
    payload: GroupBookAssign,
    profile: Profile,
    session: Session,
) -> GroupBookRead:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    ensure_group_permission(group, profile.auth_user_id, "assign", session)

    item = session.get(GroupBook, item_id)
    if item is None or item.group_id != group.id:
        raise HTTPException(status_code=404, detail="Group item not found")

    if payload.assigned_to_id:
        is_owner = payload.assigned_to_id == group.owner_id
        is_member = session.scalar(
            select(GroupMember).where(
                GroupMember.group_id == group.id,
                GroupMember.user_id == payload.assigned_to_id,
            )
        )
        if not is_owner and is_member is None:
            raise HTTPException(status_code=400, detail="Assignee must be a member of this group")

    item.assigned_to_id = payload.assigned_to_id
    session.commit()
    session.refresh(item)
    return _build_item_read(item, session)


def delete_group_item(group_id: int, item_id: int, profile: Profile, session: Session) -> None:
    group = session.get(Group, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")
    item = session.get(GroupBook, item_id)
    if item is None or item.group_id != group.id:
        raise HTTPException(status_code=404, detail="Group item not found")

    if group.owner_id != profile.auth_user_id:
        membership = ensure_group_permission(group, profile.auth_user_id, "update", session)
        if item.created_by_id != profile.auth_user_id and not (membership and membership.can_update):
            raise HTTPException(status_code=403, detail="You cannot delete this group item")

    session.delete(item)
    session.commit()
