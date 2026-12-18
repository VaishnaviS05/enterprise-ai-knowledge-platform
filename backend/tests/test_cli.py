import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.cli import main, promote_user_to_admin


class PromoteUserToAdminTests(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.query = self.db.query.return_value
        self.filtered_query = self.query.filter.return_value
        self.locked_query = self.filtered_query.with_for_update.return_value

    def test_promotes_an_active_employee(self):
        user = SimpleNamespace(role="employee", is_active=True)
        self.locked_query.one_or_none.return_value = user

        changed = promote_user_to_admin(self.db, "person@example.test")

        self.assertTrue(changed)
        self.assertEqual(user.role, "admin")

    def test_rejects_an_unknown_account(self):
        self.locked_query.one_or_none.return_value = None

        with self.assertRaisesRegex(ValueError, "No account exists"):
            promote_user_to_admin(self.db, "missing@example.test")

    def test_rejects_an_inactive_account(self):
        user = SimpleNamespace(role="employee", is_active=False)
        self.locked_query.one_or_none.return_value = user

        with self.assertRaisesRegex(ValueError, "account is inactive"):
            promote_user_to_admin(self.db, "inactive@example.test")

    def test_leaves_an_existing_admin_unchanged(self):
        user = SimpleNamespace(role="admin", is_active=True)
        self.locked_query.one_or_none.return_value = user

        changed = promote_user_to_admin(self.db, "admin@example.test")

        self.assertFalse(changed)
        self.assertEqual(user.role, "admin")

    @patch("app.cli.SessionLocal")
    @patch("builtins.input", return_value="no")
    def test_cancellation_does_not_open_a_database_session(
        self,
        _input,
        session_local,
    ):
        result = main(["promote-admin", "person@example.test"])

        self.assertEqual(result, 1)
        session_local.begin.assert_not_called()
