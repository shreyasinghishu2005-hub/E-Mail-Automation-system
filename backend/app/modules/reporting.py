from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import AutomationLog, Email, EmailDraft, FollowUp, OAuthCredential
from app.modules.pipeline import get_runtime_settings
from app.schemas import AnalyticsOverview


def get_analytics_overview(db: Session) -> AnalyticsOverview:
    emails = db.query(Email).all()
    drafts = db.query(EmailDraft).all()
    now = datetime.now(timezone.utc)

    by_category: dict[str, int] = {
        "personal": 0,
        "hackers_unity": 0,
        "business_sponsorship": 0,
        "newsletter_noise": 0,
        "other": 0,
    }
    by_priority: dict[str, int] = {"urgent": 0, "high": 0, "normal": 0, "low": 0}
    by_status: dict[str, int] = {}

    conf_sum = 0.0
    for em in emails:
        by_category[em.category] = by_category.get(em.category, 0) + 1
        by_priority[em.priority] = by_priority.get(em.priority, 0) + 1
        by_status[em.status] = by_status.get(em.status, 0) + 1
        conf_sum += em.confidence

    pending_approval_count = sum(1 for d in drafts if d.status == "pending_approval")
    sent_count = sum(1 for d in drafts if d.status == "sent")
    rejected_count = sum(1 for d in drafts if d.status == "rejected")
    saved_gmail_count = sum(1 for d in drafts if d.status == "saved_to_gmail")

    reviewed_total = sent_count + rejected_count + saved_gmail_count
    approval_rate = round(((sent_count + saved_gmail_count) / reviewed_total) * 100, 1) if reviewed_total else 0.0

    pending_followups = db.query(FollowUp).filter(FollowUp.status == "pending").all()
    due_followups_count = sum(
        1
        for fu in pending_followups
        if (fu.due_at.replace(tzinfo=timezone.utc) if fu.due_at.tzinfo is None else fu.due_at) <= now
    )

    runtime_cfg = get_runtime_settings(db)
    gmail_cred = db.get(OAuthCredential, "gmail")
    imap_cred = db.get(OAuthCredential, "imap_smtp")
    active_cred = gmail_cred or imap_cred
    connector_type = "gmail_oauth" if gmail_cred else ("imap_smtp" if imap_cred else None)

    return AnalyticsOverview(
        total_emails=len(emails),
        pending_approval_count=pending_approval_count,
        urgent_or_high_count=by_priority.get("urgent", 0) + by_priority.get("high", 0),
        sent_count=sent_count,
        rejected_or_archived_count=rejected_count + by_status.get("archived", 0),
        due_followups_count=due_followups_count,
        pending_followups_count=len(pending_followups),
        approval_rate=approval_rate,
        avg_confidence=round((conf_sum / len(emails)) * 100, 1) if emails else 0.0,
        by_category=by_category,
        by_priority=by_priority,
        by_status=by_status,
        automation_level=runtime_cfg["automation_level"],
        active_ai_provider=runtime_cfg["default_ai_provider"],
        gmail_connected=active_cred is not None,
        gmail_account=active_cred.account_email if active_cred else None,
        connector_type=connector_type,
    )


def query_logs(
    db: Session,
    *,
    module: str | None = None,
    status: str | None = None,
    email_id: int | None = None,
    limit: int = 100,
) -> list[AutomationLog]:
    q = db.query(AutomationLog)
    if module:
        q = q.filter(AutomationLog.module == module)
    if status:
        q = q.filter(AutomationLog.status == status)
    if email_id is not None:
        q = q.filter(AutomationLog.email_id == email_id)
    return q.order_by(AutomationLog.created_at.desc(), AutomationLog.id.desc()).limit(limit).all()
