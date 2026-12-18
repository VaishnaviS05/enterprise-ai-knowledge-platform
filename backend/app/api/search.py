from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.crud.document import search_documents
from app.database.session import get_db
from app.models.user import User


router = APIRouter(prefix="/documents", tags=["Document search"])


@router.get("/search")
def search_document_api(
    q: str | None = Query(default=None, max_length=200),
    file_type: Literal["pdf", "docx", "txt", "xlsx", "csv"] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    user_id: UUID | None = None,
    category: str | None = Query(default=None, max_length=100),
    department: str | None = Query(default=None, max_length=100),
    sort_by: Literal["name", "type", "size", "created_at"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail="date_from must be on or before date_to",
        )
    if user_id and current_user.role != "admin" and user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Cannot filter by another user's documents")

    items, total = search_documents(
        db,
        user_id=current_user.id,
        is_admin=current_user.role == "admin",
        query=q.strip() if q and q.strip() else None,
        file_type=file_type,
        date_from=date_from,
        date_to=date_to,
        requested_user_id=user_id,
        category=category,
        department=department,
        sort_by=sort_by,
        descending=order == "desc",
        offset=(page - 1) * page_size,
        limit=page_size,
    )
    return {
        "items": [
            {
                "id": item.id,
                "filename": item.filename,
                "original_filename": item.original_filename,
                "file_type": item.file_type,
                "file_size": item.file_size,
                "uploaded_by": item.uploaded_by,
                "category": item.category,
                "department": item.department,
                "created_at": item.created_at,
                "processing_status": item.processing_status,
                "processing_error": item.processing_error,
                "embedding_status": item.embedding_status,
                "ocr_used": item.ocr_used,
            }
            for item in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
