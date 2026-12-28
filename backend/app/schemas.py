from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


CategoryType = Literal["personal", "hackers_unity", "business_sponsorship", "newsletter_noise", "other"]
PriorityType = Literal["urgent", "high", "normal", "low"]
AIProviderType = Literal["gemini", "openai"]


class EmailIngestRequest(BaseModel):
    external_id: str | None = None
    thread_id: str | None = None
    provider: str = "gmail"
    sender_name: str | None = None
    sender_email: str
    recipient_email: str | None = None
    subject: str
    snippet: str | None = None
    body_text: str
    body_html: str | None = None
    received_at: datetime | None = None
    source: str = "n8n_webhook"
    ai_provider: AIProviderType | None = None


class SimulateEmailRequest(BaseModel):
    preset: Literal["sponsorship", "hackers_unity", "personal", "urgent_speaker", "newsletter"] | None = None
    sender_name: str | None = None
    sender_email: str | None = None
    subject: str | None = None
    body_text: str | None = None
    ai_provider: AIProviderType | None = None


class DraftRead(BaseModel):
    id: int
    email_id: int
    subject: str
    body_text: str
    ai_provider: str
    ai_model: str | None
    tone: str
    rationale: str | None
    status: str
    gmail_draft_id: str | None
    sent_message_id: str | None
    reviewed_by: str | None
    review_notes: str | None
    edited_by_human: bool
    version: int
    approved_at: datetime | None
    sent_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FollowUpRead(BaseModel):
    id: int
    email_id: int
    title: str
    reason: str | None
    due_at: datetime
    status: str
    reminder_draft: str | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EmailRead(BaseModel):
    id: int
    external_id: str | None
    thread_id: str | None
    provider: str
    sender_name: str | None
    sender_email: str
    recipient_email: str | None
    subject: str
    snippet: str | None
    body_text: str
    received_at: datetime
    category: str
    intent: str
    priority: str
    priority_score: int
    priority_reasons: list[str]
    confidence: float
    requires_reply: bool
    ai_summary: str | None
    tags: list[str]
    status: str
    source: str
    created_at: datetime
    updated_at: datetime
    drafts: list[DraftRead] = Field(default_factory=list)
    follow_ups: list[FollowUpRead] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class DraftUpdateRequest(BaseModel):
    subject: str | None = None
    body_text: str | None = None
    review_notes: str | None = None


class DraftRegenerateRequest(BaseModel):
    ai_provider: AIProviderType | None = None
    instruction: str | None = None
    tone: str | None = None


class DraftApproveSendRequest(BaseModel):
    subject: str | None = None
    body_text: str | None = None
    reviewed_by: str = "Owner"
    review_notes: str | None = None
    schedule_followup_hours: int | None = None
    save_draft_only: bool = False


class DraftRejectRequest(BaseModel):
    reviewed_by: str = "Owner"
    review_notes: str | None = None
    archive_email: bool = True


class EmailCategoryOverrideRequest(BaseModel):
    category: CategoryType | None = None
    priority: PriorityType | None = None
    requires_reply: bool | None = None


class FollowUpCreateRequest(BaseModel):
    email_id: int
    title: str
    reason: str | None = None
    due_in_hours: int = 48


class FollowUpActionRequest(BaseModel):
    snooze_hours: int | None = None
    ai_provider: AIProviderType | None = None


class AutomationLogRead(BaseModel):
    id: int
    email_id: int | None
    draft_id: int | None
    module: str
    action: str
    status: str
    details: dict[str, Any]
    message: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AutomationRuleCreate(BaseModel):
    name: str
    category: CategoryType
    match_sender_pattern: str | None = None
    match_subject_keywords: list[str] = Field(default_factory=list)
    target_priority: PriorityType | None = None
    requires_manual_approval: bool = True
    auto_schedule_followup_hours: int | None = None
    custom_reply_instruction: str | None = None
    enabled: bool = True


class AutomationRuleRead(BaseModel):
    id: int
    name: str
    category: str
    match_sender_pattern: str | None
    match_subject_keywords: list[str]
    target_priority: str | None
    requires_manual_approval: bool
    auto_schedule_followup_hours: int | None
    custom_reply_instruction: str | None
    enabled: bool

    model_config = {"from_attributes": True}


class SettingsUpdateRequest(BaseModel):
    default_ai_provider: AIProviderType | None = None
    gemini_model: str | None = None
    openai_model: str | None = None
    category_personas: dict[str, str] | None = None
    vip_domains_and_senders: list[str] | None = None
    followup_default_hours: dict[str, int] | None = None


class AnalyticsOverview(BaseModel):
    total_emails: int
    pending_approval_count: int
    urgent_or_high_count: int
    sent_count: int
    rejected_or_archived_count: int
    due_followups_count: int
    pending_followups_count: int
    approval_rate: float
    avg_confidence: float
    by_category: dict[str, int]
    by_priority: dict[str, int]
    by_status: dict[str, int]
    automation_level: str
    active_ai_provider: str
    gmail_connected: bool
    gmail_account: str | None
    connector_type: str | None = None


class ImapConnectorRequest(BaseModel):
    preset: Literal["gmail_imap", "outlook_imap", "yahoo_imap", "custom_imap"] = "gmail_imap"
    email: str
    password: str
    imap_host: str | None = None
    imap_port: int = 993
    smtp_host: str | None = None
    smtp_port: int = 587


class GmailOAuthConfigRequest(BaseModel):
    client_id: str
    client_secret: str
