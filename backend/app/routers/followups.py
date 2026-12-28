from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Email, FollowUp
from app.modules.followup_manager import (
    attach_reminder_draft,
    complete_followup,
    dismiss_followup,
    list_due_followups,
    schedule_followup,
    snooze_followup,
)
from app.modules.pipeline import get_runtime_settings, record_log
from app.schemas import FollowUpActionRequest, FollowUpCreateRequest, FollowUpRead


router = APIRouter(prefix="/api/followups", tags=["Follow-up Manager"])


def _serialize_followup(fu: FollowUp) -> dict:
    data = FollowUpRead.model_validate(fu).model_dump()
    if fu.email:
        data["email"] = {
            "id": fu.email.id,
            "sender_name": fu.email.sender_name,
            "sender_email": fu.email.sender_email,
            "subject": fu.email.subject,
            "category": fu.email.category,
            "priority": fu.email.priority,
        }
    return data


@router.get("")
def get_followups(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(FollowUp).options(joinedload(FollowUp.email))
    if status and status != "all":
        q = q.filter(FollowUp.status == status)
    items = q.order_by(FollowUp.due_at.asc()).all()
    return [_serialize_followup(item) for item in items]


@router.get("/due")
def get_due_followups(db: Session = Depends(get_db)):
    items = list_due_followups(db)
    return [_serialize_followup(item) for item in items]


@router.post("")
def create_followup(payload: FollowUpCreateRequest, db: Session = Depends(get_db)):
    email_obj = db.get(Email, payload.email_id)
    if not email_obj:
        raise HTTPException(status_code=404, detail="Email not found.")
    fu = schedule_followup(
        db,
        email_obj=email_obj,
        title=payload.title,
        reason=payload.reason,
        due_in_hours=payload.due_in_hours,
    )
    record_log(
        db,
        module="followup_manager",
        action="followup_created",
        email_id=email_obj.id,
        message=f"Follow-up scheduled: {fu.title}",
    )
    return _serialize_followup(fu)


@router.post("/{followup_id}/complete")
def mark_followup_complete(followup_id: int, db: Session = Depends(get_db)):
    fu = db.get(FollowUp, followup_id)
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    complete_followup(db, fu)
    record_log(
        db,
        module="followup_manager",
        action="followup_completed",
        email_id=fu.email_id,
        message=f"Marked follow-up #{fu.id} completed.",
    )
    return _serialize_followup(fu)


@router.post("/{followup_id}/dismiss")
def mark_followup_dismissed(followup_id: int, db: Session = Depends(get_db)):
    fu = db.get(FollowUp, followup_id)
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    dismiss_followup(db, fu)
    return _serialize_followup(fu)


@router.post("/{followup_id}/snooze")
def snooze_followup_item(followup_id: int, payload: FollowUpActionRequest, db: Session = Depends(get_db)):
    fu = db.get(FollowUp, followup_id)
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    snooze_followup(db, fu, hours=payload.snooze_hours or 24)
    record_log(
        db,
        module="followup_manager",
        action="followup_snoozed",
        email_id=fu.email_id,
        message=f"Snoozed follow-up #{fu.id} by {payload.snooze_hours or 24}h.",
    )
    return _serialize_followup(fu)


@router.post("/{followup_id}/generate-draft")
def generate_followup_draft_endpoint(followup_id: int, payload: FollowUpActionRequest, db: Session = Depends(get_db)):
    fu = db.get(FollowUp, followup_id)
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    cfg = get_runtime_settings(db)
    attach_reminder_draft(
        db,
        followup=fu,
        preferred_provider=payload.ai_provider or cfg["default_ai_provider"],
        gemini_model=cfg["gemini_model"],
        openai_model=cfg["openai_model"],
    )
    record_log(
        db,
        module="followup_manager",
        action="followup_draft_generated",
        email_id=fu.email_id,
        message=f"Generated follow-up reminder draft for follow-up #{fu.id}.",
    )
    return _serialize_followup(fu)
