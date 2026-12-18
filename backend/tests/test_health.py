import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.config.settings import settings
from app.main import readiness


class ReadinessTests(unittest.TestCase):
    @patch("app.main.engine.connect")
    @patch("app.main.Redis.from_url")
    def test_checks_redis_when_rq_processing_is_enabled(
        self,
        redis_from_url,
        engine_connect,
    ):
        with patch.object(settings, "PROCESSING_MODE", "rq"):
            result = readiness()

        engine_connect.assert_called_once()
        redis_from_url.return_value.ping.assert_called_once()
        self.assertEqual(
            result,
            {"status": "ready", "database": "ok", "queue": "ok"},
        )

    @patch("app.main.engine.connect")
    @patch("app.main.Redis.from_url")
    def test_reports_unavailable_queue_as_service_unavailable(
        self,
        redis_from_url,
        _engine_connect,
    ):
        from redis.exceptions import ConnectionError

        redis_from_url.return_value.ping.side_effect = ConnectionError("offline")
        with (
            patch.object(settings, "PROCESSING_MODE", "rq"),
            self.assertRaises(HTTPException) as error,
        ):
            readiness()

        self.assertEqual(error.exception.status_code, 503)
