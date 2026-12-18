from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.jwt_handler import verify_access_token
from app.auth.oauth2 import oauth2_scheme
from app.crud.user import get_user_by_email
from app.database.session import get_db
from app.models.audit import RevokedToken
from app.models.user import User


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Get currently authenticated user.
    """

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = verify_access_token(token)
    if payload is None:
        raise credentials_exception
    email = payload.get("sub")

    if not isinstance(email, str):
        raise credentials_exception
    token_id = payload.get("jti")
    if not token_id:
        raise credentials_exception

    if db is not None and db.query(RevokedToken).filter(
        RevokedToken.token_id == token_id
    ).first():
        raise credentials_exception

    user = get_user_by_email(db, email)

    if user is None or not user.is_active:
        raise credentials_exception

    return user