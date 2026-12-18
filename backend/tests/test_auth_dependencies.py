from datetime import timedelta
import unittest

from fastapi import HTTPException

from app.auth.dependencies import get_current_user
from app.auth.jwt_handler import create_access_token
from app.auth.oauth2 import oauth2_scheme
from starlette.requests import Request
from types import SimpleNamespace
from unittest.mock import patch


class CurrentUserDependencyTests(unittest.TestCase):
    def test_invalid_token_returns_unauthorized(self):
        with self.assertRaises(HTTPException) as error:
            get_current_user(token="invalid-token", db=None)

        self.assertEqual(error.exception.status_code, 401)

    def test_token_without_subject_returns_unauthorized(self):
        token = create_access_token({"role": "admin"})

        with self.assertRaises(HTTPException) as error:
            get_current_user(token=token, db=None)

        self.assertEqual(error.exception.status_code, 401)

    def test_expired_token_returns_unauthorized(self):
        token = create_access_token(
            {"sub": "expired@example.com"},
            expires_delta=timedelta(seconds=-1),
        )

        with self.assertRaises(HTTPException) as error:
            get_current_user(token=token, db=None)

        self.assertEqual(error.exception.status_code, 401)

    def test_deleted_user_token_returns_unauthorized(self):
        token = create_access_token({"sub": "deleted@example.com"})
        with patch(
            "app.auth.dependencies.get_user_by_email",
            return_value=None,
        ):
            with self.assertRaises(HTTPException) as error:
                get_current_user(token=token, db=None)

        self.assertEqual(error.exception.status_code, 401)

    def test_deactivated_user_token_returns_unauthorized(self):
        token = create_access_token({"sub": "inactive@example.com"})
        inactive_user = SimpleNamespace(is_active=False)
        with patch(
            "app.auth.dependencies.get_user_by_email",
            return_value=inactive_user,
        ):
            with self.assertRaises(HTTPException) as error:
                get_current_user(token=token, db=None)

        self.assertEqual(error.exception.status_code, 401)


class MissingBearerTokenTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_bearer_token_returns_unauthorized(self):
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/documents/",
            "raw_path": b"/documents/",
            "query_string": b"",
            "headers": [],
            "server": ("testserver", 80),
            "client": ("127.0.0.1", 12345),
        }

        with self.assertRaises(HTTPException) as error:
            await oauth2_scheme(Request(scope))

        self.assertEqual(error.exception.status_code, 401)

if __name__ == "__main__":
    unittest.main()
