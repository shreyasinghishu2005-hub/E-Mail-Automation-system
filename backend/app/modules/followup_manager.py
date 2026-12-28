from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import AutomationSetting, Email, FollowUp
from app.modules.ai_response_generator import generate_followup_reminder_draft


DEFAULT_FOLLOWUP_HOURS: dict[str, int] = {
    "urgent": 12,
    "high": 24,
    "normal": 72,
    "low": 120,
}


def schedule_followup(
    db: Session,
    *,
    email_obj: Email,
    title: str,
    reason: str | None = None,
    due_in_hours: int | None = None,
) -> FollowUp:
    """Create a follow-up reminder attached to an email thread."""
    hours = due_in_hours
    if hours is None:
        setting = db.get(AutomationSetting, "followup_default_hours")
        hour_map = setting.value if (setting and isinstance(setting.value, dict)) else DEFAULT_FOLLOWUP_HOURS
        hours = int(hour_map.get(email_obj.priority, 72))

    due_at = datetime.now(timezone.utc) + timedelta(hours=max(1, hours))
    followup = FollowUp(
        email_id=email_obj.id,
        title=title,
        reason=reason,
        due_at=due_at,
        status="pending",
    )
    db.add(followup)
    db.commit()
    db.refresh(followup)
    return followup


def list_due_followups(db: Session) -> list[FollowUp]:
    now = datetime.now(timezone.utc)
    return (
        db.query(FollowUp)
        .filter(FollowUp.status == "pending", FollowUp.due_at <= now)
        .order_by(FollowUp.due_at.asc())
        .all()
    )


def snooze_followup(db: Session, followup: FollowUp, hours: int = 24) -> FollowUp:
    base = max(datetime.now(timezone.utc), followup.due_at.replace(tzinfo=timezone.utc) if followup.due_at.tzinfo is None else followup.due_at)
    followup.due_at = base + timedelta(hours=max(1, hours))
    followup.status = "pending"
    db.commit()
    db.refresh(followup)
    return followup


def complete_followup(db: Session, followup: FollowUp) -> FollowUp:
    followup.status = "completed"
    followup.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(followup)
    return followup


def dismiss_followup(db: Session, followup: FollowUp) -> FollowUp:
    followup.status = "dismissed"
    followup.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(followup)
    return followup


def attach_reminder_draft(
    db: Session,
    *,
    followup: FollowUp,
    preferred_provider: str | None = None,
    gemini_model: str | None = None,
    openai_model: str | None = None,
) -> FollowUp:
    email_obj = followup.email
    text = generate_followup_reminder_draft(
        sender_name=email_obj.sender_name,
        sender_email=email_obj.sender_email,
        subject=email_obj.subject,
        category=email_obj.category,
        reason=followup.reason,
        preferred_provider=preferred_provider,
        gemini_model=gemini_model,
        openai_model=openai_model,
    )
    followup.reminder_draft = text
    db.commit()
    db.refresh(followup)
    return followup
