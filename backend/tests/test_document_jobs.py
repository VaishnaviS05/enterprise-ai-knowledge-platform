import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from app.services.document_jobs import mark_failed_document_job


class FailedDocumentJobTests(unittest.TestCase):
    @patch("app.services.document_jobs.SessionLocal")
    def test_leaves_retryable_jobs_processing(self, session_local):
        job = SimpleNamespace(retries_left=2, args=(str(uuid4()),), id="job-1")

        result = mark_failed_document_job(job, RuntimeError, RuntimeError(), None)

        self.assertTrue(result)
        session_local.assert_not_called()

    @patch("app.services.document_jobs.notify_document_processing")
    @patch("app.services.document_jobs.update_document_processing")
    @patch("app.services.document_jobs.SessionLocal")
    def test_marks_document_failed_after_retries_are_exhausted(
        self,
        session_local,
        update_status,
        notify,
    ):
        document_id = uuid4()
        document = SimpleNamespace(
            id=document_id,
            processing_status="processing",
        )
        db = session_local.return_value
        db.get.return_value = document
        job = SimpleNamespace(
            retries_left=0,
            args=(str(document_id),),
            id="job-2",
        )

        result = mark_failed_document_job(job, RuntimeError, RuntimeError(), None)

        self.assertTrue(result)
        update_status.assert_called_once()
        self.assertEqual(update_status.call_args.kwargs["status"], "failed")
        notify.assert_called_once_with(db, document)
        db.close.assert_called_once()
