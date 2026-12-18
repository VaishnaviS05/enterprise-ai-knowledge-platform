from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.audit import AuditLog, Notification


def record_audit_event(
    db: Session,
    *,
    action: str,
    actor_user_id: UUID | None = None,
    target_type: str | None = None,
    target_id: str | UUID | None = None,
    outcome: str = "success",
    details: dict[str, Any] | None = None,
) -> AuditLog:
    event = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        outcome=outcome,
        details=details or {},
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def create_notification(
    db: Session,
    *,
    user_id: UUID,
    kind: str,
    message: str,
    document_id: UUID | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        document_id=document_id,
        kind=kind,
        message=message[:500],
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification
