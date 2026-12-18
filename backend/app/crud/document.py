from datetime import date, datetime, time, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.services.text_chunking_service import DocumentTextChunk


def create_document(
    db: Session,
    filename: str,
    original_filename: str,
    file_type: str,
    file_size: int,
    file_path: str,
    uploaded_by: UUID,
    processing_status: str = "pending",
    category: str | None = None,
    department: str | None = None,
):
    """
    Create a new document record.
    """

    document = Document(
        filename=filename,
        original_filename=original_filename,
        file_type=file_type,
        file_size=file_size,
        file_path=file_path,
        uploaded_by=uploaded_by,
        processing_status=processing_status,
        category=category,
        department=department,
    )

    db.add(document)
    db.commit()
    db.refresh(document)

    return document


def update_document_processing(
    db: Session,
    document: Document,
    status: str,
    extracted_text: Optional[str] = None,
    processing_error: Optional[str] = None,
):
    """Persist the result of the document extraction pipeline."""
    document.processing_status = status
    document.extracted_text = extracted_text
    document.processing_error = processing_error
    document.processed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(document)
    return document


def create_document_chunks(
    db: Session,
    document: Document,
    chunks: list[DocumentTextChunk],
) -> list[DocumentChunk]:
    """Stage ordered chunks for the document processing transaction."""
    rows = [
        DocumentChunk(
            document_id=document.id,
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            section_heading=chunk.section_heading,
            content_type=chunk.content_type,
            start_char=chunk.start_char,
            end_char=chunk.end_char,
            text=chunk.text,
        )
        for chunk in chunks
    ]
    db.add_all(rows)
    return rows


def get_document_by_id(
    db: Session,
    document_id: UUID,
):
    """
    Get a document by its ID.
    """

    return (
        db.query(Document)
        .filter(Document.id == document_id)
        .first()
    )


def get_all_documents(
    db: Session,
):
    """
    Get all documents.
    """

    return (
        db.query(Document)
        .order_by(Document.created_at.desc())
        .all()
    )


def get_documents_by_user(
    db: Session,
    user_id: UUID,
):
    """
    Get all documents uploaded by a specific user.
    """

    return (
        db.query(Document)
        .filter(Document.uploaded_by == user_id)
        .order_by(Document.created_at.desc())
        .all()
    )


def search_documents(
    db: Session,
    *,
    user_id: UUID,
    is_admin: bool,
    query: str | None,
    file_type: str | None,
    date_from: date | None,
    date_to: date | None,
    requested_user_id: UUID | None,
    category: str | None,
    department: str | None,
    sort_by: str,
    descending: bool,
    offset: int,
    limit: int,
) -> tuple[list[Document], int]:
    statement = db.query(Document)
    if not is_admin:
        statement = statement.filter(Document.uploaded_by == user_id)
    elif requested_user_id:
        statement = statement.filter(Document.uploaded_by == requested_user_id)

    if query:
        statement = statement.filter(
            func.to_tsvector(
                "simple",
                func.concat(
                    func.coalesce(Document.original_filename, ""),
                    " ",
                    func.coalesce(Document.extracted_text, ""),
                ),
            ).op("@@")(func.plainto_tsquery("simple", query))
        )
    if file_type:
        statement = statement.filter(Document.file_type == file_type.lower())
    if date_from:
        statement = statement.filter(
            Document.created_at >= datetime.combine(date_from, datetime.min.time())
        )
    if date_to:
        statement = statement.filter(
            Document.created_at < datetime.combine(date_to + timedelta(days=1), time.min)
        )
    if category:
        statement = statement.filter(Document.category == category)
    if department:
        statement = statement.filter(Document.department == department)

    total = statement.with_entities(func.count(Document.id)).scalar() or 0
    sort_column = {
        "name": Document.original_filename,
        "type": Document.file_type,
        "size": Document.file_size,
        "created_at": Document.created_at,
    }[sort_by]
    sort_column = sort_column.desc() if descending else sort_column.asc()
    documents = (
        statement.order_by(sort_column, Document.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return documents, total


def delete_document(
    db: Session,
    document: Document,
):
    """
    Delete a document from the database.
    """

    db.delete(document)
    db.commit()

    return True