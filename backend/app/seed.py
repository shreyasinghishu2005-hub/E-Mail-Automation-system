from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AutomationRule, AutomationSetting, Email
from app.modules.ai_response_generator import DEFAULT_CATEGORY_PERSONAS
from app.modules.followup_manager import DEFAULT_FOLLOWUP_HOURS, schedule_followup
from app.modules.pipeline import process_incoming_email
from app.schemas import EmailIngestRequest


def seed_defaults(db: Session) -> None:
    """Seed initial settings and starter rules if missing."""
    env = get_settings()
    defaults = [
        ("default_ai_provider", env.default_ai_provider, "Primary LLM provider (gemini or openai)"),
        ("gemini_model", env.gemini_model, "Google Gemini model identifier"),
        ("openai_model", env.openai_model, "OpenAI model identifier"),
        ("category_personas", DEFAULT_CATEGORY_PERSONAS, "Reply tone and instructions per email category"),
        ("vip_domains_and_senders", ["@cloudscale-dev.io", "@aifoundry.org"], "VIP domains or emails escalated in priority"),
        ("followup_default_hours", DEFAULT_FOLLOWUP_HOURS, "Default follow-up delay in hours by priority"),
    ]
    for key, value, description in defaults:
        if db.get(AutomationSetting, key) is None:
            db.add(AutomationSetting(key=key, value=value, description=description))

    if db.query(AutomationRule).count() == 0:
        db.add_all(
            [
                AutomationRule(
                    name="Business & Sponsorship Inquiries",
                    category="business_sponsorship",
                    match_subject_keywords=["sponsor", "sponsorship", "partnership", "deck", "tier", "contract"],
                    target_priority="high",
                    requires_manual_approval=True,
                    auto_schedule_followup_hours=48,
                    custom_reply_instruction="Mention our sponsorship tiers and propose a 15-minute discovery call.",
                    enabled=True,
                ),
                AutomationRule(
                    name="Hacker's Unity Speakers & Chapters",
                    category="hackers_unity",
                    match_subject_keywords=["speaker", "keynote", "mentor", "chapter", "hackathon", "buildathon"],
                    target_priority="high",
                    requires_manual_approval=True,
                    auto_schedule_followup_hours=24,
                    custom_reply_instruction="Keep the tone collaborative and ask for dates, track preferences, and logistics.",
                    enabled=True,
                ),
                AutomationRule(
                    name="Personal Urgent Follow-ups",
                    category="personal",
                    match_subject_keywords=["urgent", "flight", "tonight", "today", "family"],
                    target_priority="urgent",
                    requires_manual_approval=True,
                    auto_schedule_followup_hours=12,
                    custom_reply_instruction="Respond concisely and warmly with clear availability.",
                    enabled=True,
                ),
            ]
        )
    db.commit()


def seed_demo_emails(db: Session) -> None:
    """Populate realistic sample emails on first run so all views work immediately."""
    if db.query(Email).count() > 0:
        return

    now = datetime.now(timezone.utc)
    samples = [
        EmailIngestRequest(
            external_id="seed-sponsorship-001",
            thread_id="seed-thread-001",
            sender_name="Ananya Verma",
            sender_email="ananya.verma@cloudscale-dev.io",
            subject="Gold Sponsorship Inquiry — Hacker's Unity 2027",
            body_text=(
                "Hi Team,\n\n"
                "We loved your previous developer hackathon and are evaluating a Gold Sponsorship ($10,000 tier) "
                "for Hacker's Unity 2027. Please share your sponsorship deck, booth perks, and expected builder count "
                "before our Friday budget review.\n\nBest,\nAnanya Verma\nHead of DevRel, CloudScale"
            ),
            received_at=now - timedelta(hours=2),
            source="seed",
        ),
        EmailIngestRequest(
            external_id="seed-hu-002",
            thread_id="seed-thread-002",
            sender_name="Rohan Kulkarni",
            sender_email="rohan@campus-hackers.org",
            subject="URGENT: Mentor & Judge Roster Confirmation for Saturday Buildathon",
            body_text=(
                "Hey Hacker's Unity team!\n\n"
                "We have 320 builders confirmed for Saturday's AI Buildathon, and we need final confirmation on "
                "the 4 Hacker's Unity judges and Discord onboarding link today.\n\nThanks!\nRohan"
            ),
            received_at=now - timedelta(hours=4),
            source="seed",
        ),
        EmailIngestRequest(
            external_id="seed-personal-003",
            thread_id="seed-thread-003",
            sender_name="Kabir Mehta",
            sender_email="kabir.mehta99@gmail.com",
            subject="Coffee & dinner catchup this weekend?",
            body_text=(
                "Hey! Are you free this Saturday around 7 PM to catch up over dinner? "
                "Let me know what time works best for you."
            ),
            received_at=now - timedelta(hours=7),
            source="seed",
        ),
        EmailIngestRequest(
            external_id="seed-newsletter-004",
            thread_id="seed-thread-004",
            sender_name="Cloud Digest",
            sender_email="noreply@clouddigest.example.com",
            subject="Weekly Engineering Digest #184",
            body_text="View in browser | Unsubscribe anytime. Weekly roundup of PostgreSQL and FastAPI tips.",
            received_at=now - timedelta(hours=10),
            source="seed",
        ),
    ]

    created_emails: list[Email] = []
    for sample in samples:
        em, _ = process_incoming_email(db, sample)
        created_emails.append(em)

    # Create one overdue follow-up so the Follow-up Manager demonstrates due items right away
    if created_emails:
        fu = schedule_followup(
            db,
            email_obj=created_emails[0],
            title="Send CloudScale sponsorship deck & schedule call",
            reason="Budget review deadline is Friday; follow up if no reply within 24h after sending.",
            due_in_hours=1,
        )
        fu.due_at = now - timedelta(hours=2)
        db.commit()
