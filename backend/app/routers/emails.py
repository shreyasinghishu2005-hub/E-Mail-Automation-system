from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Email, EmailDraft
from app.modules.ai_response_generator import generate_reply_draft
from app.modules.email_reader import build_simulation_payload, fetch_recent_gmail_messages
from app.modules.pipeline import get_runtime_settings, process_incoming_email, record_log
from app.schemas import (
    DraftRead,
    EmailCategoryOverrideRequest,
    EmailIngestRequest,
    EmailRead,
    SimulateEmailRequest,
)


router = APIRouter(prefix="/api/emails", tags=["Emails"])


@router.get("", response_model=list[EmailRead])
def list_emails(
    category: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(Email).options(joinedload(Email.drafts), joinedload(Email.follow_ups))
    if category:
        q = q.filter(Email.category == category)
    if priority:
        q = q.filter(Email.priority == priority)
    if status:
        q = q.filter(Email.status == status)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Email.subject.ilike(pattern),
                Email.sender_email.ilike(pattern),
                Email.sender_name.ilike(pattern),
                Email.body_text.ilike(pattern),
            )
        )
    return q.order_by(Email.received_at.desc(), Email.id.desc()).limit(limit).all()


@router.get("/{email_id}", response_model=EmailRead)
def get_email(email_id: int, db: Session = Depends(get_db)):
    email_obj = (
        db.query(Email)
        .options(joinedload(Email.drafts), joinedload(Email.follow_ups))
        .filter(Email.id == email_id)
        .first()
    )
    if not email_obj:
        raise HTTPException(status_code=404, detail="Email not found.")
    return email_obj


@router.post("/ingest", response_model=EmailRead)
def ingest_email(payload: EmailIngestRequest, db: Session = Depends(get_db)):
    email_obj, _ = process_incoming_email(db, payload)
    return (
        db.query(Email)
        .options(joinedload(Email.drafts), joinedload(Email.follow_ups))
        .filter(Email.id == email_obj.id)
        .first()
    )


@router.post("/simulate", response_model=EmailRead)
def simulate_incoming_email(req: SimulateEmailRequest, db: Session = Depends(get_db)):
    payload = build_simulation_payload(req)
    email_obj, _ = process_incoming_email(db, payload)
    return (
        db.query(Email)
        .options(joinedload(Email.drafts), joinedload(Email.follow_ups))
        .filter(Email.id == email_obj.id)
        .first()
    )


@router.post("/sync-gmail")
def sync_gmail_inbox(
    max_results: int = Query(default=10, ge=1, le=50),
    query: str = Query(default="in:inbox -category:promotions -category:social"),
    db: Session = Depends(get_db),
):
    try:
        messages = fetch_recent_gmail_messages(db, max_results=max_results, query=query)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        record_log(
            db,
            module="email_reader",
            action="gmail_sync_failed",
            status="error",
            message=f"Gmail sync failed: {exc}",
        )
        raise HTTPException(status_code=502, detail=f"Gmail API error: {exc}") from exc

    ingested_ids: list[int] = []
    skipped_duplicates = 0
    for msg in messages:
        em, created = process_incoming_email(db, msg)
        if created:
            ingested_ids.append(em.id)
        else:
            skipped_duplicates += 1

    return {
        "fetched": len(messages),
        "new_emails": len(ingested_ids),
        "skipped_duplicates": skipped_duplicates,
        "ingested_email_ids": ingested_ids,
    }


@router.patch("/{email_id}/triage", response_model=EmailRead)
def override_email_triage(
    email_id: int,
    payload: EmailCategoryOverrideRequest,
    db: Session = Depends(get_db),
):
    email_obj = db.get(Email, email_id)
    if not email_obj:
        raise HTTPException(status_code=404, detail="Email not found.")

    if payload.category is not None:
        email_obj.category = payload.category
    if payload.priority is not None:
        email_obj.priority = payload.priority
    if payload.requires_reply is not None:
        email_obj.requires_reply = payload.requires_reply
        if not payload.requires_reply and email_obj.status in {"new", "classified", "pending_approval"}:
            email_obj.status = "no_reply_needed"

    db.commit()
    record_log(
        db,
        module="email_classifier",
        action="manual_triage_override",
        email_id=email_obj.id,
        details=payload.model_dump(exclude_none=True),
        message=f"Manual triage updated: category={email_obj.category}, priority={email_obj.priority}.",
    )
    return (
        db.query(Email)
        .options(joinedload(Email.drafts), joinedload(Email.follow_ups))
        .filter(Email.id == email_obj.id)
        .first()
    )


@router.post("/{email_id}/generate-draft", response_model=DraftRead)
def create_draft_for_email(
    email_id: int,
    ai_provider: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    email_obj = db.get(Email, email_id)
    if not email_obj:
        raise HTTPException(status_code=404, detail="Email not found.")

    runtime_cfg = get_runtime_settings(db)
    for existing in email_obj.drafts:
        if existing.status == "pending_approval":
            existing.status = "superseded"

    next_version = (max((d.version for d in email_obj.drafts), default=0)) + 1
    generated = generate_reply_draft(
        sender_name=email_obj.sender_name,
        sender_email=email_obj.sender_email,
        subject=email_obj.subject,
        body_text=email_obj.body_text,
        category=email_obj.category,
        intent=email_obj.intent,
        priority=email_obj.priority,
        ai_summary=email_obj.ai_summary,
        personas=runtime_cfg["category_personas"],
        preferred_provider=ai_provider or runtime_cfg["default_ai_provider"],
        gemini_model=runtime_cfg["gemini_model"],
        openai_model=runtime_cfg["openai_model"],
    )

    draft = EmailDraft(
        email_id=email_obj.id,
        subject=generated.subject,
        body_text=generated.body_text,
        ai_provider=generated.ai_provider,
        ai_model=generated.ai_model,
        tone=generated.tone,
        rationale=generated.rationale,
        status="pending_approval",
        version=next_version,
    )
    db.add(draft)
    email_obj.requires_reply = True
    email_obj.status = "pending_approval"
    db.commit()
    db.refresh(draft)

    record_log(
        db,
        module="ai_response_generator",
        action="draft_generated",
        email_id=email_obj.id,
        draft_id=draft.id,
        message=f"Generated draft v{draft.version} using {draft.ai_provider}.",
    )
    return draft
