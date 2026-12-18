import logging
import smtplib

from sqlalchemy.orm import Session

from app.models.document import Document
from app.services.email_service import send_document_processing_email
from app.services.platform_service import create_notification


logger = logging.getLogger(__name__)


def notify_document_processing(db: Session, document: Document) -> None:
    successful = document.processing_status == "completed"
    create_notification(
        db,
        user_id=document.uploaded_by,
        document_id=document.id,
        kind=(
            "document_processing_completed"
            if successful
            else "document_processing_failed"
        ),
        message=(
            f"{document.original_filename} is ready."
            if successful
            else f"Processing failed for {document.original_filename}."
        ),
    )
    if successful and document.embedding_status == "failed":
        create_notification(
            db,
            user_id=document.uploaded_by,
            document_id=document.id,
            kind="document_indexing_failed",
            message=f"Search indexing failed for {document.original_filename}.",
        )
    try:
        send_document_processing_email(
            recipient=document.uploader.email,
            filename=document.original_filename,
            successful=successful,
        )
    except (OSError, smtplib.SMTPException):
        logger.exception(
            "Email notification delivery failed for document %s",
            document.id,
        )
