# app/api/v1/user_routes.py
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db import session as db_session
from app.services import user_service
from app.schemas.user import UserCreate, UserResponse, UserUpdate, UserListResponse
from app.api import deps
from app.db.models.user import RoleEnum, User as UserModel

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/", response_model=UserListResponse)
def list_users(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(db_session.get_db),
    current_user: UserModel = Depends(deps.require_roles(RoleEnum.admin, RoleEnum.manager)),
):
    """
    List users (admin/manager only).
    Returns paginated users and total count.
    """
    users = user_service.get_users(db, skip=skip, limit=limit)
    total = len(users) if len(users) < limit else None
    return UserListResponse(users=users, total=total or len(users))


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    db: Session = Depends(db_session.get_db),
    current_user: UserModel = Depends(deps.get_current_active_user),
):
    """
    Get a user's details.
    - Admins/managers can get any user.
    - Regular users can only get their own record.
    """
    target = user_service.get_user_by_id(db, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # allow admin/manager or owner
    if current_user.role not in (RoleEnum.admin, RoleEnum.manager) and current_user.id != target.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")

    return target


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    updates: UserUpdate,
    db: Session = Depends(db_session.get_db),
    current_user: UserModel = Depends(deps.get_current_active_user),
):
    """
    Update a user's information.
    - Admins/managers can update any user (including role & is_active).
    - Regular users can update only their own profile (limited fields).
    """
    target = user_service.get_user_by_id(db, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Authorization check
    if current_user.role in (RoleEnum.admin, RoleEnum.manager):
        # admin/manager can update everything
        updated = user_service.update_user(db, target, updates)
        return updated

    # regular user: only allow updating own profile and only selected fields
    if current_user.id != target.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")

    # sanitize updates: prevent role/is_active changes by regular users
    safe_data = updates.dict(exclude_unset=True)
    unsafe_fields = {"role", "is_active"}
    for f in unsafe_fields:
        if f in safe_data:
            safe_data.pop(f)

    # create a UserUpdate model from safe_data for service
    safe_update = UserUpdate(**safe_data)
    updated = user_service.update_user(db, target, safe_update)
    return updated


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Session = Depends(db_session.get_db),
    current_user: UserModel = Depends(deps.require_roles(RoleEnum.admin)),
):
    """
    Permanently delete a user. Admin-only.
    Consider soft-delete in production.
    """
    target = user_service.get_user_by_id(db, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user_service.delete_user(db, target)
    return
