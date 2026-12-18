from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.jwt_handler import verify_access_token
from app.auth.oauth2 import oauth2_scheme
from app.crud.user import get_user_by_email
from app.database.session import get_db
from app.models.audit import RevokedToken
from app.models.user import User
from app.schemas.token import Token
from app.schemas.user import UserCreate, UserResponse
from app.security import limiter
from app.services.platform_service import record_audit_event
from app.services.auth_service import login_user, register_user

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/hour")
def register(
    request: Request,
    user: UserCreate,
    db: Session = Depends(get_db),
):
    try:
        registered = register_user(db, user)
        record_audit_event(
            db,
            action="auth.register",
            actor_user_id=registered.id,
            target_type="user",
            target_id=registered.id,
        )
        return registered

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e),
        )


@router.post(
    "/login",
    response_model=Token,
)
@limiter.limit("10/minute")
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """
    User Login
    """
    try:
        result = login_user(
            db,
            form_data.username,
            form_data.password,
        )
        user = get_user_by_email(db, form_data.username)
        record_audit_event(
            db,
            action="auth.login",
            actor_user_id=user.id if user else None,
            target_type="user",
            target_id=user.id if user else None,
            details={"method": "password"},
        )
        return result

    except ValueError as e:
        user = get_user_by_email(db, form_data.username)
        record_audit_event(
            db,
            action="auth.login",
            actor_user_id=user.id if user else None,
            target_type="user",
            target_id=user.id if user else None,
            outcome="failure",
            details={"method": "password"},
        )
        raise HTTPException(
            status_code=401,
            detail=str(e),
        )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payload = verify_access_token(token)
    if payload is None or not payload.get("jti") or not payload.get("exp"):
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    if (
        db.query(RevokedToken)
        .filter(RevokedToken.token_id == payload["jti"])
        .first()
        is None
    ):
        db.add(
            RevokedToken(
                token_id=payload["jti"],
                user_id=current_user.id,
                expires_at=datetime.fromtimestamp(payload["exp"], timezone.utc),
            )
        )
        db.commit()
    db.query(RevokedToken).filter(
        RevokedToken.expires_at <= datetime.now(timezone.utc)
    ).delete(synchronize_session=False)
    db.commit()
    record_audit_event(
        db,
        action="auth.logout",
        actor_user_id=current_user.id,
        target_type="user",
        target_id=current_user.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)