from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import require_admin
from app.database.session import get_db
from app.models.user import User
from app.crud.user import get_all_users
from app.schemas.user import (
    UserResponse,
    UserUpdate,
    UserRoleUpdate,
    UserStatusUpdate,
)
from app.services.user_service import (
    get_user,
    update_user_service,
    remove_user,
    change_user_role,
    change_user_status,
)
from app.services.platform_service import record_audit_event

router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


@router.get(
    "/me",
    response_model=UserResponse,
)
def read_current_user(
    current_user: User = Depends(get_current_user),
):
    """
    Get the currently logged-in user.
    """
    return current_user


@router.get(
    "/",
    response_model=list[UserResponse],
)
def read_all_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    Admin only - Get all users.
    """
    return get_all_users(db)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
)
def read_user(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    Admin only - Get a user by ID.
    """
    return get_user(db, user_id)


@router.put(
    "/{user_id}",
    response_model=UserResponse,
)
def update_user(
    user_id: UUID,
    user: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    Admin only - Update a user.
    """
    updated = update_user_service(
        db,
        user_id,
        user,
    )
    record_audit_event(
        db,
        action="user.updated",
        actor_user_id=current_user.id,
        target_type="user",
        target_id=user_id,
        details={"fields": ["full_name", "email"]},
    )
    return updated


@router.delete(
    "/{user_id}",
)
def delete_user_api(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    Admin only - Delete a user.
    """
    if user_id == current_user.id:
        raise HTTPException(status_code=409, detail="Administrators cannot delete themselves")
    result = remove_user(db, user_id)
    record_audit_event(
        db,
        action="user.deleted",
        actor_user_id=current_user.id,
        target_type="user",
        target_id=user_id,
    )
    return result


@router.patch(
    "/{user_id}/role",
    response_model=UserResponse,
)
def update_role(
    user_id: UUID,
    role_data: UserRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    Admin only - Change a user's role.
    """
    updated = change_user_role(
        db,
        user_id,
        role_data.role,
    )
    record_audit_event(
        db,
        action="user.role_changed",
        actor_user_id=current_user.id,
        target_type="user",
        target_id=user_id,
        details={"role": role_data.role},
    )
    return updated


@router.patch(
    "/{user_id}/status",
    response_model=UserResponse,
)
def update_status(
    user_id: UUID,
    status: UserStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """
    Admin only - Activate or deactivate a user.
    """
    updated = change_user_status(
        db=db,
        user_id=user_id,
        is_active=status.is_active,
    )
    record_audit_event(
        db,
        action="user.status_changed",
        actor_user_id=current_user.id,
        target_type="user",
        target_id=user_id,
        details={"is_active": status.is_active},
    )
    return updated