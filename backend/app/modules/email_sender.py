from __future__ import annotations

import base64
import imaplib
import smtplib
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.message import EmailMessage
from email.utils import make_msgid
from uuid import uuid4

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Email, EmailDraft
from app.modules.email_reader import get_gmail_service, get_imap_smtp_config


@dataclass
class SendExecutionResult:
    mode: str  # "gmail_api" | "smtp" | "imap_draft" | "simulation"
    gmail_draft_id: str | None = None
    sent_message_id: str | None = None


def _build_email_message(
    *,
    to_email: str,
    subject: str,
    body_text: str,
    from_email: str | None = None,
    thread_message_id: str | None = None,
) -> EmailMessage:
    msg = EmailMessage()
    msg["To"] = to_email
    if from_email:
        msg["From"] = from_email
    msg["Subject"] = subject
    msg["Message-ID"] = make_msgid()
    if thread_message_id and not thread_message_id.startswith("sim-"):
        ref_id = thread_message_id if thread_message_id.startswith("<") else f"<{thread_message_id}>"
        msg["In-Reply-To"] = ref_id
        msg["References"] = ref_id
    msg.set_content(body_text)
    return msg


def _build_mime_raw(msg: EmailMessage) -> str:
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")


def _send_via_smtp(cfg: dict, msg: EmailMessage) -> str:
    port = int(cfg["smtp_port"])
    if port == 465:
        with smtplib.SMTP_SSL(cfg["smtp_host"], port, timeout=15) as smtp:
            smtp.login(cfg["email"], cfg["password"])
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(cfg["smtp_host"], port, timeout=15) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            smtp.login(cfg["email"], cfg["password"])
            smtp.send_message(msg)
    return str(msg["Message-ID"])


def _save_imap_draft(cfg: dict, msg: EmailMessage) -> str:
    raw = msg.as_bytes()
    with imaplib.IMAP4_SSL(cfg["imap_host"], int(cfg["imap_port"]), timeout=15) as imap:
        imap.login(cfg["email"], cfg["password"])
        for folder in ("[Gmail]/Drafts", "Drafts", "INBOX.Drafts"):
            status, _ = imap.append(folder, "\\Draft", imaplib.Time2Internaldate(time.time()), raw)
            if status == "OK":
                return f"imap-draft-{uuid4().hex[:10]}"
    return f"imap-draft-local-{uuid4().hex[:10]}"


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
    Enforces manual human approval before sending or saving to Drafts.
    Supports Gmail OAuth2 API, IMAP/SMTP Mail Connector, and Simulation Mode.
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
    imap_cfg = get_imap_smtp_config(db) if service is None else None

    if service is None and imap_cfg is None and not settings.gmail_simulation_mode:
        raise RuntimeError(
            "No mail account is connected and GMAIL_SIMULATION_MODE is disabled. "
            "Connect Gmail or IMAP/SMTP in Mail Connectors before sending."
        )

    from_addr = account_email or (imap_cfg["email"] if imap_cfg else None)
    thread_ref = email_obj.external_id if (email_obj.external_id and "@" in email_obj.external_id) else None
    mime_msg = _build_email_message(
        to_email=email_obj.sender_email,
        subject=draft.subject,
        body_text=draft.body_text,
        from_email=from_addr,
        thread_message_id=thread_ref,
    )
    raw_encoded = _build_mime_raw(mime_msg)

    if save_draft_only:
        if service is not None:
            payload: dict = {"message": {"raw": raw_encoded}}
            if email_obj.thread_id and not email_obj.thread_id.startswith("sim-"):
                payload["message"]["threadId"] = email_obj.thread_id
            created = service.users().drafts().create(userId="me", body=payload).execute()
            gmail_draft_id = created.get("id")
            mode = "gmail_api"
        elif imap_cfg is not None:
            gmail_draft_id = _save_imap_draft(imap_cfg, mime_msg)
            mode = "imap_draft"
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
    elif imap_cfg is not None:
        sent_message_id = _send_via_smtp(imap_cfg, mime_msg)
        mode = "smtp"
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
