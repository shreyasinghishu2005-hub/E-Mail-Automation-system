from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Email(Base):
    """Incoming email ingested from Gmail API, n8n webhook, or simulation."""

    __tablename__ = "emails"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    external_id: Mapped[str | None] = mapped_column(String(255), unique=True, index=True, nullable=True)
    thread_id: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    provider: Mapped[str] = mapped_column(String(50), default="gmail", nullable=False)
    sender_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sender_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    recipient_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    body_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Classification & Priority Manager fields
    category: Mapped[str] = mapped_column(String(50), default="other", index=True, nullable=False)
    intent: Mapped[str] = mapped_column(String(100), default="general_inquiry", nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="normal", index=True, nullable=False)
    priority_score: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    priority_reasons: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    requires_reply: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)

    # Lifecycle status: new, classified, pending_approval, approved, sent, draft_saved_gmail, archived, no_reply_needed
    status: Mapped[str] = mapped_column(String(50), default="new", index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="gmail_api", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    drafts: Mapped[list[EmailDraft]] = relationship(
        "EmailDraft", back_populates="email", cascade="all, delete-orphan", order_by="EmailDraft.version.desc()"
    )
    follow_ups: Mapped[list[FollowUp]] = relationship(
        "FollowUp", back_populates="email", cascade="all, delete-orphan", order_by="FollowUp.due_at.asc()"
    )
    logs: Mapped[list[AutomationLog]] = relationship("AutomationLog", back_populates="email")


class EmailDraft(Base):
    """AI-generated reply awaiting mandatory human review before sending."""

    __tablename__ = "email_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email_id: Mapped[int] = mapped_column(ForeignKey("emails.id", ondelete="CASCADE"), index=True, nullable=False)
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(50), default="gemini", nullable=False)
    ai_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tone: Mapped[str] = mapped_column(String(100), default="professional", nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Status: pending_approval, approved, sent, rejected, superseded, saved_to_gmail
    status: Mapped[str] = mapped_column(String(50), default="pending_approval", index=True, nullable=False)
    gmail_draft_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sent_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    edited_by_human: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    email: Mapped[Email] = relationship("Email", back_populates="drafts")


class FollowUp(Base):
    """Scheduled follow-up reminder managed by the Follow-up Manager."""

    __tablename__ = "follow_ups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email_id: Mapped[int] = mapped_column(ForeignKey("emails.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending", index=True, nullable=False)
    reminder_draft: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    email: Mapped[Email] = relationship("Email", back_populates="follow_ups")


class AutomationLog(Base):
    """Audit trail across Email Reader, Classifier, Priority, AI Generator, Sender, and Follow-ups."""

    __tablename__ = "automation_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email_id: Mapped[int | None] = mapped_column(ForeignKey("emails.id", ondelete="SET NULL"), index=True, nullable=True)
    draft_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    module: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="success", nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)

    email: Mapped[Email | None] = relationship("Email", back_populates="logs")


class AutomationSetting(Base):
    """Key-value configuration persisted for AI provider, personas, and policy."""

    __tablename__ = "automation_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON, nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class AutomationRule(Base):
    """Category and keyword rules controlling priority, personas, and follow-up timing."""

    __tablename__ = "automation_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    match_sender_pattern: Mapped[str | None] = mapped_column(String(255), nullable=True)
    match_subject_keywords: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    target_priority: Mapped[str | None] = mapped_column(String(20), nullable=True)
    requires_manual_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    auto_schedule_followup_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    custom_reply_instruction: Mapped[str | None] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class OAuthCredential(Base):
    """Stored Gmail OAuth2 tokens."""

    __tablename__ = "oauth_credentials"

    provider: Mapped[str] = mapped_column(String(50), primary_key=True)
    account_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    token_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
