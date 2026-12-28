from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AutomationLog, AutomationRule, AutomationSetting, Email, EmailDraft
from app.modules.ai_response_generator import DEFAULT_CATEGORY_PERSONAS, generate_reply_draft
from app.modules.email_classifier import classify_email
from app.modules.followup_manager import DEFAULT_FOLLOWUP_HOURS
from app.modules.priority_manager import score_priority
from app.schemas import EmailIngestRequest


def record_log(
    db: Session,
    *,
    module: str,
    action: str,
    message: str,
    status: str = "success",
    email_id: int | None = None,
    draft_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> AutomationLog:
    log = AutomationLog(
        email_id=email_id,
        draft_id=draft_id,
        module=module,
        action=action,
        status=status,
        details=details or {},
        message=message,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def get_runtime_settings(db: Session) -> dict[str, Any]:
    """Read merged AI/persona/priority settings from DB with env defaults."""
    env_settings = get_settings()

    def read_key(key: str, default: Any) -> Any:
        row = db.get(AutomationSetting, key)
        return row.value if row is not None else default

    return {
        "default_ai_provider": read_key("default_ai_provider", env_settings.default_ai_provider),
        "gemini_model": read_key("gemini_model", env_settings.gemini_model),
        "openai_model": read_key("openai_model", env_settings.openai_model),
        "automation_level": "manual_approval_all",
        "category_personas": read_key("category_personas", DEFAULT_CATEGORY_PERSONAS),
        "vip_domains_and_senders": read_key("vip_domains_and_senders", []),
        "followup_default_hours": read_key("followup_default_hours", DEFAULT_FOLLOWUP_HOURS),
    }


def _match_rule(db: Session, *, category: str, sender_email: str, subject: str) -> AutomationRule | None:
    rules = db.query(AutomationRule).filter(AutomationRule.enabled.is_(True)).all()
    sender_lower = sender_email.lower()
    subject_lower = subject.lower()

    for rule in rules:
        if rule.category != category and rule.category != "other":
            continue
        sender_ok = True
        if rule.match_sender_pattern:
            sender_ok = rule.match_sender_pattern.lower() in sender_lower
        keywords = rule.match_subject_keywords or []
        kw_ok = True if not keywords else any(str(k).lower() in subject_lower for k in keywords)
        if sender_ok and kw_ok:
            return rule
    return None


def _notify_n8n_outbound(email_obj: Email, draft: EmailDraft | None) -> None:
    url = get_settings().n8n_outbound_notify_url
    if not url:
        return
    try:
        with httpx.Client(timeout=4.0) as client:
            client.post(
                url,
                json={
                    "event": "draft_pending_approval" if draft else "email_triaged",
                    "email_id": email_obj.id,
                    "sender_email": email_obj.sender_email,
                    "subject": email_obj.subject,
                    "category": email_obj.category,
                    "priority": email_obj.priority,
                    "draft_id": draft.id if draft else None,
                    "status": email_obj.status,
                },
            )
    except Exception:
        # Outbound notification failure must never break ingestion
        pass


def process_incoming_email(db: Session, payload: EmailIngestRequest) -> tuple[Email, bool]:
    """
    Execute the complete 5-stage Mail Automation Pipeline:
      1. Email Reader ingestion & deduplication
      2. Email Classification & Priority Manager
      3. AI Response Generator (Gemini or OpenAI)
      4B. Mandatory Manual Approval Queue staging (never auto-sends)
      5. Audit logging & optional outbound n8n notification
    Returns (Email, created_new_bool).
    """
    if payload.external_id:
        existing = db.query(Email).filter(Email.external_id == payload.external_id).first()
        if existing:
            return existing, False

    runtime_cfg = get_runtime_settings(db)
    provider = payload.ai_provider or runtime_cfg["default_ai_provider"]

    email_obj = Email(
        external_id=payload.external_id,
        thread_id=payload.thread_id,
        provider=payload.provider,
        sender_name=payload.sender_name,
        sender_email=payload.sender_email,
        recipient_email=payload.recipient_email,
        subject=payload.subject,
        snippet=payload.snippet or payload.body_text[:180],
        body_text=payload.body_text,
        body_html=payload.body_html,
        received_at=payload.received_at or datetime.now(timezone.utc),
        status="new",
        source=payload.source,
    )
    db.add(email_obj)
    db.commit()
    db.refresh(email_obj)

    record_log(
        db,
        module="email_reader",
        action="email_ingested",
        email_id=email_obj.id,
        details={"source": payload.source, "external_id": payload.external_id},
        message=f"Ingested email from {email_obj.sender_email}: {email_obj.subject}",
    )

    # Step 2: Classify + Match Rule + Score Priority
    classification = classify_email(
        sender_name=email_obj.sender_name,
        sender_email=email_obj.sender_email,
        subject=email_obj.subject,
        body_text=email_obj.body_text,
        preferred_provider=provider,
        gemini_model=runtime_cfg["gemini_model"],
        openai_model=runtime_cfg["openai_model"],
    )
    matched_rule = _match_rule(
        db,
        category=classification.category,
        sender_email=email_obj.sender_email,
        subject=email_obj.subject,
    )
    priority_res = score_priority(
        sender_email=email_obj.sender_email,
        subject=email_obj.subject,
        body_text=email_obj.body_text,
        category=classification.category,
        requires_reply=classification.requires_reply,
        vip_senders=runtime_cfg["vip_domains_and_senders"],
        rule_target_priority=matched_rule.target_priority if matched_rule else None,
    )

    email_obj.category = classification.category
    email_obj.intent = classification.intent
    email_obj.confidence = classification.confidence
    email_obj.requires_reply = classification.requires_reply
    email_obj.ai_summary = classification.ai_summary
    email_obj.tags = classification.tags
    email_obj.priority = priority_res.priority
    email_obj.priority_score = priority_res.priority_score
    email_obj.priority_reasons = priority_res.priority_reasons
    email_obj.status = "classified"
    db.commit()

    record_log(
        db,
        module="email_classifier",
        action="email_classified",
        email_id=email_obj.id,
        details={
            "category": email_obj.category,
            "intent": email_obj.intent,
            "confidence": email_obj.confidence,
            "engine": classification.engine_used,
        },
        message=f"Classified as '{email_obj.category}' ({email_obj.intent}) at {int(email_obj.confidence * 100)}% confidence.",
    )
    record_log(
        db,
        module="priority_manager",
        action="priority_scored",
        email_id=email_obj.id,
        details={
            "priority": email_obj.priority,
            "score": email_obj.priority_score,
            "reasons": email_obj.priority_reasons,
        },
        message=f"Priority set to {email_obj.priority.upper()} (score {email_obj.priority_score}).",
    )

    # Step 3 & 4B: Generate AI Draft for Mandatory Manual Approval
    created_draft: EmailDraft | None = None
    if email_obj.requires_reply:
        draft_res = generate_reply_draft(
            sender_name=email_obj.sender_name,
            sender_email=email_obj.sender_email,
            subject=email_obj.subject,
            body_text=email_obj.body_text,
            category=email_obj.category,
            intent=email_obj.intent,
            priority=email_obj.priority,
            ai_summary=email_obj.ai_summary,
            personas=runtime_cfg["category_personas"],
            rule_instruction=matched_rule.custom_reply_instruction if matched_rule else None,
            preferred_provider=provider,
            gemini_model=runtime_cfg["gemini_model"],
            openai_model=runtime_cfg["openai_model"],
        )
        created_draft = EmailDraft(
            email_id=email_obj.id,
            subject=draft_res.subject,
            body_text=draft_res.body_text,
            ai_provider=draft_res.ai_provider,
            ai_model=draft_res.ai_model,
            tone=draft_res.tone,
            rationale=draft_res.rationale,
            status="pending_approval",
            version=1,
        )
        db.add(created_draft)
        email_obj.status = "pending_approval"
        db.commit()
        db.refresh(created_draft)

        record_log(
            db,
            module="ai_response_generator",
            action="draft_created_for_approval",
            email_id=email_obj.id,
            draft_id=created_draft.id,
            details={"ai_provider": created_draft.ai_provider, "ai_model": created_draft.ai_model},
            message=f"AI draft #{created_draft.id} created ({created_draft.ai_provider}) and queued for manual approval.",
        )
    else:
        email_obj.status = "no_reply_needed"
        db.commit()
        record_log(
            db,
            module="ai_response_generator",
            action="skipped_no_reply_needed",
            email_id=email_obj.id,
            message="No reply required (automated/newsletter email); skipped draft generation.",
        )

    _notify_n8n_outbound(email_obj, created_draft)
    db.refresh(email_obj)
    return email_obj, True
