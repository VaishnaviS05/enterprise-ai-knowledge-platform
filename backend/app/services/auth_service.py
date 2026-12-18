from sqlalchemy.orm import Session

from app.auth.jwt_handler import create_access_token
from app.auth.password import hash_password, verify_password
from app.crud.user import create_user, get_user_by_email
from app.schemas.user import UserCreate


def register_user(db: Session, user: UserCreate):
    """
    Register a new user.
    """

    # Check if email already exists
    existing_user = get_user_by_email(db, user.email)

    if existing_user:
        raise ValueError("Email already registered.")

    # Hash password
    hashed_pw = hash_password(user.password)

    # Save user
    new_user = create_user(
        db=db,
        user=user,
        hashed_password=hashed_pw,
    )

    return new_user


def login_user(
    db: Session,
    email: str,
    password: str,
):
    """
    Login a user.
    """

    user = get_user_by_email(
        db,
        email,
    )

    if user is None:
        raise ValueError("Invalid email or password.")

    password_is_valid = verify_password(password, user.hashed_password)
    if not user.is_active or not password_is_valid:
        raise ValueError("Invalid email or password.")

    token = create_access_token(
        {
            "sub": user.email
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
    }