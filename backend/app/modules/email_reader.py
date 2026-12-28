from __future__ import annotations

import base64
import email.utils
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import OAuthCredential
from app.schemas import EmailIngestRequest, SimulateEmailRequest


GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
]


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


def get_gmail_client_config() -> dict[str, Any]:
    settings = get_settings()
    if not settings.gmail_oauth_configured:
        raise RuntimeError("GMAIL_CLIENT_ID and GMAIL_CLIENT_SECRET must be set in .env to connect Gmail.")
    return {
        "web": {
            "client_id": settings.gmail_client_id,
            "client_secret": settings.gmail_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.gmail_redirect_uri],
        }
    }


def create_gmail_auth_url(state: str = "mail-automation-oauth") -> str:
    from google_auth_oauthlib.flow import Flow

    settings = get_settings()
    flow = Flow.from_client_config(
        get_gmail_client_config(),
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
        get_gmail_client_config(),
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
        import re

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
        raise RuntimeError("Gmail account is not connected yet.")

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
