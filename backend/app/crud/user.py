from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate


def get_user_by_email(db: Session, email: str):
    """
    Get a user by email.
    """
    return (
        db.query(User)
        .filter(User.email == email)
        .first()
    )


def get_user_by_id(db: Session, user_id):
    """
    Get a user by ID.
    """
    return (
        db.query(User)
        .filter(User.id == user_id)
        .first()
    )


def get_all_users(db: Session):
    """
    Return all users.
    """
    return db.query(User).all()


def create_user(
    db: Session,
    user: UserCreate,
    hashed_password: str,
):
    """
    Create a new user.
    """

    db_user = User(
        full_name=user.full_name,
        email=user.email,
        hashed_password=hashed_password,
        role="employee",
        is_active=True,
    )

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return db_user


def update_user(
    db: Session,
    db_user: User,
    user: UserUpdate,
):
    """
    Update user information.
    """

    db_user.full_name = user.full_name
    db_user.email = user.email

    db.commit()
    db.refresh(db_user)

    return db_user


def delete_user(db: Session, user_id):
    """
    Delete a user by ID.
    """

    user = get_user_by_id(db, user_id)

    if user is None:
        return None

    db.delete(user)
    db.commit()

    return user


def update_user_role(
    db: Session,
    user: User,
    role: str,
):
    """
    Update the role of a user.
    """

    user.role = role

    db.commit()
    db.refresh(user)

    return user


def update_user_status(
    db: Session,
    user: User,
    is_active: bool,
):
    """
    Activate or deactivate a user.
    """

    user.is_active = is_active

    db.commit()
    db.refresh(user)

    return user