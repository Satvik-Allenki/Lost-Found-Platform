"""In-app MongoDB notifications and optional SMTP email delivery."""

import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any, Optional

from pymongo.database import Database

from app.config import get_settings

logger = logging.getLogger(__name__)


def send_email_notification(to_email: str, subject: str, body: str) -> bool:
    """Send an email via SMTP when configured. Returns True if sent, False otherwise."""
    settings = get_settings()
    if not (
        settings.smtp_host
        and settings.smtp_user
        and settings.smtp_password
        and settings.smtp_user != "your_email@gmail.com"
    ):
        logger.debug("SMTP not configured; skipping email to %s.", to_email)
        return False

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email or settings.smtp_user
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Failed to send SMTP email to %s: %s", to_email, exc)
        return False


def notify_user(
    db: Database,
    *,
    user_id: Any,
    message: str,
    notification_type: str,
    reference_id: Optional[str] = None,
    email_subject: Optional[str] = None,
) -> dict[str, Any]:
    """Persist an in-app notification in MongoDB and optionally dispatch SMTP email."""
    doc = {
        "user_id": user_id,
        "message": message,
        "notification_type": notification_type,
        "reference_id": reference_id,
        "read_status": False,
        "created_at": datetime.now(timezone.utc),
    }
    res = db["notifications"].insert_one(doc)
    doc["_id"] = res.inserted_id

    user_doc = db["users"].find_one({"_id": user_id}, {"email": 1})
    if user_doc and user_doc.get("email") and email_subject:
        send_email_notification(user_doc["email"], email_subject, message)

    return doc


def notify_admins(
    db: Database,
    *,
    message: str,
    notification_type: str,
    reference_id: Optional[str] = None,
) -> None:
    """Send an in-app notification to all admin users."""
    admins = db["users"].find({"role": "admin"}, {"_id": 1})
    for admin in admins:
        notify_user(
            db,
            user_id=admin["_id"],
            message=message,
            notification_type=notification_type,
            reference_id=reference_id,
            email_subject="Lost & Found Detective: Admin Review Required",
        )

