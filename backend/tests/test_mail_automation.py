from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.config import get_settings
from app.models import FollowUp
from app.modules import ai_providers


def test_health_and_default_settings(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["automation_level"] == "manual_approval_all"

    settings_res = client.get("/api/settings")
    assert settings_res.status_code == 200
    cfg = settings_res.json()
    assert cfg["automation_level"] == "manual_approval_all"
    assert cfg["default_ai_provider"] in ("gemini", "openai")
    assert len(cfg["rules"]) >= 3


def test_all_categories_classified_and_staged_for_manual_approval(client: TestClient):
    # 1. Business / Sponsorship -> draft pending manual approval
    spon_res = client.post(
        "/api/emails/ingest",
        json={
            "external_id": "msg-spon-1",
            "sender_name": "Maya Lin",
            "sender_email": "maya@acmesponsors.com",
            "subject": "Urgent Sponsorship Proposal & Tier Pricing Deck",
            "body_text": "We have a $15,000 sponsorship budget and need the deck today.",
            "source": "gmail_api",
        },
    )
    assert spon_res.status_code == 200
    spon = spon_res.json()
    assert spon["category"] == "business_sponsorship"
    assert spon["priority"] in ("high", "urgent")
    assert spon["status"] == "pending_approval"
    assert len(spon["drafts"]) == 1
    assert spon["drafts"][0]["status"] == "pending_approval"

    # 2. Hacker's Unity -> draft pending manual approval
    hu_res = client.post(
        "/api/emails/ingest",
        json={
            "external_id": "msg-hu-1",
            "sender_name": "Arjun Nair",
            "sender_email": "arjun@techclub.edu",
            "subject": "Hacker's Unity Campus Hackathon Speaker & Mentor Plan",
            "body_text": "Our campus chapter wants to partner for the Hacker's Unity workshop.",
            "source": "gmail_api",
        },
    )
    assert hu_res.status_code == 200
    hu = hu_res.json()
    assert hu["category"] == "hackers_unity"
    assert hu["status"] == "pending_approval"
    assert len(hu["drafts"]) == 1

    # 3. Personal -> draft pending manual approval
    per_res = client.post(
        "/api/emails/ingest",
        json={
            "external_id": "msg-per-1",
            "sender_name": "Kabir",
            "sender_email": "kabir@gmail.com",
            "subject": "Dinner catch up this weekend?",
            "body_text": "Hey, how are you? Free for dinner this Saturday?",
            "source": "gmail_api",
        },
    )
    assert per_res.status_code == 200
    per = per_res.json()
    assert per["category"] == "personal"
    assert per["status"] == "pending_approval"

    # 4. Newsletter / no-reply -> no draft generated
    news_res = client.post(
        "/api/emails/ingest",
        json={
            "external_id": "msg-news-1",
            "sender_name": "Digest",
            "sender_email": "noreply@digest.example.com",
            "subject": "Weekly Digest #12",
            "body_text": "Weekly digest roundup. Unsubscribe anytime.",
            "source": "gmail_api",
        },
    )
    assert news_res.status_code == 200
    news = news_res.json()
    assert news["category"] == "newsletter_noise"
    assert news["requires_reply"] is False
    assert news["status"] == "no_reply_needed"
    assert len(news["drafts"]) == 0


def test_manual_approval_edit_regenerate_send_and_double_send_guard(client: TestClient):
    sim = client.post("/api/emails/simulate", json={"preset": "sponsorship"}).json()
    draft_id = sim["drafts"][0]["id"]

    # Edit draft without sending
    patch_res = client.patch(
        f"/api/drafts/{draft_id}",
        json={"body_text": "Edited body awaiting final send.", "review_notes": "Checked budget tier"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["edited_by_human"] is True
    assert patch_res.json()["status"] == "pending_approval"

    # Regenerate creates v2 and supersedes v1
    regen_res = client.post(
        f"/api/drafts/{draft_id}/regenerate",
        json={"instruction": "Keep it under 4 sentences and mention Q1 deck."},
    )
    assert regen_res.status_code == 200
    v2 = regen_res.json()
    assert v2["version"] == 2
    assert v2["status"] == "pending_approval"

    # Save to Gmail Draft only
    save_res = client.post(
        f"/api/drafts/{v2['id']}/approve-send",
        json={"reviewed_by": "Shrey", "save_draft_only": True},
    )
    assert save_res.status_code == 200
    assert save_res.json()["draft"]["status"] == "saved_to_gmail"

    # Approve and send + schedule follow-up
    send_res = client.post(
        f"/api/drafts/{v2['id']}/approve-send",
        json={
            "reviewed_by": "Shrey",
            "body_text": "Hi Ananya, attached is our Gold Tier deck. Let's chat Thursday!",
            "schedule_followup_hours": 48,
            "save_draft_only": False,
        },
    )
    assert send_res.status_code == 200
    sent_payload = send_res.json()
    assert sent_payload["draft"]["status"] == "sent"
    assert sent_payload["draft"]["edited_by_human"] is True
    assert sent_payload["followup_id"] is not None

    # Double-send protection
    dup_res = client.post(f"/api/drafts/{v2['id']}/approve-send", json={"reviewed_by": "Shrey"})
    assert dup_res.status_code == 400


def test_reject_draft_archives_email(client: TestClient):
    sim = client.post("/api/emails/simulate", json={"preset": "personal"}).json()
    draft_id = sim["drafts"][0]["id"]

    rej = client.post(
        f"/api/drafts/{draft_id}/reject",
        json={"reviewed_by": "Shrey", "review_notes": "Will reply on WhatsApp", "archive_email": True},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"
    assert rej.json()["email_status"] == "archived"


def test_llm_provider_switching_gemini_and_openai(client: TestClient, monkeypatch):
    def fake_gemini(*, prompt, system_prompt, api_key, model, json_mode=False, timeout=30.0):
        if json_mode and '"category"' in system_prompt:
            return '{"category":"hackers_unity","intent":"hackathon_partner","confidence":0.96,"requires_reply":true,"ai_summary":"Partner request from Gemini","tags":["hackathon"]}'
        return '{"subject":"Re: Partnership","body_text":"Gemini generated draft for review.","tone":"collaborative","rationale":"Addressed partner details"}'

    def fake_openai(*, prompt, system_prompt, api_key, model, json_mode=False, timeout=30.0):
        if json_mode and '"category"' in system_prompt:
            return '{"category":"business_sponsorship","intent":"sponsorship_tier","confidence":0.95,"requires_reply":true,"ai_summary":"Sponsorship request from OpenAI","tags":["sponsor"]}'
        return '{"subject":"Re: Sponsorship","body_text":"OpenAI generated draft for review.","tone":"executive","rationale":"Proposed discovery call"}'

    cfg = get_settings()
    monkeypatch.setattr(cfg, "gemini_api_key", "test-gemini-key")
    monkeypatch.setattr(cfg, "openai_api_key", "test-openai-key")
    monkeypatch.setattr(ai_providers, "call_gemini", fake_gemini)
    monkeypatch.setattr(ai_providers, "call_openai", fake_openai)

    res_gemini = client.post(
        "/api/emails/ingest",
        json={
            "external_id": "llm-gem-1",
            "sender_email": "partner@community.org",
            "subject": "Hackathon collaboration",
            "body_text": "Let's co-host a hackathon.",
            "ai_provider": "gemini",
        },
    )
    assert res_gemini.status_code == 200
    assert res_gemini.json()["drafts"][0]["ai_provider"] == "gemini"
    assert "Gemini generated draft" in res_gemini.json()["drafts"][0]["body_text"]

    # Switch default provider to OpenAI
    upd = client.put("/api/settings", json={"default_ai_provider": "openai"})
    assert upd.status_code == 200
    assert upd.json()["default_ai_provider"] == "openai"

    res_openai = client.post(
        "/api/emails/ingest",
        json={
            "external_id": "llm-oai-1",
            "sender_email": "brand@enterprise.com",
            "subject": "Sponsorship tiers",
            "body_text": "Send us your sponsorship proposal.",
        },
    )
    assert res_openai.status_code == 200
    assert res_openai.json()["drafts"][0]["ai_provider"] == "openai"
    assert "OpenAI generated draft" in res_openai.json()["drafts"][0]["body_text"]


def test_n8n_webhook_deduplication_and_secret_check(client: TestClient, monkeypatch):
    cfg = get_settings()
    monkeypatch.setattr(cfg, "n8n_webhook_secret", "super-secret-n8n")

    payload = {
        "external_id": "n8n-gmail-999",
        "thread_id": "n8n-thread-999",
        "sender_name": "Sponsor Lead",
        "sender_email": "lead@brand.io",
        "subject": "Sponsorship Deck Request",
        "body_text": "Can we sponsor Hacker's Unity?",
        "source": "n8n_webhook",
    }

    unauthorized = client.post("/api/n8n/process-email", json=payload)
    assert unauthorized.status_code == 401

    first = client.post("/api/n8n/process-email", json=payload, headers={"X-N8N-Secret": "super-secret-n8n"})
    assert first.status_code == 200
    assert first.json()["created"] is True
    assert first.json()["automation_action"] == "manual_review_required"

    second = client.post("/api/n8n/process-email", json=payload, headers={"X-N8N-Secret": "super-secret-n8n"})
    assert second.status_code == 200
    assert second.json()["created"] is False

    pending = client.get("/api/n8n/pending-approvals", headers={"X-N8N-Secret": "super-secret-n8n"})
    assert pending.status_code == 200
    assert len(pending.json()) == 1


def test_followup_lifecycle_and_analytics(client: TestClient, test_db_session):
    em = client.post("/api/emails/simulate", json={"preset": "hackers_unity"}).json()
    fu_res = client.post(
        "/api/followups",
        json={"email_id": em["id"], "title": "Check chapter onboarding", "reason": "Waiting on mentor list", "due_in_hours": 1},
    )
    assert fu_res.status_code == 200
    fu_id = fu_res.json()["id"]

    # Force due_at into the past so /due returns it
    fu_row = test_db_session.get(FollowUp, fu_id)
    fu_row.due_at = datetime.now(timezone.utc) - timedelta(hours=2)
    test_db_session.commit()

    due = client.get("/api/followups/due")
    assert due.status_code == 200
    assert any(item["id"] == fu_id for item in due.json())

    draft_res = client.post(f"/api/followups/{fu_id}/generate-draft", json={})
    assert draft_res.status_code == 200
    assert draft_res.json()["reminder_draft"]

    done_res = client.post(f"/api/followups/{fu_id}/complete")
    assert done_res.status_code == 200
    assert done_res.json()["status"] == "completed"

    overview = client.get("/api/analytics/overview").json()
    assert overview["total_emails"] >= 1
    assert overview["pending_approval_count"] >= 1

    logs = client.get("/api/analytics/logs").json()
    assert len(logs) >= 3


def test_mail_connectors_imap_smtp_and_oauth_config(client: TestClient, monkeypatch):
    import imaplib
    import smtplib

    sent_messages = []

    raw_sample_email = (
        b"From: Sponsor Contact <sponsor@example.org>\r\n"
        b"To: owner@gmail.com\r\n"
        b"Subject: Sponsorship Deck Inquiry\r\n"
        b"Message-ID: <imap-test-001@example.org>\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n"
        b"\r\n"
        b"Hi, please share your sponsorship deck and pricing tiers.\r\n"
    )

    class FakeIMAP:
        def __init__(self, host, port, timeout=12):
            self.host = host

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def login(self, user, password):
            return ("OK", [b"Logged in"])

        def select(self, mailbox="INBOX", readonly=True):
            return ("OK", [b"1"])

        def search(self, charset, *criteria):
            return ("OK", [b"1"])

        def fetch(self, num, parts):
            return ("OK", [(b"1 (RFC822 {200})", raw_sample_email)])

        def append(self, folder, flags, date_time, message):
            return ("OK", [b"Appended"])

    class FakeSMTP:
        def __init__(self, host, port, timeout=12):
            self.host = host

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            return (250, b"OK")

        def starttls(self):
            return (220, b"Ready")

        def login(self, user, password):
            return (235, b"Auth ok")

        def send_message(self, msg):
            sent_messages.append(msg)
            return {}

    monkeypatch.setattr(imaplib, "IMAP4_SSL", FakeIMAP)
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    # 1. Configure Gmail OAuth client via UI endpoint
    oauth_cfg = client.post(
        "/api/connectors/gmail-oauth/config",
        json={"client_id": "123456-test.apps.googleusercontent.com", "client_secret": "test-secret-xyz"},
    )
    assert oauth_cfg.status_code == 200
    assert oauth_cfg.json()["configured"] is True

    gmail_st = client.get("/api/gmail/status").json()
    assert gmail_st["oauth_configured"] is True

    # 2. Connect IMAP/SMTP connector
    conn_res = client.post(
        "/api/connectors/imap/connect",
        json={
            "preset": "gmail_imap",
            "email": "owner@gmail.com",
            "password": "abcd efgh ijkl mnop",
        },
    )
    assert conn_res.status_code == 200
    assert conn_res.json()["connected"] is True
    assert conn_res.json()["inbox_messages"] == 1

    st = client.get("/api/connectors/status").json()
    assert st["connected"] is True
    assert st["active_type"] == "imap_smtp"
    assert st["account_email"] == "owner@gmail.com"
    assert "password" not in str(st)

    # 3. Sync inbox via IMAP
    sync_res = client.post("/api/connectors/sync")
    assert sync_res.status_code == 200
    assert sync_res.json()["connector_type"] == "imap_smtp"
    assert sync_res.json()["new_emails"] == 1
    ingested_id = sync_res.json()["ingested_email_ids"][0]

    # Second sync deduplicates
    sync_dup = client.post("/api/connectors/sync")
    assert sync_dup.status_code == 200
    assert sync_dup.json()["skipped_duplicates"] == 1

    # 4. Approve and send via SMTP
    email_detail = client.get(f"/api/emails/{ingested_id}").json()
    draft_id = email_detail["drafts"][0]["id"]
    send_res = client.post(f"/api/drafts/{draft_id}/approve-send", json={"reviewed_by": "Owner"})
    assert send_res.status_code == 200
    assert send_res.json()["execution_mode"] == "smtp"
    assert len(sent_messages) == 1
    assert sent_messages[0]["To"] == "sponsor@example.org"
    assert sent_messages[0]["In-Reply-To"] == "<imap-test-001@example.org>"

    # 5. Disconnect IMAP connector
    disc = client.post("/api/connectors/imap/disconnect")
    assert disc.status_code == 200
    assert client.get("/api/connectors/status").json()["connected"] is False
