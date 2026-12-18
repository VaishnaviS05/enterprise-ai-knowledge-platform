import unittest
from unittest.mock import patch
from uuid import uuid4

from app.services.queue_service import enqueue_document_processing


class QueueServiceTests(unittest.TestCase):
    @patch("app.services.queue_service.Queue")
    @patch("app.services.queue_service.Redis.from_url")
    def test_enqueues_document_id_with_retry_policy(self, redis_from_url, queue_class):
        document_id = uuid4()
        queue = queue_class.return_value
        queue.enqueue.return_value.id = "job-123"

        job_id = enqueue_document_processing(document_id)

        self.assertEqual(job_id, "job-123")
        redis_from_url.assert_called_once()
        queue.enqueue.assert_called_once()
        args, kwargs = queue.enqueue.call_args
        self.assertEqual(
            args,
            ("app.services.document_jobs.process_document_job", str(document_id)),
        )
        self.assertIn("retry", kwargs)
        queue_class.assert_called_once()
        self.assertEqual(queue_class.call_args.kwargs["default_timeout"], 900)
