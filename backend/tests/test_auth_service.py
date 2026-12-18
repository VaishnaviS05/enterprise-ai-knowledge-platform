import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.auth.password import hash_password, verify_password
from app.schemas.user import UserCreate
from app.services.auth_service import login_user


class PasswordHashTests(unittest.TestCase):
    def test_password_hash_verifies_only_the_original_password(self):
        digest = hash_password("CorrectHorseBattery123!")

        self.assertTrue(verify_password("CorrectHorseBattery123!", digest))
        self.assertFalse(verify_password("IncorrectHorseBattery123!", digest))

    def test_passwords_longer_than_bcrypt_byte_limit_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "72 UTF-8 bytes"):
            hash_password("a" * 73)

        with self.assertRaisesRegex(ValueError, "72 UTF-8 bytes"):
            UserCreate(
                full_name="Test User",
                email="password-limit@example.test",
                password="é" * 37,
            )

        digest = hash_password("a" * 72)
        self.assertFalse(verify_password("a" * 73, digest))


class LoginTests(unittest.TestCase):
    def test_inactive_user_cannot_log_in_even_with_valid_password(self):
        user = SimpleNamespace(
            email="inactive@example.com",
            hashed_password="stored-hash",
            is_active=False,
        )
        with (
            patch(
                "app.services.auth_service.get_user_by_email",
                return_value=user,
            ),
            patch(
                "app.services.auth_service.verify_password",
                return_value=True,
            ),
            patch("app.services.auth_service.create_access_token") as create_token,
        ):
            with self.assertRaisesRegex(ValueError, "Invalid email or password"):
                login_user(db=None, email=user.email, password="valid-password")

        create_token.assert_not_called()

    def test_active_user_with_invalid_password_cannot_log_in(self):
        user = SimpleNamespace(
            email="active@example.com",
            hashed_password="stored-hash",
            is_active=True,
        )
        with (
            patch(
                "app.services.auth_service.get_user_by_email",
                return_value=user,
            ),
            patch(
                "app.services.auth_service.verify_password",
                return_value=False,
            ),
            patch("app.services.auth_service.create_access_token") as create_token,
        ):
            with self.assertRaisesRegex(ValueError, "Invalid email or password"):
                login_user(db=None, email=user.email, password="wrong-password")

        create_token.assert_not_called()
