import logging
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.crud.document import (
    create_document,
    create_document_chunks,
    delete_document,
    update_document_processing,
)
from app.config.settings import settings
from app.models.document import Document
from app.services.extraction_service import (
    ExtractedPage,
    extract_document_pages,
)
from app.services.file_validation_service import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE,
    validate_file,
)
from app.services.text_chunking_service import chunk_document_pages
from app.services.text_cleaning_service import clean_extracted_text
from app.services.storage_service import delete_stored_file, store_uploaded_file


UPLOAD_DIR = Path(settings.UPLOAD_DIRECTORY)
logger = logging.getLogger(__name__)


def upload_document(
    db: Session,
    file: UploadFile,
    user_id: UUID,
    category: str | None = None,
    department: str | None = None,
    *,
    defer_processing: bool = False,
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="File name is required")

    original_filename = Path(file.filename).name
    if len(original_filename) > 255:
        raise HTTPException(
            status_code=400,
            detail="File name must be 255 characters or fewer",
        )
    extension = Path(original_filename).suffix.lower()
    category = category.strip()[:100] if category and category.strip() else None
    department = department.strip()[:100] if department and department.strip() else None

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Allowed types: PDF, DOCX, TXT, XLSX, CSV",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    unique_filename = f"{uuid4()}{extension}"
    file_path = UPLOAD_DIR / unique_filename

    try:
        bytes_written = 0
        with file_path.open("wb") as buffer:
            while chunk := file.file.read(1024 * 1024):
                bytes_written += len(chunk)
                if bytes_written > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="File size exceeds 10 MB limit",
                    )
                buffer.write(chunk)
    except HTTPException:
        file_path.unlink(missing_ok=True)
        raise
    except OSError as error:
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to save uploaded file",
        ) from error

    try:
        file_size = file_path.stat().st_size
    except OSError as error:
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to inspect uploaded file",
        ) from error
    try:
        validate_file(str(file_path), original_filename)
    except (FileNotFoundError, ValueError) as error:
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(error)) from error

    try:
        stored_path = store_uploaded_file(file_path, unique_filename)
    except Exception as error:
        logger.exception("Document storage failed for %s", original_filename)
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=503,
            detail="Document storage is unavailable.",
        ) from error

    try:
        document = create_document(
            db=db,
            filename=unique_filename,
            original_filename=original_filename,
            file_type=extension.lstrip("."),
            file_size=file_size,
            file_path=stored_path,
            uploaded_by=user_id,
            processing_status="processing",
            category=category,
            department=department,
        )
    except Exception:
        if stored_path.startswith("s3://"):
            try:
                delete_stored_file(stored_path)
            except Exception:
                logger.exception("Failed to clean up incomplete object upload")
        file_path.unlink(missing_ok=True)
        raise

    if defer_processing:
        if stored_path.startswith("s3://"):
            file_path.unlink(missing_ok=True)
        return document

    try:
        return process_document_file(
            db=db,
            document=document,
            file_path=file_path,
        )
    finally:
        if stored_path.startswith("s3://"):
            file_path.unlink(missing_ok=True)


def process_document_file(
    db: Session,
    document: Document,
    file_path: Path,
) -> Document:
    try:
        pages = [
            ExtractedPage(
                page_number=page.page_number,
                text=clean_extracted_text(page.text),
                ocr_used=page.ocr_used,
            )
            for page in extract_document_pages(
                str(file_path),
                document.original_filename,
            )
        ]
        extracted_text = clean_extracted_text(
            "\n\n".join(page.text for page in pages if page.text)
        )
        document.ocr_used = any(page.ocr_used for page in pages)
        if not extracted_text:
            raise ValueError("No readable text was found in the document.")
    except Exception:
        logger.exception("Document text extraction failed for %s", document.id)
        update_document_processing(
            db=db,
            document=document,
            status="failed",
            processing_error=(
                "Text extraction failed. Check the server logs for details."
            ),
        )
    else:
        try:
            chunks = chunk_document_pages(pages)
        except Exception:
            logger.exception("Document text chunking failed for %s", document.id)
            update_document_processing(
                db=db,
                document=document,
                status="failed",
                processing_error=(
                    "Text chunking failed. Check the server logs for details."
                ),
            )
        else:
            create_document_chunks(db=db, document=document, chunks=chunks)
            update_document_processing(
                db=db,
                document=document,
                status="completed",
                extracted_text=extracted_text,
            )
            if settings.AI_ENABLED:
                try:
                    from app.services.vector_store import index_document_chunks

                    index_document_chunks(document)
                    document.embedding_status = "completed"
                    document.embedding_model = settings.EMBEDDING_MODEL
                    document.embedding_error = None
                except Exception:
                    logger.exception(
                        "Document embedding failed for %s",
                        document.id,
                    )
                    document.embedding_status = "failed"
                    document.embedding_model = settings.EMBEDDING_MODEL
                    document.embedding_error = (
                        "Embedding generation failed. Check server configuration "
                        "and logs."
                    )
                db.commit()
                db.refresh(document)

    return document


def delete_document_service(
    db: Session,
    document: Document,
):
    """
    Delete a document from both the filesystem and database.
    """

    # 1. Remove vectors while the document and its chunk identifiers still exist.
    if document.embedding_status == "completed":
        from app.models.document_chunk import DocumentChunk

        chunk_ids = [
            row[0]
            for row in db.query(DocumentChunk.id)
            .filter(DocumentChunk.document_id == document.id)
            .all()
        ]
        from app.services.vector_store import delete_document_vectors

        delete_document_vectors(
            chunk_ids,
            embedding_model=document.embedding_model,
        )

    # 2. Delete physical file
    try:
        delete_stored_file(document.file_path)
    except Exception as error:
        logger.exception("Failed to delete stored document %s", document.id)
        raise HTTPException(
            status_code=500,
            detail="Failed to delete the stored document.",
        ) from error

    # 3. Delete database record
    delete_document(
        db=db,
        document=document,
    )

    return True