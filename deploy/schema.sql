-- PostgreSQL Reference Schema for Mail Automation System
-- Compatible with PostgreSQL 15+ and Google Cloud SQL for PostgreSQL.
-- Note: FastAPI also auto-creates tables via SQLAlchemy on startup.

CREATE TABLE IF NOT EXISTS emails (
    id SERIAL PRIMARY KEY,
    external_id VARCHAR(255) UNIQUE,
    thread_id VARCHAR(255),
    provider VARCHAR(50) NOT NULL DEFAULT 'gmail',
    sender_name VARCHAR(255),
    sender_email VARCHAR(255) NOT NULL,
    recipient_email VARCHAR(255),
    subject VARCHAR(500) NOT NULL,
    snippet TEXT,
    body_text TEXT NOT NULL,
    body_html TEXT,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    category VARCHAR(50) NOT NULL DEFAULT 'other',
    intent VARCHAR(100) NOT NULL DEFAULT 'general_inquiry',
    priority VARCHAR(20) NOT NULL DEFAULT 'normal',
    priority_score INTEGER NOT NULL DEFAULT 50,
    priority_reasons JSONB NOT NULL DEFAULT '[]'::jsonb,
    confidence DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    requires_reply BOOLEAN NOT NULL DEFAULT TRUE,
    ai_summary TEXT,
    tags JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(50) NOT NULL DEFAULT 'new',
    source VARCHAR(50) NOT NULL DEFAULT 'gmail_api',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_emails_category ON emails(category);
CREATE INDEX IF NOT EXISTS idx_emails_priority ON emails(priority);
CREATE INDEX IF NOT EXISTS idx_emails_status ON emails(status);
CREATE INDEX IF NOT EXISTS idx_emails_thread_id ON emails(thread_id);
CREATE INDEX IF NOT EXISTS idx_emails_sender_email ON emails(sender_email);

CREATE TABLE IF NOT EXISTS email_drafts (
    id SERIAL PRIMARY KEY,
    email_id INTEGER NOT NULL REFERENCES emails(id) ON DELETE CASCADE,
    subject VARCHAR(500) NOT NULL,
    body_text TEXT NOT NULL,
    ai_provider VARCHAR(50) NOT NULL DEFAULT 'gemini',
    ai_model VARCHAR(100),
    tone VARCHAR(100) NOT NULL DEFAULT 'professional',
    rationale TEXT,
    status VARCHAR(50) NOT NULL DEFAULT 'pending_approval',
    gmail_draft_id VARCHAR(255),
    sent_message_id VARCHAR(255),
    reviewed_by VARCHAR(255),
    review_notes TEXT,
    edited_by_human BOOLEAN NOT NULL DEFAULT FALSE,
    version INTEGER NOT NULL DEFAULT 1,
    approved_at TIMESTAMPTZ,
    sent_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_drafts_email_id ON email_drafts(email_id);
CREATE INDEX IF NOT EXISTS idx_drafts_status ON email_drafts(status);

CREATE TABLE IF NOT EXISTS follow_ups (
    id SERIAL PRIMARY KEY,
    email_id INTEGER NOT NULL REFERENCES emails(id) ON DELETE CASCADE,
    title VARCHAR(300) NOT NULL,
    reason TEXT,
    due_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    reminder_draft TEXT,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_followups_due_at ON follow_ups(due_at);
CREATE INDEX IF NOT EXISTS idx_followups_status ON follow_ups(status);

CREATE TABLE IF NOT EXISTS automation_logs (
    id SERIAL PRIMARY KEY,
    email_id INTEGER REFERENCES emails(id) ON DELETE SET NULL,
    draft_id INTEGER,
    module VARCHAR(100) NOT NULL,
    action VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'success',
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_logs_module ON automation_logs(module);
CREATE INDEX IF NOT EXISTS idx_logs_created_at ON automation_logs(created_at DESC);

CREATE TABLE IF NOT EXISTS automation_settings (
    key VARCHAR(100) PRIMARY KEY,
    value JSONB NOT NULL,
    description VARCHAR(500),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS automation_rules (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    category VARCHAR(50) NOT NULL,
    match_sender_pattern VARCHAR(255),
    match_subject_keywords JSONB NOT NULL DEFAULT '[]'::jsonb,
    target_priority VARCHAR(20),
    requires_manual_approval BOOLEAN NOT NULL DEFAULT TRUE,
    auto_schedule_followup_hours INTEGER,
    custom_reply_instruction TEXT,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS oauth_credentials (
    provider VARCHAR(50) PRIMARY KEY,
    account_email VARCHAR(255),
    token_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
