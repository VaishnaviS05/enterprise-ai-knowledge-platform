import os
import logging
from uuid import UUID
from urllib.parse import quote

from fastapi import (
    APIRouter,
    Depends,
    Form,
    File,
    UploadFile,
    HTTPException,
)
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.config.settings import settings
from app.database.session import get_db
from app.models.user import User
from app.models.document_chunk import DocumentChunk

from app.services.document_service import (
    upload_document,
    delete_document_service,
)

from app.crud.document import (
    get_all_documents,
    get_document_by_id,
    get_documents_by_user,
)
from app.services.platform_service import create_notification, record_audit_event
from app.services.notification_delivery_service import notify_document_processing
from app.services.queue_service import QueueUnavailable, enqueue_document_processing


router = APIRouter(
    prefix="/documents",
    tags=["Documents"],
)
logger = logging.getLogger(__name__)


# ============================================================
# UPLOAD DOCUMENT
# ============================================================

@router.post("/upload")
def upload_document_api(
    file: UploadFile = File(...),
    category: str | None = Form(default=None, max_length=100),
    department: str | None = Form(default=None, max_length=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a document.
    """

    queued = settings.PROCESSING_MODE == "rq"
    document = upload_document(
        db=db,
        file=file,
        user_id=current_user.id,
        category=category,
        department=department,
        defer_processing=queued,
    )
    if queued:
        try:
            enqueue_document_processing(document.id)
        except QueueUnavailable as error:
            from app.crud.document import update_document_processing

            update_document_processing(
                db,
                document,
                status="failed",
                processing_error=(
                    "Document could not be queued. Check Redis and the worker."
                ),
            )
            notify_document_processing(db, document)
            record_audit_event(
                db,
                action="document.uploaded",
                actor_user_id=current_user.id,
                target_type="document",
                target_id=document.id,
                outcome="failure",
                details={"processing_status": "failed"},
            )
            raise HTTPException(
                status_code=503,
                detail="Document was saved, but processing could not be queued.",
            ) from error

    if db is not None:
        if queued:
            create_notification(
                db,
                user_id=current_user.id,
                document_id=document.id,
                kind="document_processing_queued",
                message=f"{document.original_filename} was queued for processing.",
            )
        else:
            notify_document_processing(db, document)
        record_audit_event(
            db,
            action="document.uploaded",
            actor_user_id=current_user.id,
            target_type="document",
            target_id=document.id,
            details={
                "file_type": document.file_type,
                "processing_status": document.processing_status,
                "embedding_status": document.embedding_status,
            },
        )

    return {
        "message": (
            "Document uploaded and processed successfully"
            if document.processing_status == "completed"
            else (
                "Document uploaded and queued for processing"
                if document.processing_status == "processing"
                else "Document uploaded, but text processing failed"
            )
        ),
        "id": document.id,
        "filename": document.filename,
        "original_filename": document.original_filename,
        "file_type": document.file_type,
        "file_size": document.file_size,
        "uploaded_by": document.uploaded_by,
        "category": getattr(document, "category", None),
        "department": getattr(document, "department", None),
        "ocr_used": getattr(document, "ocr_used", False),
        "created_at": document.created_at,
        "processing_status": document.processing_status,
        "processing_error": document.processing_error,
        "embedding_status": getattr(document, "embedding_status", "pending"),
        "embedding_model": getattr(document, "embedding_model", None),
        "embedding_error": getattr(document, "embedding_error", None),
        "processed_at": document.processed_at,
    }


@router.post("/{document_id}/index")
def reindex_document_api(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = get_document_by_id(db=db, document_id=document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if current_user.role != "admin" and document.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Document access denied")
    if document.processing_status != "completed":
        raise HTTPException(status_code=409, detail="Document text is not ready")
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document.id)
        .order_by(DocumentChunk.chunk_index)
        .all()
    )
    if not chunks:
        raise HTTPException(status_code=409, detail="Document has no chunks to index")
    document.chunks = chunks
    try:
        from app.services.vector_store import index_document_chunks

        count = index_document_chunks(document)
        document.embedding_status = "completed"
        document.embedding_model = settings.EMBEDDING_MODEL
        document.embedding_error = None
        db.commit()
    except HTTPException as error:
        document.embedding_status = "failed"
        document.embedding_model = settings.EMBEDDING_MODEL
        document.embedding_error = "Embedding generation failed."
        db.commit()
        raise error
    except Exception as error:
        logger.exception("Document reindexing failed for %s", document.id)
        document.embedding_status = "failed"
        document.embedding_model = settings.EMBEDDING_MODEL
        document.embedding_error = "Embedding generation failed."
        db.commit()
        raise HTTPException(
            status_code=503,
            detail="Document indexing failed. Check server configuration and logs.",
        ) from error
    record_audit_event(
        db,
        action="document.indexed",
        actor_user_id=current_user.id,
        target_type="document",
        target_id=document.id,
        details={"chunk_count": count, "embedding_model": settings.EMBEDDING_MODEL},
    )
    return {
        "document_id": document.id,
        "embedding_status": document.embedding_status,
        "embedding_model": document.embedding_model,
        "indexed_chunks": count,
    }


# ============================================================
# LIST DOCUMENTS
# ============================================================

@router.get("/")
def read_all_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Get documents based on user role.

    Admin:
        Returns all documents.

    Employee:
        Returns only documents uploaded by the current user.
    """

    # Admin can see all documents
    if current_user.role == "admin":
        documents = get_all_documents(db)

    # Employee can see only their own documents
    else:
        documents = get_documents_by_user(
            db=db,
            user_id=current_user.id,
        )

    return [
        {
            "id": document.id,
            "filename": document.filename,
            "original_filename": document.original_filename,
            "file_type": document.file_type,
            "file_size": document.file_size,
            "uploaded_by": document.uploaded_by,
            "category": getattr(document, "category", None),
            "department": getattr(document, "department", None),
            "ocr_used": getattr(document, "ocr_used", False),
            "created_at": document.created_at,
            "processing_status": document.processing_status,
            "processing_error": document.processing_error,
            "embedding_status": getattr(document, "embedding_status", "pending"),
            "embedding_model": getattr(document, "embedding_model", None),
            "embedding_error": getattr(document, "embedding_error", None),
            "processed_at": document.processed_at,
        }
        for document in documents
    ]


@router.get("/{document_id}/text")
def read_document_text(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return extracted text to the uploader or an administrator."""
    document = get_document_by_id(db=db, document_id=document_id)
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    if (
        current_user.role != "admin"
        and document.uploaded_by != current_user.id
    ):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this document",
        )
    if document.processing_status != "completed":
        raise HTTPException(
            status_code=409,
            detail=f"Document processing status is {document.processing_status}",
        )
    return {
        "document_id": document.id,
        "processing_status": document.processing_status,
        "extracted_text": document.extracted_text,
    }


@router.get("/{document_id}")
def read_document(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = get_document_by_id(db=db, document_id=document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    if current_user.role != "admin" and document.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Document access denied")
    return {
        "id": document.id,
        "filename": document.filename,
        "original_filename": document.original_filename,
        "file_type": document.file_type,
        "file_size": document.file_size,
        "uploaded_by": document.uploaded_by,
        "category": document.category,
        "department": document.department,
        "ocr_used": document.ocr_used,
        "created_at": document.created_at,
        "processing_status": document.processing_status,
        "processing_error": document.processing_error,
        "embedding_status": document.embedding_status,
        "embedding_model": document.embedding_model,
        "embedding_error": document.embedding_error,
        "processed_at": document.processed_at,
    }


# ============================================================
# DOWNLOAD DOCUMENT
# ============================================================

@router.get("/{document_id}/download")
def download_document(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Download a document.

    Admin can download any document.
    Employee can download only their own document.
    """

    # 1. Find document
    document = get_document_by_id(
        db=db,
        document_id=document_id,
    )

    # 2. Check whether document exists
    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    # 3. Permission check
    if (
        current_user.role != "admin"
        and document.uploaded_by != current_user.id
    ):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to download this document",
        )

    # 4. Check physical file
    if document.file_path.startswith("s3://"):
        try:
            from app.services.storage_service import open_stored_file

            body, content_length = open_stored_file(document.file_path)
        except Exception as error:
            logger.exception("Failed to read stored document %s", document.id)
            raise HTTPException(
                status_code=502,
                detail="Stored document is temporarily unavailable.",
            ) from error

        def stream_file():
            try:
                while chunk := body.read(64 * 1024):
                    yield chunk
            finally:
                body.close()

        headers = {
            "Content-Disposition": (
                "attachment; filename*=UTF-8''"
                f"{quote(document.original_filename)}"
            )
        }
        if content_length is not None:
            headers["Content-Length"] = str(content_length)
        return StreamingResponse(
            stream_file(),
            media_type="application/octet-stream",
            headers=headers,
        )
    if not os.path.exists(document.file_path):
        raise HTTPException(status_code=404, detail="File not found on server")

    # 5. Return file
    return FileResponse(
        path=document.file_path,
        filename=document.original_filename,
        media_type="application/octet-stream",
    )


# ============================================================
# DELETE DOCUMENT
# ============================================================

@router.delete("/{document_id}")
def delete_document_api(
    document_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Delete a document.

    Admin can delete any document.
    Employee can delete only their own document.
    """

    # 1. Find document
    document = get_document_by_id(
        db=db,
        document_id=document_id,
    )

    # 2. Check whether document exists
    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    # 3. Permission check
    if (
        current_user.role != "admin"
        and document.uploaded_by != current_user.id
    ):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to delete this document",
        )

    owner_id = document.uploaded_by
    original_filename = document.original_filename

    # 4. Delete document using service
    delete_document_service(
        db=db,
        document=document,
    )
    if db is not None:
        create_notification(
            db,
            user_id=owner_id,
            kind="document_deleted",
            message=f"{original_filename} was deleted.",
        )
        record_audit_event(
            db,
            action="document.deleted",
            actor_user_id=current_user.id,
            target_type="document",
            target_id=document_id,
        )

    return {
        "message": "Document deleted successfully",
        "document_id": document_id,
    }