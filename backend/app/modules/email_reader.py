from __future__ import annotations

import base64
import email
import email.header
import email.utils
import imaplib
import re
import smtplib
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AutomationSetting, OAuthCredential
from app.schemas import EmailIngestRequest, SimulateEmailRequest


GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
]

IMAP_PRESETS: dict[str, dict[str, Any]] = {
    "gmail_imap": {
        "label": "Gmail (App Password)",
        "imap_host": "imap.gmail.com",
        "imap_port": 993,
        "smtp_host": "smtp.gmail.com",
        "smtp_port": 587,
    },
    "outlook_imap": {
        "label": "Outlook / Microsoft 365",
        "imap_host": "outlook.office365.com",
        "imap_port": 993,
        "smtp_host": "smtp.office365.com",
        "smtp_port": 587,
    },
    "yahoo_imap": {
        "label": "Yahoo Mail",
        "imap_host": "imap.mail.yahoo.com",
        "imap_port": 993,
        "smtp_host": "smtp.mail.yahoo.com",
        "smtp_port": 587,
    },
}


SIMULATION_PRESETS: dict[str, dict[str, str]] = {
    "sponsorship": {
        "sender_name": "Ananya Verma",
        "sender_email": "ananya.verma@cloudscale-dev.io",
        "subject": "Sponsorship Inquiry for Hacker's Unity 2027 Flagship Hackathon",
        "body_text": (
            "Hi Team,\n\n"
            "We loved seeing the turnout from your last hackathon and would like to explore a Gold or Title "
            "sponsorship package ($8,000 - $12,000 budget) for the upcoming Hacker's Unity event.\n\n"
            "Could you send over your sponsorship deck, expected participant count, and developer workshop slots? "
            "We need to finalize our Q1 developer marketing budget by Friday.\n\n"
            "Best,\nAnanya Verma\nHead of Developer Relations, CloudScale"
        ),
    },
    "hackers_unity": {
        "sender_name": "Rohan Kulkarni",
        "sender_email": "rohan.k@uni-techchapter.org",
        "subject": "Campus Chapter Collaboration + Mentor Nominations for Buildathon",
        "body_text": (
            "Hey Hacker's Unity team!\n\n"
            "Our campus tech chapter has 350+ student builders who want to join Hacker's Unity as a partner chapter "
            "and nominate 4 mentors for the AI & Web3 track. What are the next steps for registration and branding?\n\n"
            "Cheers,\nRohan"
        ),
    },
    "personal": {
        "sender_name": "Kabir Mehta",
        "sender_email": "kabir.mehta99@gmail.com",
        "subject": "Catching up this Saturday evening?",
        "body_text": (
            "Hey! It's been a while since we caught up. Are you free this Saturday around 7 PM for coffee or dinner "
            "near Indiranagar? Let me know what works for you."
        ),
    },
    "urgent_speaker": {
        "sender_name": "Dr. Elena Vance",
        "sender_email": "elena@aifoundry.org",
        "subject": "URGENT: Keynote slide deadline & travel confirmation for tomorrow",
        "body_text": (
            "Hi,\n\n"
            "Tomorrow's opening keynote is at 10:00 AM and I still haven't received the venue check-in pass or AV "
            "requirements. Please confirm ASAP today so I can finalize my travel and deck.\n\n"
            "Thanks,\nDr. Elena Vance"
        ),
    },
    "newsletter": {
        "sender_name": "DevWeekly Digest",
        "sender_email": "noreply@devweekly.example.com",
        "subject": "DevWeekly #412: Top FastAPI & AI Agent Patterns",
        "body_text": (
            "View in browser | Unsubscribe anytime.\n\n"
            "Here is your weekly automated digest of engineering articles, tutorials, and tool releases."
        ),
    },
}


def build_simulation_payload(req: SimulateEmailRequest) -> EmailIngestRequest:
    """Create a realistic incoming email payload for end-to-end testing."""
    preset_key = req.preset or "sponsorship"
    preset = SIMULATION_PRESETS.get(preset_key, SIMULATION_PRESETS["sponsorship"])
    unique_suffix = uuid4().hex[:10]
    return EmailIngestRequest(
        external_id=f"sim-in-{unique_suffix}",
        thread_id=f"sim-thread-{unique_suffix}",
        provider="gmail",
        sender_name=req.sender_name or preset["sender_name"],
        sender_email=req.sender_email or preset["sender_email"],
        recipient_email="me@gmail.com",
        subject=req.subject or preset["subject"],
        snippet=(req.body_text or preset["body_text"])[:140],
        body_text=req.body_text or preset["body_text"],
        received_at=datetime.now(timezone.utc),
        source="manual_simulation",
        ai_provider=req.ai_provider,
    )


def get_gmail_oauth_credentials(db: Session | None = None) -> tuple[str, str]:
    settings = get_settings()
    client_id = settings.gmail_client_id
    client_secret = settings.gmail_client_secret
    if db is not None:
        row = db.get(AutomationSetting, "gmail_oauth_client")
        if row and isinstance(row.value, dict):
            client_id = row.value.get("client_id") or client_id
            client_secret = row.value.get("client_secret") or client_secret
    return client_id, client_secret


def get_gmail_client_config(db: Session | None = None) -> dict[str, Any]:
    settings = get_settings()
    client_id, client_secret = get_gmail_oauth_credentials(db)
    if not (client_id and client_secret):
        raise RuntimeError(
            "Gmail OAuth Client ID and Secret are not configured yet. "
            "Add them in the Mail Connector tab or in .env."
        )
    return {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.gmail_redirect_uri],
        }
    }


def create_gmail_auth_url(db: Session | None = None, state: str = "mail-automation-oauth") -> str:
    from google_auth_oauthlib.flow import Flow

    settings = get_settings()
    flow = Flow.from_client_config(
        get_gmail_client_config(db),
        scopes=GMAIL_SCOPES,
        redirect_uri=settings.gmail_redirect_uri,
    )
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=state,
    )
    return auth_url


def exchange_gmail_code(db: Session, code: str) -> str | None:
    from google_auth_oauthlib.flow import Flow
    from googleapiclient.discovery import build

    settings = get_settings()
    flow = Flow.from_client_config(
        get_gmail_client_config(db),
        scopes=GMAIL_SCOPES,
        redirect_uri=settings.gmail_redirect_uri,
    )
    flow.fetch_token(code=code)
    creds = flow.credentials

    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    profile = service.users().getProfile(userId="me").execute()
    account_email = profile.get("emailAddress")

    token_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes or GMAIL_SCOPES),
    }

    existing = db.get(OAuthCredential, "gmail")
    if existing:
        if not token_data["refresh_token"]:
            token_data["refresh_token"] = existing.token_json.get("refresh_token")
        existing.account_email = account_email
        existing.token_json = token_data
    else:
        db.add(OAuthCredential(provider="gmail", account_email=account_email, token_json=token_data))
    db.commit()
    return account_email


def get_gmail_service(db: Session) -> tuple[Any, str | None] | tuple[None, None]:
    cred_row = db.get(OAuthCredential, "gmail")
    if not cred_row:
        return None, None

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    info = dict(cred_row.token_json)
    creds = Credentials(
        token=info.get("token"),
        refresh_token=info.get("refresh_token"),
        token_uri=info.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=info.get("client_id"),
        client_secret=info.get("client_secret"),
        scopes=info.get("scopes", GMAIL_SCOPES),
    )
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        info["token"] = creds.token
        cred_row.token_json = info
        db.commit()

    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    return service, cred_row.account_email


def _decode_base64url(data: str | None) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def _extract_bodies(payload: dict[str, Any]) -> tuple[str, str | None]:
    plain_parts: list[str] = []
    html_parts: list[str] = []

    def walk(part: dict[str, Any]) -> None:
        mime_type = part.get("mimeType", "")
        body_data = part.get("body", {}).get("data")
        if mime_type == "text/plain" and body_data:
            plain_parts.append(_decode_base64url(body_data))
        elif mime_type == "text/html" and body_data:
            html_parts.append(_decode_base64url(body_data))
        for sub in part.get("parts") or []:
            walk(sub)

    walk(payload)
    body_text = "\n".join(plain_parts).strip()
    body_html = "\n".join(html_parts).strip() or None
    if not body_text and body_html:
        body_text = re.sub(r"<[^>]+>", " ", body_html)
        body_text = re.sub(r"\s+", " ", body_text).strip()
    return body_text, body_html


def fetch_recent_gmail_messages(
    db: Session,
    *,
    max_results: int = 10,
    query: str = "in:inbox -category:promotions -category:social",
) -> list[EmailIngestRequest]:
    """Fetch recent messages from connected Gmail inbox as normalized ingest requests."""
    service, account_email = get_gmail_service(db)
    if service is None:
        raise RuntimeError("Gmail OAuth account is not connected yet.")

    listed = (
        service.users()
        .messages()
        .list(userId="me", q=query, maxResults=max_results)
        .execute()
    )
    messages = listed.get("messages") or []
    results: list[EmailIngestRequest] = []

    for msg_ref in messages:
        msg = service.users().messages().get(userId="me", id=msg_ref["id"], format="full").execute()
        payload = msg.get("payload") or {}
        headers = {h["name"].lower(): h["value"] for h in (payload.get("headers") or [])}

        raw_from = headers.get("from", "unknown@example.com")
        sender_name, sender_email = email.utils.parseaddr(raw_from)
        sender_email = sender_email or raw_from

        raw_date = headers.get("date")
        received_at = datetime.now(timezone.utc)
        if raw_date:
            try:
                parsed_dt = email.utils.parsedate_to_datetime(raw_date)
                if parsed_dt.tzinfo is None:
                    parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
                received_at = parsed_dt
            except Exception:
                pass

        body_text, body_html = _extract_bodies(payload)
        results.append(
            EmailIngestRequest(
                external_id=msg["id"],
                thread_id=msg.get("threadId"),
                provider="gmail",
                sender_name=sender_name or None,
                sender_email=sender_email,
                recipient_email=headers.get("to") or account_email,
                subject=headers.get("subject") or "(No Subject)",
                snippet=msg.get("snippet"),
                body_text=body_text or msg.get("snippet") or "(Empty body)",
                body_html=body_html,
                received_at=received_at,
                source="gmail_api",
            )
        )

    return results


def resolve_imap_smtp_settings(
    *,
    preset: str,
    imap_host: str | None = None,
    imap_port: int = 993,
    smtp_host: str | None = None,
    smtp_port: int = 587,
) -> dict[str, Any]:
    preset_cfg = IMAP_PRESETS.get(preset, {})
    resolved_imap_host = (imap_host or preset_cfg.get("imap_host") or "").strip()
    resolved_smtp_host = (smtp_host or preset_cfg.get("smtp_host") or "").strip()
    if not resolved_imap_host or not resolved_smtp_host:
        raise ValueError("IMAP host and SMTP host are required for custom connectors.")
    return {
        "preset": preset,
        "imap_host": resolved_imap_host,
        "imap_port": int(imap_port or preset_cfg.get("imap_port", 993)),
        "smtp_host": resolved_smtp_host,
        "smtp_port": int(smtp_port or preset_cfg.get("smtp_port", 587)),
    }


def test_imap_smtp_connection(
    *,
    email_address: str,
    password: str,
    preset: str = "gmail_imap",
    imap_host: str | None = None,
    imap_port: int = 993,
    smtp_host: str | None = None,
    smtp_port: int = 587,
) -> dict[str, Any]:
    """Verify both IMAP inbox login and SMTP outbound login."""
    cfg = resolve_imap_smtp_settings(
        preset=preset,
        imap_host=imap_host,
        imap_port=imap_port,
        smtp_host=smtp_host,
        smtp_port=smtp_port,
    )

    inbox_count = 0
    try:
        with imaplib.IMAP4_SSL(cfg["imap_host"], cfg["imap_port"], timeout=12) as imap:
            imap.login(email_address, password)
            status, data = imap.select("INBOX", readonly=True)
            if status == "OK" and data and data[0]:
                inbox_count = int(data[0].decode("utf-8", errors="ignore") or 0)
    except Exception as exc:
        raise RuntimeError(f"IMAP login failed ({cfg['imap_host']}:{cfg['imap_port']}): {exc}") from exc

    try:
        if cfg["smtp_port"] == 465:
            with smtplib.SMTP_SSL(cfg["smtp_host"], cfg["smtp_port"], timeout=12) as smtp:
                smtp.login(email_address, password)
        else:
            with smtplib.SMTP(cfg["smtp_host"], cfg["smtp_port"], timeout=12) as smtp:
                smtp.ehlo()
                smtp.starttls()
                smtp.ehlo()
                smtp.login(email_address, password)
    except Exception as exc:
        raise RuntimeError(f"SMTP login failed ({cfg['smtp_host']}:{cfg['smtp_port']}): {exc}") from exc

    return {"ok": True, "inbox_messages": inbox_count, **cfg}


def save_imap_smtp_connector(
    db: Session,
    *,
    email_address: str,
    password: str,
    preset: str = "gmail_imap",
    imap_host: str | None = None,
    imap_port: int = 993,
    smtp_host: str | None = None,
    smtp_port: int = 587,
) -> dict[str, Any]:
    cfg = resolve_imap_smtp_settings(
        preset=preset,
        imap_host=imap_host,
        imap_port=imap_port,
        smtp_host=smtp_host,
        smtp_port=smtp_port,
    )
    token_data = {
        "email": email_address.strip(),
        "password": password,
        **cfg,
    }
    existing = db.get(OAuthCredential, "imap_smtp")
    if existing:
        existing.account_email = email_address.strip()
        existing.token_json = token_data
    else:
        db.add(OAuthCredential(provider="imap_smtp", account_email=email_address.strip(), token_json=token_data))
    db.commit()
    return {
        "email": email_address.strip(),
        **cfg,
    }


def get_imap_smtp_config(db: Session) -> dict[str, Any] | None:
    row = db.get(OAuthCredential, "imap_smtp")
    if not row or not isinstance(row.token_json, dict):
        return None
    return dict(row.token_json)


def _decode_mime_header(raw_value: str | None) -> str:
    if not raw_value:
        return ""
    parts = email.header.decode_header(raw_value)
    decoded: list[str] = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            decoded.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            decoded.append(chunk)
    return "".join(decoded).strip()


def _extract_stdlib_message_bodies(msg: email.message.Message) -> tuple[str, str | None]:
    plain_parts: list[str] = []
    html_parts: list[str] = []

    if msg.is_multipart():
        for part in msg.walk():
            disposition = str(part.get("Content-Disposition") or "").lower()
            if "attachment" in disposition:
                continue
            ctype = part.get_content_type()
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            text = payload.decode(charset, errors="replace")
            if ctype == "text/plain":
                plain_parts.append(text)
            elif ctype == "text/html":
                html_parts.append(text)
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            text = payload.decode(charset, errors="replace")
            if msg.get_content_type() == "text/html":
                html_parts.append(text)
            else:
                plain_parts.append(text)

    body_text = "\n".join(plain_parts).strip()
    body_html = "\n".join(html_parts).strip() or None
    if not body_text and body_html:
        body_text = re.sub(r"<[^>]+>", " ", body_html)
        body_text = re.sub(r"\s+", " ", body_text).strip()
    return body_text, body_html


def fetch_recent_imap_messages(
    db: Session,
    *,
    max_results: int = 10,
    folder: str = "INBOX",
) -> list[EmailIngestRequest]:
    """Fetch recent messages from connected IMAP inbox as normalized ingest requests."""
    cfg = get_imap_smtp_config(db)
    if not cfg:
        raise RuntimeError("IMAP/SMTP mail connector is not configured yet.")

    results: list[EmailIngestRequest] = []
    with imaplib.IMAP4_SSL(cfg["imap_host"], int(cfg["imap_port"]), timeout=15) as imap:
        imap.login(cfg["email"], cfg["password"])
        status, _ = imap.select(folder, readonly=True)
        if status != "OK":
            raise RuntimeError(f"Could not select IMAP folder '{folder}'.")

        search_status, msg_nums = imap.search(None, "ALL")
        if search_status != "OK" or not msg_nums or not msg_nums[0]:
            return []

        ids = msg_nums[0].split()
        recent_ids = list(reversed(ids[-max_results:]))

        for num in recent_ids:
            fetch_status, fetched = imap.fetch(num, "(RFC822)")
            if fetch_status != "OK" or not fetched:
                continue
            raw_bytes = None
            for part in fetched:
                if isinstance(part, tuple) and len(part) >= 2:
                    raw_bytes = part[1]
                    break
            if not raw_bytes:
                continue

            msg = email.message_from_bytes(raw_bytes)
            raw_from = _decode_mime_header(msg.get("From"))
            sender_name, sender_email = email.utils.parseaddr(raw_from)
            sender_email = sender_email or raw_from or "unknown@example.com"
            subject = _decode_mime_header(msg.get("Subject")) or "(No Subject)"
            message_id = (msg.get("Message-ID") or "").strip() or f"imap-{num.decode('ascii', errors='ignore')}"
            in_reply_to = (msg.get("In-Reply-To") or "").strip() or None

            received_at = datetime.now(timezone.utc)
            raw_date = msg.get("Date")
            if raw_date:
                try:
                    parsed_dt = email.utils.parsedate_to_datetime(raw_date)
                    if parsed_dt.tzinfo is None:
                        parsed_dt = parsed_dt.replace(tzinfo=timezone.utc)
                    received_at = parsed_dt
                except Exception:
                    pass

            body_text, body_html = _extract_stdlib_message_bodies(msg)
            results.append(
                EmailIngestRequest(
                    external_id=message_id,
                    thread_id=in_reply_to or message_id,
                    provider=cfg.get("preset", "imap_smtp"),
                    sender_name=sender_name or None,
                    sender_email=sender_email,
                    recipient_email=_decode_mime_header(msg.get("To")) or cfg["email"],
                    subject=subject,
                    snippet=(body_text or subject)[:160],
                    body_text=body_text or "(Empty body)",
                    body_html=body_html,
                    received_at=received_at,
                    source="imap_sync",
                )
            )

    return results


def fetch_recent_connected_messages(db: Session, *, max_results: int = 10) -> tuple[str, list[EmailIngestRequest]]:
    """Sync messages from whichever real mail connector is active (Gmail OAuth or IMAP/SMTP)."""
    if db.get(OAuthCredential, "gmail") is not None:
        return "gmail_oauth", fetch_recent_gmail_messages(db, max_results=max_results)
    if db.get(OAuthCredential, "imap_smtp") is not None:
        return "imap_smtp", fetch_recent_imap_messages(db, max_results=max_results)
    raise RuntimeError("No mail account connected yet. Open Mail Connector to connect Gmail or IMAP/SMTP.")
