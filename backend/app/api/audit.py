from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.permissions import require_admin
from app.database.session import get_db
from app.models.audit import AuditLog
from app.models.user import User


router = APIRouter(prefix="/audit-logs", tags=["Audit logs"])


@router.get("/")
def list_audit_logs(
    actor_user_id: UUID | None = None,
    action: str | None = Query(default=None, max_length=100),
    outcome: Literal["success", "failure"] | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    statement = db.query(AuditLog)
    if actor_user_id:
        statement = statement.filter(AuditLog.actor_user_id == actor_user_id)
    if action:
        statement = statement.filter(AuditLog.action == action)
    if outcome:
        statement = statement.filter(AuditLog.outcome == outcome)
    if date_from:
        statement = statement.filter(AuditLog.created_at >= date_from)
    if date_to:
        statement = statement.filter(AuditLog.created_at <= date_to)
    total = statement.count()
    items = (
        statement.order_by(AuditLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": item.id,
                "actor_user_id": item.actor_user_id,
                "action": item.action,
                "target_type": item.target_type,
                "target_id": item.target_id,
                "outcome": item.outcome,
                "details": item.details,
                "created_at": item.created_at,
            }
            for item in items
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
