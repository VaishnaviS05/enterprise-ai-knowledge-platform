import logging
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from uuid import UUID

from app.config.settings import settings
from app.database.session import SessionLocal
from app.models.document import Document
from app.services.document_service import process_document_file
from app.services.notification_delivery_service import notify_document_processing
from app.services.storage_service import open_stored_file
from app.crud.document import update_document_processing


logger = logging.getLogger(__name__)


@contextmanager
def _local_document_file(document: Document) -> Iterator[Path]:
    if not document.file_path.startswith("s3://"):
        path = Path(document.file_path)
        if not path.is_file():
            raise FileNotFoundError("Uploaded document file is missing.")
        yield path
        return

    body, _ = open_stored_file(document.file_path)
    try:
        with tempfile.TemporaryDirectory(prefix="knowledge-document-") as directory:
            path = Path(directory) / document.filename
            with path.open("wb") as target:
                while chunk := body.read(64 * 1024):
                    target.write(chunk)
            yield path
    finally:
        body.close()


def process_document_job(document_id: str) -> None:
    db = SessionLocal()
    try:
        document = db.get(Document, UUID(document_id))
        if document is None or document.processing_status != "processing":
            return

        with _local_document_file(document) as file_path:
            process_document_file(db, document, file_path)
        db.refresh(document)
        notify_document_processing(db, document)
    except Exception:
        db.rollback()
        logger.exception("Queued document processing failed for %s", document_id)
        raise
    finally:
        db.close()


def mark_failed_document_job(job, exc_type, exc_value, traceback) -> bool:
    if job.retries_left is not None and job.retries_left > 0:
        return True
    if not job.args or not isinstance(job.args[0], str):
        return True

    db = SessionLocal()
    try:
        document = db.get(Document, UUID(job.args[0]))
        if document is None or document.processing_status != "processing":
            return True
        update_document_processing(
            db,
            document,
            status="failed",
            processing_error=(
                "Document processing failed after retries. "
                "Check the worker logs for details."
            ),
        )
        notify_document_processing(db, document)
    except Exception:
        db.rollback()
        logger.exception("Could not save terminal failure for RQ job %s", job.id)
    finally:
        db.close()
    return True
