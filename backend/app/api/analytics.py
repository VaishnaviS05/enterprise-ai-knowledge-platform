from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.models.chat import ChatConversation, ChatMessage
from app.models.document import Document
from app.models.user import User


router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview")
def analytics_overview(
    days: int = Query(default=30, ge=7, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    documents_query = db.query(Document)
    if current_user.role != "admin":
        documents_query = documents_query.filter(
            Document.uploaded_by == current_user.id
        )

    status_counts = (
        documents_query.with_entities(
            Document.processing_status,
            func.count(Document.id),
        )
        .group_by(Document.processing_status)
        .all()
    )
    embedding_counts = (
        documents_query.with_entities(
            Document.embedding_status,
            func.count(Document.id),
        )
        .group_by(Document.embedding_status)
        .all()
    )
    daily_uploads = (
        documents_query.with_entities(
            func.date_trunc("day", Document.created_at).label("day"),
            func.count(Document.id),
        )
        .filter(Document.created_at >= since)
        .group_by("day")
        .order_by("day")
        .all()
    )
    chat_query = db.query(ChatMessage).join(
        ChatConversation,
        ChatMessage.conversation_id == ChatConversation.id,
    )
    if current_user.role != "admin":
        chat_query = chat_query.filter(ChatConversation.user_id == current_user.id)
    chat_messages = chat_query.count()
    source_count = (
        db.query(func.coalesce(func.sum(ChatMessage.source_count), 0))
        .join(ChatConversation, ChatMessage.conversation_id == ChatConversation.id)
        .filter(ChatMessage.role == "assistant")
    )
    if current_user.role != "admin":
        source_count = source_count.filter(ChatConversation.user_id == current_user.id)
    source_count = source_count.scalar() or 0
    users_count = (
        db.query(func.count(User.id)).scalar()
        if current_user.role == "admin"
        else None
    )
    status_map = {key: value for key, value in status_counts}
    embedding_map = {key: value for key, value in embedding_counts}
    total_documents = documents_query.count()
    ocr_count = documents_query.filter(Document.ocr_used.is_(True)).count()
    storage_bytes = (
        documents_query.with_entities(func.coalesce(func.sum(Document.file_size), 0))
        .scalar()
        or 0
    )
    return {
        "period_days": days,
        "total_documents": total_documents,
        "total_users": users_count,
        "upload_trend": [
            {"date": day.date().isoformat(), "count": count}
            for day, count in daily_uploads
        ],
        "processing": {
            "by_status": status_map,
            "success_count": status_map.get("completed", 0),
            "failure_count": status_map.get("failed", 0),
        },
        "ocr_documents": ocr_count,
        "embedding": {
            "indexed_count": embedding_map.get("completed", 0),
            "failed_count": embedding_map.get("failed", 0),
            "pending_count": embedding_map.get("pending", 0),
        },
        "chat_messages": chat_messages,
        "storage_bytes": storage_bytes,
        "retrieval_source_count": source_count,
    }
