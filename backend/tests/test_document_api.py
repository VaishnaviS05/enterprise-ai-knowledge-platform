from io import BytesIO
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import patch

from fastapi import HTTPException, UploadFile

from app.api import documents as document_api
from app.config.settings import settings
from app.services import document_service
from app.services.queue_service import QueueUnavailable


class DocumentApiTests(unittest.TestCase):
    def setUp(self):
        self.owner = SimpleNamespace(id=uuid4(), role="employee")
        self.temp_directory = tempfile.TemporaryDirectory()
        self.document = SimpleNamespace(
            id=uuid4(),
            filename="stored.txt",
            original_filename="policy.txt",
            file_type="txt",
            file_size=0,
            file_path="",
            uploaded_by=self.owner.id,
            created_at=datetime.now(timezone.utc),
            processing_status="processing",
            processing_error=None,
            processed_at=None,
            extracted_text=None,
        )

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_upload_and_read_text_through_api(self):
        def finish_processing(db, document, status, extracted_text=None,
                              processing_error=None):
            document.processing_status = status
            document.extracted_text = extracted_text
            document.processing_error = processing_error
            document.processed_at = datetime.now(timezone.utc)
            return document

        with (
            patch.object(
                document_service,
                "UPLOAD_DIR",
                Path(self.temp_directory.name),
            ),
            patch.object(
                document_service,
                "create_document",
                return_value=self.document,
            ),
            patch.object(
                document_service,
                "update_document_processing",
                side_effect=finish_processing,
            ),
            patch.object(
                document_service,
                "create_document_chunks",
            ),
            patch.object(
                document_api,
                "get_document_by_id",
                return_value=self.document,
            ),
        ):
            upload_response = document_api.upload_document_api(
                file=UploadFile(
                    filename="policy.txt",
                    file=BytesIO(b"Company  policy."),
                ),
                db=None,
                current_user=self.owner,
                category=None,
                department=None,
            )
            text_response = document_api.read_document_text(
                document_id=self.document.id,
                db=None,
                current_user=self.owner,
            )

        self.assertEqual(upload_response["processing_status"], "completed")
        self.assertEqual(text_response["extracted_text"], "Company policy.")

    def test_text_endpoint_restricts_documents_to_owner_or_admin(self):
        self.document.uploaded_by = uuid4()
        with patch.object(
            document_api,
            "get_document_by_id",
            return_value=self.document,
        ):
            with self.assertRaises(HTTPException) as error:
                document_api.read_document_text(
                    document_id=self.document.id,
                    db=None,
                    current_user=self.owner,
                )

        self.assertEqual(error.exception.status_code, 403)

    def test_admin_can_read_another_users_extracted_text(self):
        self.owner.role = "admin"
        self.document.uploaded_by = uuid4()
        self.document.processing_status = "completed"
        self.document.extracted_text = "Company policy."
        with patch.object(
            document_api,
            "get_document_by_id",
            return_value=self.document,
        ):
            response = document_api.read_document_text(
                document_id=self.document.id,
                db=None,
                current_user=self.owner,
            )

        self.assertEqual(response["extracted_text"], "Company policy.")

    def test_queued_upload_returns_processing_status_without_extraction(self):
        self.document.processing_status = "processing"
        with (
            patch.object(settings, "PROCESSING_MODE", "rq"),
            patch.object(
                document_api,
                "upload_document",
                return_value=self.document,
            ) as upload,
            patch.object(
                document_api,
                "enqueue_document_processing",
                return_value="job-123",
            ) as enqueue,
        ):
            response = document_api.upload_document_api(
                file=UploadFile(
                    filename="policy.txt",
                    file=BytesIO(b"Company policy."),
                ),
                db=None,
                current_user=self.owner,
                category=None,
                department=None,
            )

        self.assertEqual(response["processing_status"], "processing")
        self.assertIn("queued", response["message"])
        self.assertTrue(upload.call_args.kwargs["defer_processing"])
        enqueue.assert_called_once_with(self.document.id)

    def test_queue_unavailable_returns_service_unavailable(self):
        self.document.processing_status = "processing"
        with (
            patch.object(settings, "PROCESSING_MODE", "rq"),
            patch.object(document_api, "upload_document", return_value=self.document),
            patch.object(
                document_api,
                "enqueue_document_processing",
                side_effect=QueueUnavailable("Redis is unavailable"),
            ),
            patch.object(document_api, "notify_document_processing"),
            patch.object(document_api, "record_audit_event"),
            patch("app.crud.document.update_document_processing") as update_status,
        ):
            with self.assertRaises(HTTPException) as error:
                document_api.upload_document_api(
                    file=UploadFile(
                        filename="policy.txt",
                        file=BytesIO(b"Company policy."),
                    ),
                    db=object(),
                    current_user=self.owner,
                    category=None,
                    department=None,
                )

        self.assertEqual(error.exception.status_code, 503)
        update_status.assert_called_once()


if __name__ == "__main__":
    unittest.main()
