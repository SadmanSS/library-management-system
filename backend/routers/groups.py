from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from database import get_session
from models import Profile
from rbac import Permissions, require_permission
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
from services import group_service

router = APIRouter(prefix="/api/groups", tags=["groups"])


@router.get("", response_model=list[GroupSummary])
def list_groups(
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.list_my_groups(profile, session)


@router.post("", response_model=GroupDetail, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: GroupCreate,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.create_group(payload, profile, session)


@router.get("/{group_id}", response_model=GroupDetail)
def get_group(
    group_id: int,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.get_group_detail(group_id, profile, session)


@router.patch("/{group_id}", response_model=GroupSummary)
def update_group(
    group_id: int,
    payload: GroupUpdate,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.update_group(group_id, payload, profile, session)


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_group(
    group_id: int,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    group_service.delete_group(group_id, profile, session)


@router.post("/{group_id}/members", response_model=GroupMemberRead, status_code=status.HTTP_201_CREATED)
def add_member(
    group_id: int,
    payload: GroupMemberAdd,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.add_member(group_id, payload, profile, session)


@router.patch("/{group_id}/members/{user_id}", response_model=GroupMemberRead)
def update_member(
    group_id: int,
    user_id: str,
    payload: GroupMemberUpdate,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.update_member_permissions(group_id, user_id, payload, profile, session)


@router.delete("/{group_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    group_id: int,
    user_id: str,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    group_service.remove_member(group_id, user_id, profile, session)


@router.post("/{group_id}/items", response_model=GroupBookRead, status_code=status.HTTP_201_CREATED)
def add_item(
    group_id: int,
    payload: GroupBookCreate,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.add_group_item(group_id, payload, profile, session)


@router.patch("/{group_id}/items/{item_id}", response_model=GroupBookRead)
def update_item(
    group_id: int,
    item_id: int,
    payload: GroupBookUpdate,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.update_group_item(group_id, item_id, payload, profile, session)


@router.patch("/{group_id}/items/{item_id}/assign", response_model=GroupBookRead)
def assign_item(
    group_id: int,
    item_id: int,
    payload: GroupBookAssign,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    return group_service.assign_group_item(group_id, item_id, payload, profile, session)


@router.delete("/{group_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(
    group_id: int,
    item_id: int,
    session: Session = Depends(get_session),
    profile: Profile = Depends(require_permission(Permissions.GROUP_ACCESS)),
):
    group_service.delete_group_item(group_id, item_id, profile, session)
