from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Notification, User
from app.services.email_service import send_email


def record_audit(
    db: Session,
    *,
    actor: Optional[User],
    action: str,
    entity_type: str,
    entity_id: str,
    summary: str,
    metadata: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_email=actor.email if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary[:300],
        metadata_json=metadata or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def create_notification(
    db: Session,
    *,
    user_id: str,
    category: str,
    title: str,
    message: str,
    request_id: Optional[str] = None,
    dedupe_key: Optional[str] = None,
    send_email_copy: bool = False,
) -> Optional[Notification]:
    """Create an in-app notification, skipping duplicates via dedupe_key."""
    if dedupe_key:
        existing = db.execute(
            select(Notification).where(Notification.dedupe_key == dedupe_key)
        ).scalar_one_or_none()
        if existing:
            return None

    user = db.get(User, user_id)
    email_status = "not_requested"
    if send_email_copy and user and user.is_active:
        prefs = user.notification_preferences or {}
        if prefs.get("email_enabled", True):
            res = send_email(user.email, f"CampusFlow: {title}", message)
            if res.sent:
                email_status = "sent"
            elif res.backend == "dev_log":
                email_status = "dev_logged"
            else:
                email_status = "failed"
        else:
            email_status = "opted_out"

    notif = Notification(
        user_id=user_id,
        request_id=request_id,
        category=category,
        title=title[:180],
        message=message,
        dedupe_key=dedupe_key,
        email_status=email_status,
    )
    db.add(notif)
    return notif
