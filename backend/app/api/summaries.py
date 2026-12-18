import hashlib
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.config.settings import settings
from app.database.session import get_db
from app.models.chat import DocumentSummary
from app.models.document import Document
from app.models.user import User
from app.schemas.ai import SummaryRequest
from app.services.ai_service import generate_summary
from app.services.platform_service import record_audit_event


router = APIRouter(prefix="/documents", tags=["Document summaries"])
MAX_SUMMARY_CHARS = 500_000


@router.post("/{document_id}/summary")
def summarize_document(
    document_id: UUID,
    payload: SummaryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = db.query(Document).filter(Document.id == document_id).first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if current_user.role != "admin" and document.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Document access denied")
    if document.processing_status != "completed":
        raise HTTPException(status_code=409, detail="Document text is not ready")
    content = document.extracted_text or ""
    if len(content) > MAX_SUMMARY_CHARS:
        raise HTTPException(
            status_code=413,
            detail=(
                "This document is too large to summarize in one request. "
                "Maximum supported extracted text is 500,000 characters."
            ),
        )
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    cached = (
        db.query(DocumentSummary)
        .filter(
            DocumentSummary.document_id == document.id,
            DocumentSummary.summary_type == payload.summary_type,
            DocumentSummary.content_hash == content_hash,
            DocumentSummary.model == settings.LLM_MODEL,
        )
        .order_by(DocumentSummary.created_at.desc())
        .first()
    )
    if cached:
        return {
            "summary": cached.summary,
            "summary_type": cached.summary_type,
            "key_points": cached.key_points,
            "sources": cached.sources,
            "cached": True,
            "created_at": cached.created_at,
        }

    result = generate_summary(document.chunks, summary_type=payload.summary_type)
    sources = [
        {
            "chunk_index": chunk.chunk_index,
            "page_number": chunk.page_number,
        }
        for chunk in document.chunks
    ]
    summary = DocumentSummary(
        document_id=document.id,
        summary_type=payload.summary_type,
        content_hash=content_hash,
        model=settings.LLM_MODEL,
        summary=result.summary,
        key_points=result.key_points,
        sources=sources,
    )
    db.add(summary)
    db.commit()
    db.refresh(summary)
    record_audit_event(
        db,
        action="document.summary_generated",
        actor_user_id=current_user.id,
        target_type="document",
        target_id=document.id,
        details={"summary_type": payload.summary_type, "model": settings.LLM_MODEL},
    )
    return {
        "summary": summary.summary,
        "summary_type": summary.summary_type,
        "key_points": summary.key_points,
        "sources": summary.sources,
        "cached": False,
        "created_at": summary.created_at,
    }
