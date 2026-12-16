-- Phase 7: Conversation Context Tables in `app` schema
-- Keeps Clarivo internal application data separate from user analytical datasets in `public`.

CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.conversations (
    id UUID PRIMARY KEY,
    user_id UUID NULL,
    title VARCHAR(255) NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'NEW',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_conversations_user_id ON app.conversations (user_id);
CREATE INDEX IF NOT EXISTS ix_conversations_status ON app.conversations (status);
CREATE INDEX IF NOT EXISTS ix_conversations_updated_at ON app.conversations (updated_at);

CREATE TABLE IF NOT EXISTS app.messages (
    id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL REFERENCES app.conversations(id) ON DELETE CASCADE,
    role VARCHAR(32) NOT NULL,
    content TEXT NOT NULL,
    message_type VARCHAR(32) NOT NULL DEFAULT 'normal',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_messages_conversation_created
    ON app.messages (conversation_id, created_at);

CREATE TABLE IF NOT EXISTS app.conversation_state (
    id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL UNIQUE REFERENCES app.conversations(id) ON DELETE CASCADE,
    current_state VARCHAR(32) NOT NULL DEFAULT 'NEW',
    pending_clarification JSONB NULL,
    active_request_id UUID NULL,
    version INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_conversation_state_active_request
    ON app.conversation_state (active_request_id);

CREATE TABLE IF NOT EXISTS app.resolved_slots (
    id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL REFERENCES app.conversations(id) ON DELETE CASCADE,
    slot_name VARCHAR(64) NOT NULL,
    slot_value JSONB NOT NULL,
    confidence DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    source VARCHAR(32) NOT NULL,
    is_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_resolved_slots_conversation_slot UNIQUE (conversation_id, slot_name)
);

CREATE INDEX IF NOT EXISTS ix_resolved_slots_conversation_id
    ON app.resolved_slots (conversation_id);

CREATE TABLE IF NOT EXISTS app.clarification_history (
    id UUID PRIMARY KEY,
    conversation_id UUID NOT NULL REFERENCES app.conversations(id) ON DELETE CASCADE,
    question_id VARCHAR(128) NOT NULL,
    question_text TEXT NOT NULL,
    options JSONB NOT NULL DEFAULT '[]'::jsonb,
    selected_answer JSONB NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    answered_at TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS ix_clarification_history_conv_status
    ON app.clarification_history (conversation_id, status);
CREATE INDEX IF NOT EXISTS ix_clarification_history_conv_qid
    ON app.clarification_history (conversation_id, question_id);
