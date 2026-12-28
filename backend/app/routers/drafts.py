from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Email, EmailDraft
from app.modules.ai_response_generator import generate_reply_draft
from app.modules.email_sender import approve_and_execute_draft, reject_draft
from app.modules.followup_manager import schedule_followup
from app.modules.pipeline import get_runtime_settings, record_log
from app.schemas import (
    DraftApproveSendRequest,
    DraftRead,
    DraftRegenerateRequest,
    DraftRejectRequest,
    DraftUpdateRequest,
)


router = APIRouter(prefix="/api/drafts", tags=["Drafts & Approval"])


@router.get("")
def list_drafts(
    status: str | None = Query(default="pending_approval"),
    category: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(EmailDraft).options(joinedload(EmailDraft.email)).join(Email)
    if status and status != "all":
        q = q.filter(EmailDraft.status == status)
    if category:
        q = q.filter(Email.category == category)
    if priority:
        q = q.filter(Email.priority == priority)

    drafts = q.order_by(Email.priority_score.desc(), EmailDraft.created_at.desc()).all()
    return [
        {
            "draft": DraftRead.model_validate(d).model_dump(),
            "email": {
                "id": d.email.id,
                "sender_name": d.email.sender_name,
                "sender_email": d.email.sender_email,
                "subject": d.email.subject,
                "body_text": d.email.body_text,
                "received_at": d.email.received_at,
                "category": d.email.category,
                "intent": d.email.intent,
                "priority": d.email.priority,
                "priority_score": d.email.priority_score,
                "priority_reasons": d.email.priority_reasons,
                "confidence": d.email.confidence,
                "ai_summary": d.email.ai_summary,
                "tags": d.email.tags,
                "status": d.email.status,
            },
        }
        for d in drafts
    ]


@router.patch("/{draft_id}", response_model=DraftRead)
def update_draft(draft_id: int, payload: DraftUpdateRequest, db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found.")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Cannot edit a draft that has already been sent.")

    changed = False
    if payload.subject is not None and payload.subject != draft.subject:
        draft.subject = payload.subject
        changed = True
    if payload.body_text is not None and payload.body_text != draft.body_text:
        draft.body_text = payload.body_text
        changed = True
    if payload.review_notes is not None:
        draft.review_notes = payload.review_notes
    if changed:
        draft.edited_by_human = True

    db.commit()
    db.refresh(draft)
    return draft


@router.post("/{draft_id}/regenerate", response_model=DraftRead)
def regenerate_draft(draft_id: int, payload: DraftRegenerateRequest, db: Session = Depends(get_db)):
    current = db.get(EmailDraft, draft_id)
    if not current:
        raise HTTPException(status_code=404, detail="Draft not found.")
    if current.status == "sent":
        raise HTTPException(status_code=400, detail="Cannot regenerate an already-sent reply.")

    email_obj = current.email
    runtime_cfg = get_runtime_settings(db)
    provider = payload.ai_provider or runtime_cfg["default_ai_provider"]

    current.status = "superseded"
    next_version = max((d.version for d in email_obj.drafts), default=current.version) + 1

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
        instruction=payload.instruction,
        custom_tone=payload.tone,
        preferred_provider=provider,
        gemini_model=runtime_cfg["gemini_model"],
        openai_model=runtime_cfg["openai_model"],
    )

    new_draft = EmailDraft(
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
    db.add(new_draft)
    email_obj.status = "pending_approval"
    db.commit()
    db.refresh(new_draft)

    record_log(
        db,
        module="ai_response_generator",
        action="draft_regenerated",
        email_id=email_obj.id,
        draft_id=new_draft.id,
        details={"provider": new_draft.ai_provider, "instruction": payload.instruction},
        message=f"Regenerated draft v{new_draft.version} ({new_draft.ai_provider}) for manual review.",
    )
    return new_draft


@router.post("/{draft_id}/approve-send")
def approve_and_send(draft_id: int, payload: DraftApproveSendRequest, db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found.")
    email_obj = draft.email

    try:
        result = approve_and_execute_draft(
            db,
            draft=draft,
            email_obj=email_obj,
            edited_subject=payload.subject,
            edited_body=payload.body_text,
            reviewed_by=payload.reviewed_by,
            review_notes=payload.review_notes,
            save_draft_only=payload.save_draft_only,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        record_log(
            db,
            module="email_sender",
            action="send_failed",
            status="error",
            email_id=email_obj.id,
            draft_id=draft.id,
            message=f"Failed to send approved draft #{draft.id}: {exc}",
        )
        raise HTTPException(status_code=502, detail=f"Email delivery error: {exc}") from exc

    followup = None
    if payload.schedule_followup_hours and not payload.save_draft_only:
        followup = schedule_followup(
            db,
            email_obj=email_obj,
            title=f"Follow up with {email_obj.sender_name or email_obj.sender_email} on '{email_obj.subject}'",
            reason="Scheduled upon approving and sending reply.",
            due_in_hours=payload.schedule_followup_hours,
        )
        record_log(
            db,
            module="followup_manager",
            action="followup_scheduled",
            email_id=email_obj.id,
            draft_id=draft.id,
            details={"followup_id": followup.id, "hours": payload.schedule_followup_hours},
            message=f"Follow-up #{followup.id} scheduled for +{payload.schedule_followup_hours}h.",
        )

    record_log(
        db,
        module="email_sender",
        action="saved_gmail_draft" if payload.save_draft_only else "approved_and_sent",
        email_id=email_obj.id,
        draft_id=draft.id,
        details={
            "mode": result.mode,
            "edited_by_human": draft.edited_by_human,
            "gmail_draft_id": result.gmail_draft_id,
            "sent_message_id": result.sent_message_id,
        },
        message=(
            f"Saved approved draft #{draft.id} to Gmail Drafts ({result.mode})."
            if payload.save_draft_only
            else f"Approved and sent draft #{draft.id} to {email_obj.sender_email} ({result.mode})."
        ),
    )

    db.refresh(draft)
    return {
        "draft": DraftRead.model_validate(draft).model_dump(),
        "execution_mode": result.mode,
        "followup_id": followup.id if followup else None,
    }


@router.post("/{draft_id}/reject")
def reject_pending_draft(draft_id: int, payload: DraftRejectRequest, db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found.")
    email_obj = draft.email

    try:
        reject_draft(
            db,
            draft=draft,
            email_obj=email_obj,
            reviewed_by=payload.reviewed_by,
            review_notes=payload.review_notes,
            archive_email=payload.archive_email,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    record_log(
        db,
        module="email_sender",
        action="draft_rejected",
        email_id=email_obj.id,
        draft_id=draft.id,
        details={"archive_email": payload.archive_email, "notes": payload.review_notes},
        message=f"Draft #{draft.id} rejected by {payload.reviewed_by}.",
    )
    return {"status": "rejected", "draft_id": draft.id, "email_status": email_obj.status}
