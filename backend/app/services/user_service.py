from fastapi import HTTPException

from app.crud.user import (
    get_user_by_id,
    update_user,
    delete_user,
    update_user_role,
    update_user_status,
)
from app.crud.document import get_documents_by_user
from app.schemas.user import UserUpdate
from app.services.document_service import delete_document_service


def get_user(db, user_id):
    """
    Get a single user by ID.
    """

    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return user


def update_user_service(
    db,
    user_id,
    user_data: UserUpdate,
):
    """
    Update an existing user.
    """

    db_user = get_user_by_id(db, user_id)

    if db_user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return update_user(
        db,
        db_user,
        user_data,
    )


def remove_user(db, user_id):
    """
    Delete a user by ID.
    """

    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    for document in get_documents_by_user(db, user_id):
        delete_document_service(db, document)

    delete_user(db, user_id)
    return {
        "message": "User deleted successfully"
    }


def change_user_role(
    db,
    user_id,
    role,
):
    """
    Change a user's role.
    """

    user = get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return update_user_role(
        db,
        user,
        role,
    )


def change_user_status(
    db,
    user_id,
    is_active: bool,
):
    """
    Activate or deactivate a user.
    """

    user = get_user(db, user_id)

    return update_user_status(
        db=db,
        user=user,
        is_active=is_active,
    )