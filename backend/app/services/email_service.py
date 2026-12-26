from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Optional

from app.core.config import get_settings

logger = logging.getLogger("campusflow.email")
settings = get_settings()

# In-memory dev outbox (only populated when EMAIL_BACKEND == 'dev_log')
DEV_OUTBOX: list[dict[str, str]] = []


class EmailDeliveryResult:
    def __init__(self, sent: bool, backend: str, detail: str):
        self.sent = sent
        self.backend = backend
        self.detail = detail


def send_email(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: Optional[str] = None,
) -> EmailDeliveryResult:
    """Send an email via SMTP if configured; otherwise log to dev adapter.

    Never claims SMTP delivery unless the SMTP server confirms acceptance.
    """
    if settings.EMAIL_BACKEND == "smtp" and settings.SMTP_HOST:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.SMTP_FROM_EMAIL
            msg["To"] = to_email
            msg.set_content(body_text)
            if body_html:
                msg.add_alternative(body_html, subtype="html")

            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
            return EmailDeliveryResult(sent=True, backend="smtp", detail="Accepted by SMTP server.")
        except Exception as exc:
            logger.exception("SMTP delivery failed for %s", to_email)
            return EmailDeliveryResult(sent=False, backend="smtp", detail=f"SMTP failed: {exc}")

    # Development adapter
    entry = {"to": to_email, "subject": subject, "body": body_text}
    DEV_OUTBOX.append(entry)
    if len(DEV_OUTBOX) > 100:
        DEV_OUTBOX.pop(0)
    logger.info("[DEV EMAIL ADAPTER - NOT SENT EXTERNALLY] To: %s | Subject: %s", to_email, subject)
    return EmailDeliveryResult(
        sent=False,
        backend="dev_log",
        detail="Logged locally by development email adapter (no external SMTP configured).",
    )
