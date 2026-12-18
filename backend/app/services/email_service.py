import smtplib
import ssl
from email.message import EmailMessage

from app.config.settings import settings


def send_document_processing_email(
    *,
    recipient: str,
    filename: str,
    successful: bool,
) -> None:
    if not settings.EMAIL_ENABLED:
        return

    if not settings.SMTP_HOST or not settings.SMTP_FROM_EMAIL:
        raise ValueError("SMTP host and sender address are required.")

    outcome = "completed successfully" if successful else "failed"
    message = EmailMessage()
    message["Subject"] = f"Document processing {outcome}"
    message["From"] = settings.SMTP_FROM_EMAIL
    message["To"] = recipient
    message.set_content(
        f'Processing for "{filename}" {outcome}. '
        "Sign in to the knowledge platform for details."
    )

    if settings.SMTP_USE_SSL:
        with smtplib.SMTP_SSL(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=15,
            context=ssl.create_default_context(),
        ) as client:
            _send_message(client, message)
        return

    with smtplib.SMTP(
        settings.SMTP_HOST,
        settings.SMTP_PORT,
        timeout=15,
    ) as client:
        if settings.SMTP_USE_STARTTLS:
            client.starttls(context=ssl.create_default_context())
        _send_message(client, message)


def _send_message(client: smtplib.SMTP, message: EmailMessage) -> None:
    if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
        client.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
    client.send_message(message)
