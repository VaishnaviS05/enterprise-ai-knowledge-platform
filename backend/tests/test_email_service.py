import unittest
from email.message import EmailMessage
from unittest.mock import patch

from app.services.email_service import send_document_processing_email


class EmailServiceTests(unittest.TestCase):
    @patch("app.services.email_service.smtplib.SMTP")
    @patch("app.services.email_service.settings")
    def test_sends_plain_text_status_email_over_starttls(self, settings, smtp_class):
        settings.EMAIL_ENABLED = True
        settings.SMTP_HOST = "smtp.example.test"
        settings.SMTP_PORT = 587
        settings.SMTP_FROM_EMAIL = "knowledge@example.test"
        settings.SMTP_USERNAME = "sender"
        settings.SMTP_PASSWORD = "secret"
        settings.SMTP_USE_STARTTLS = True
        settings.SMTP_USE_SSL = False

        send_document_processing_email(
            recipient="user@example.test",
            filename="policy.pdf",
            successful=True,
        )

        client = smtp_class.return_value.__enter__.return_value
        client.starttls.assert_called_once()
        client.login.assert_called_once_with("sender", "secret")
        message = client.send_message.call_args.args[0]
        self.assertIsInstance(message, EmailMessage)
        self.assertEqual(message["To"], "user@example.test")
        self.assertIn("policy.pdf", message.get_content())

    @patch("app.services.email_service.smtplib.SMTP")
    @patch("app.services.email_service.settings")
    def test_does_not_connect_when_email_is_disabled(self, settings, smtp_class):
        settings.EMAIL_ENABLED = False

        send_document_processing_email(
            recipient="user@example.test",
            filename="policy.pdf",
            successful=False,
        )

        smtp_class.assert_not_called()
