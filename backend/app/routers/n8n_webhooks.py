from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import EmailDraft
from app.modules.email_sender import approve_and_execute_draft
from app.modules.pipeline import process_incoming_email, record_log
from app.schemas import DraftApproveSendRequest, EmailIngestRequest


router = APIRouter(prefix="/api/n8n", tags=["n8n Webhooks & Agent Tools"])


def verify_n8n_secret(x_n8n_secret: str | None = Header(default=None)) -> None:
    expected = get_settings().n8n_webhook_secret
    if expected and expected != "change-me-in-production":
        if x_n8n_secret != expected:
            raise HTTPException(status_code=401, detail="Invalid X-N8N-Secret header.")


@router.post("/process-email", dependencies=[Depends(verify_n8n_secret)])
def n8n_process_email(payload: EmailIngestRequest, db: Session = Depends(get_db)):
    """
    Primary endpoint invoked by n8n Gmail Trigger workflow.
    Classifies email, scores priority, generates an AI draft, and queues it for manual approval.
    """
    email_obj, created = process_incoming_email(db, payload)
    latest_draft = email_obj.drafts[0] if email_obj.drafts else None

    record_log(
        db,
        module="n8n_webhook",
        action="n8n_processed_email",
        email_id=email_obj.id,
        draft_id=latest_draft.id if latest_draft else None,
        details={"deduplicated": not created},
        message=f"n8n workflow processed email #{email_obj.id} (new={created}).",
    )

    return {
        "created": created,
        "email_id": email_obj.id,
        "external_id": email_obj.external_id,
        "thread_id": email_obj.thread_id,
        "sender_email": email_obj.sender_email,
        "subject": email_obj.subject,
        "category": email_obj.category,
        "intent": email_obj.intent,
        "priority": email_obj.priority,
        "priority_score": email_obj.priority_score,
        "confidence": email_obj.confidence,
        "requires_reply": email_obj.requires_reply,
        "ai_summary": email_obj.ai_summary,
        "automation_action": "manual_review_required" if latest_draft else "no_reply_needed",
        "draft": (
            {
                "draft_id": latest_draft.id,
                "subject": latest_draft.subject,
                "body_text": latest_draft.body_text,
                "ai_provider": latest_draft.ai_provider,
                "status": latest_draft.status,
            }
            if latest_draft
            else None
        ),
    }


@router.get("/pending-approvals", dependencies=[Depends(verify_n8n_secret)])
def n8n_list_pending_approvals(db: Session = Depends(get_db)):
    """Tool endpoint for the upgraded n8n AI Chat Agent to inspect pending review drafts."""
    pending = (
        db.query(EmailDraft)
        .filter(EmailDraft.status == "pending_approval")
        .order_by(EmailDraft.created_at.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "draft_id": d.id,
            "email_id": d.email_id,
            "to": d.email.sender_email,
            "sender_name": d.email.sender_name,
            "category": d.email.category,
            "priority": d.email.priority,
            "incoming_subject": d.email.subject,
            "proposed_subject": d.subject,
            "proposed_reply": d.body_text,
            "ai_provider": d.ai_provider,
        }
        for d in pending
    ]


@router.post("/drafts/{draft_id}/approve", dependencies=[Depends(verify_n8n_secret)])
def n8n_approve_draft(draft_id: int, payload: DraftApproveSendRequest, db: Session = Depends(get_db)):
    """Tool endpoint allowing explicit human approval through the n8n AI Chat Agent."""
    draft = db.get(EmailDraft, draft_id)
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found.")

    try:
        result = approve_and_execute_draft(
            db,
            draft=draft,
            email_obj=draft.email,
            edited_subject=payload.subject,
            edited_body=payload.body_text,
            reviewed_by=payload.reviewed_by or "n8n Chat Reviewer",
            review_notes=payload.review_notes,
            save_draft_only=payload.save_draft_only,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    record_log(
        db,
        module="n8n_webhook",
        action="n8n_draft_approved",
        email_id=draft.email_id,
        draft_id=draft.id,
        details={"mode": result.mode},
        message=f"Draft #{draft.id} approved via n8n chat/webhook ({result.mode}).",
    )
    return {"status": draft.status, "mode": result.mode, "draft_id": draft.id}
