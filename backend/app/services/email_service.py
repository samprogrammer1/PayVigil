import logging
import smtplib
from email.message import EmailMessage
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_DEV_OUTBOX: list[dict[str, Any]] = []


class EmailService:
    """Sends transactional emails via SMTP or records them in a local dev outbox."""

    def send_email(self, to_email: str, subject: str, body: str) -> dict[str, Any]:
        settings = get_settings()
        if not settings.SMTP_HOST:
            entry = {
                "to": to_email,
                "subject": subject,
                "body": body,
                "mode": "dev_outbox",
            }
            _DEV_OUTBOX.append(entry)
            logger.info("Dev outbox email recorded for %s: %s", to_email, subject)
            return entry

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(msg)

        return {"to": to_email, "subject": subject, "mode": "smtp"}

    @staticmethod
    def get_dev_outbox() -> list[dict[str, Any]]:
        return list(_DEV_OUTBOX)
