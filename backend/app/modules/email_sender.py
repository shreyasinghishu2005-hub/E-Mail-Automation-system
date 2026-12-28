from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from uuid import uuid4

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Email, EmailDraft
from app.modules.email_reader import get_gmail_service


@dataclass
class SendExecutionResult:
    mode: str  # "gmail_api" | "simulation"
    gmail_draft_id: str | None = None
    sent_message_id: str | None = None


def _build_mime_message(
    *,
    to_email: str,
    subject: str,
    body_text: str,
    from_email: str | None = None,
    thread_message_id: str | None = None,
) -> str:
    msg = EmailMessage()
    msg["To"] = to_email
    if from_email:
        msg["From"] = from_email
    msg["Subject"] = subject
    if thread_message_id and not thread_message_id.startswith("sim-"):
        ref_id = thread_message_id if thread_message_id.startswith("<") else f"<{thread_message_id}>"
        msg["In-Reply-To"] = ref_id
        msg["References"] = ref_id
    msg.set_content(body_text)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")


def approve_and_execute_draft(
    db: Session,
    *,
    draft: EmailDraft,
    email_obj: Email,
    edited_subject: str | None = None,
    edited_body: str | None = None,
    reviewed_by: str = "Owner",
    review_notes: str | None = None,
    save_draft_only: bool = False,
) -> SendExecutionResult:
    """
    Enforces manual human approval before sending or saving to Gmail Drafts.
    Rejects stale/rejected/already-sent drafts to prevent duplicate outbound mail.
    """
    if draft.status in {"sent", "rejected", "superseded"}:
        raise ValueError(f"Draft #{draft.id} cannot be approved because its status is '{draft.status}'.")

    if edited_subject is not None and edited_subject.strip() and edited_subject.strip() != draft.subject:
        draft.subject = edited_subject.strip()
        draft.edited_by_human = True
    if edited_body is not None and edited_body.strip() and edited_body.strip() != draft.body_text:
        draft.body_text = edited_body.strip()
        draft.edited_by_human = True

    now = datetime.now(timezone.utc)
    draft.reviewed_by = reviewed_by
    draft.review_notes = review_notes
    draft.approved_at = now

    settings = get_settings()
    service, account_email = get_gmail_service(db)

    if service is None and not settings.gmail_simulation_mode:
        raise RuntimeError(
            "Gmail OAuth is not connected and GMAIL_SIMULATION_MODE is disabled. "
            "Connect Gmail in Settings before sending."
        )

    raw_encoded = _build_mime_message(
        to_email=email_obj.sender_email,
        subject=draft.subject,
        body_text=draft.body_text,
        from_email=account_email,
    )

    if save_draft_only:
        if service is not None:
            payload: dict = {"message": {"raw": raw_encoded}}
            if email_obj.thread_id and not email_obj.thread_id.startswith("sim-"):
                payload["message"]["threadId"] = email_obj.thread_id
            created = service.users().drafts().create(userId="me", body=payload).execute()
            gmail_draft_id = created.get("id")
            mode = "gmail_api"
        else:
            gmail_draft_id = f"sim-draft-{uuid4().hex[:10]}"
            mode = "simulation"

        draft.gmail_draft_id = gmail_draft_id
        draft.status = "saved_to_gmail"
        email_obj.status = "draft_saved_gmail"
        db.commit()
        return SendExecutionResult(mode=mode, gmail_draft_id=gmail_draft_id)

    # Execute actual send ONLY after explicit approval
    if service is not None:
        payload = {"raw": raw_encoded}
        if email_obj.thread_id and not email_obj.thread_id.startswith("sim-"):
            payload["threadId"] = email_obj.thread_id
        sent = service.users().messages().send(userId="me", body=payload).execute()
        sent_message_id = sent.get("id")
        mode = "gmail_api"
    else:
        sent_message_id = f"sim-sent-{uuid4().hex[:10]}"
        mode = "simulation"

    draft.sent_message_id = sent_message_id
    draft.sent_at = now
    draft.status = "sent"
    email_obj.status = "sent"
    db.commit()
    return SendExecutionResult(mode=mode, sent_message_id=sent_message_id)


def reject_draft(
    db: Session,
    *,
    draft: EmailDraft,
    email_obj: Email,
    reviewed_by: str = "Owner",
    review_notes: str | None = None,
    archive_email: bool = True,
) -> None:
    if draft.status == "sent":
        raise ValueError("Cannot reject a draft that has already been sent.")
    draft.status = "rejected"
    draft.reviewed_by = reviewed_by
    draft.review_notes = review_notes
    if archive_email:
        email_obj.status = "archived"
    db.commit()
