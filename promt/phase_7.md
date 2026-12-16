# Phase 7: Conversation Context for Clarivo

Implement Phase 7 of the Clarivo Text-to-SQL application.

## Objective

Build a persistent conversation context system that allows Clarivo to remember previous messages, retain resolved clarification values, manage conversation states and correctly interpret follow-up questions.

Clarivo must behave like a conversational assistant rather than treating every user message as an independent request.

IMPORTANT:
- Inspect the existing Phase 1–6 architecture before coding.
- Reuse existing PostgreSQL configuration, Pydantic models, Gemini provider, intent analyzer and clarification engine.
- Preserve all existing functionality.
- Do not duplicate existing services.
- Do not implement SQL execution in this phase.

# 7.1 Application Database Tables

Create application-level database tables using PostgreSQL.

IMPORTANT: Keep Clarivo's internal application data separate from the user's analytical dataset.

Prefer a dedicated application schema such as `clarivo_app`, if compatible with the existing database architecture.

Create the following tables:

### 1. conversations

Fields:
- id: UUID primary key
- user_id: UUID or appropriate existing user identifier, nullable if authentication is not implemented
- title: optional conversation title
- status: current conversation status
- created_at
- updated_at

### 2. messages

Fields:
- id: UUID primary key
- conversation_id: foreign key to conversations
- role: user or assistant
- content: message text
- message_type: normal, clarification, clarification_answer or system
- metadata: JSONB
- created_at

### 3. conversation_state

Fields:
- id: UUID primary key
- conversation_id: unique foreign key
- current_state
- pending_clarification: JSONB, nullable
- active_request_id: UUID, nullable
- updated_at

### 4. resolved_slots

Fields:
- id: UUID primary key
- conversation_id: foreign key
- slot_name: metric, year, grouping, filter, sorting, limit, etc.
- slot_value: JSONB
- confidence: float
- source: user_input, clarification_answer or explicit_business_rule
- is_confirmed: boolean
- updated_at

Ensure a conversation cannot have duplicate active values for the same slot.

### 5. clarification_history

Fields:
- id: UUID primary key
- conversation_id: foreign key
- question_id
- question_text
- options: JSONB
- selected_answer: JSONB, nullable
- status: pending or answered
- created_at
- answered_at

Requirements:
- Use SQLAlchemy models and migrations consistent with the existing project.
- Add proper indexes.
- Add foreign key constraints.
- Use transactions for multi-table updates.
- Preserve conversation history.
- Prevent unauthorized access to another user's conversations.
- Never store API keys or database passwords in conversation records.

# 7.2 Conversation State Machine

Implement a deterministic state machine.

Supported states:

- NEW
- ANALYZING
- NEEDS_CLARIFICATION
- READY
- PROCESSING
- COMPLETED
- ERROR

Implement valid state transitions.

Expected workflow:

NEW -> ANALYZING

ANALYZING -> NEEDS_CLARIFICATION
ANALYZING -> READY
ANALYZING -> ERROR

NEEDS_CLARIFICATION -> ANALYZING when an answer arrives

READY -> PROCESSING

PROCESSING -> COMPLETED
PROCESSING -> ERROR

COMPLETED -> ANALYZING when a new follow-up arrives.

ERROR -> ANALYZING when a new request is received.

Requirements:
- Validate all state transitions.
- Reject invalid transitions.
- Persist state in PostgreSQL.
- Restore conversation state after backend restart.
- Prevent simultaneous requests from corrupting conversation state.
- Handle repeated submissions and duplicate requests safely.

Do not mark a conversation COMPLETED simply because clarification is finished. Use READY until the next processing phase actually completes.

# 7.3 Resolved Slots and No Re-asking

Implement a slot management service.

A slot represents information extracted from the user's question or clarification answers.

Example:

User:
"Show total revenue for 2026 month-wise."

Resolved slots:

{
  "metric": "total_revenue",
  "year": 2026,
  "grouping": "month"
}

Requirements:

1. Extract slots from the current request.
2. Reuse previously resolved slots.
3. Update only the slots explicitly changed by the user.
4. Preserve unrelated filters and constraints.
5. Never ask again for confirmed information unless necessary.
6. Distinguish explicit user-provided values from inferred values.
7. Track confidence and source of each slot.
8. Allow users to correct previously resolved information.
9. Support clearing individual filters or resetting the entire request.
10. Keep slot values scoped to the correct conversation.

Example:

Initial request:
"Show revenue for 2026."

Slots:
- metric = revenue
- year = 2026

Follow-up:
"Show it month-wise."

Updated slots:
- metric = revenue
- year = 2026
- grouping = month

Do not ask the user for revenue or year again.

# 7.4 Follow-up Handling

Implement a follow-up analyzer that uses conversation history and resolved slots.

It must distinguish:

### A. Continuation

"Show it month-wise."

Reuse existing metric, date range and filters.

### B. Modification

"What about 2025?"

Update the year without losing the other slots.

### C. Additional filter

"Only show Pune."

Add a location filter while preserving existing context.

### D. Sorting change

"Sort descending."

Update sorting direction.

### E. Limit change

"Show top 10 instead."

Update the result limit.

### F. New unrelated question

"Explain what machine learning is."

Do not incorrectly combine it with the previous database query.

### G. Clarification answer

"Total revenue."

If a clarification is pending for the metric, map this answer to the pending question rather than treating it as an independent query.

Requirements:
- Use Phase 5 intent detection.
- Reuse Phase 6 clarification context.
- Use Gemini for semantic interpretation when needed.
- Use deterministic slot merging for updates.
- Do not blindly append conversation history to every prompt.
- Include only relevant recent context and resolved slots.
- Preserve original request meaning.
- Detect when a user explicitly starts a new request.
- Never invent missing slot values.

# API Integration

Create endpoints following existing FastAPI conventions.

### 1. Create conversation

POST /api/conversations

### 2. Send a message

POST /api/conversations/{conversation_id}/messages

Request:

{
  "message": "Show me total revenue for 2026"
}

Response should include:
- Conversation ID
- Assistant response
- Current state
- Resolved slots
- Pending clarification, if applicable

### 3. Get conversation history

GET /api/conversations/{conversation_id}

Return previous messages and current context.

### 4. Get conversation state

GET /api/conversations/{conversation_id}/state

### 5. Resolve clarification

POST /api/conversations/{conversation_id}/clarifications/resolve

Accept the user's selected clarification answers, update resolved slots and resume analysis.

### 6. Start a new request

Support starting an unrelated request within an existing conversation without accidentally inheriting irrelevant previous slots.

Apply proper authentication and ownership checks wherever user authentication exists.

# Testing Requirements

Create comprehensive pytest tests.

Test:

1. Creating a new conversation.
2. Persisting messages.
3. Retrieving conversation history.
4. Valid state transitions.
5. Invalid state transitions.
6. State persistence after application restart.
7. Saving resolved slots.
8. Updating existing slots.
9. Preserving unrelated slots.
10. Avoiding repeated clarification questions.
11. Handling clarification answers.
12. Understanding contextual pronouns such as "it".
13. Changing the year in a follow-up.
14. Adding a new filter.
15. Changing sorting.
16. Changing result limits.
17. Detecting unrelated new questions.
18. Handling empty messages.
19. Handling simultaneous requests.
20. Preventing cross-conversation data leakage.

Use mocked Gemini calls for normal unit tests.

Use a separate test database for integration tests. Never modify the user's actual analytical dataset during testing.

# Completion Criteria

Phase 7 is complete only when:

- Application conversation tables are created.
- Conversation history persists in PostgreSQL.
- State machine works correctly.
- Resolved slots are stored and updated.
- Previously answered questions are not repeatedly asked.
- Follow-up messages are interpreted using conversation context.
- Unrelated questions do not inherit irrelevant context.
- API endpoints work.
- Tests pass.
- Existing Phase 1–6 functionality remains unaffected.

Do not implement SQL generation or SQL execution in this phase.

At completion, provide:
- Files created and modified.
- Database migrations created.
- State machine implementation.
- Example conversation with resolved slots.
- Follow-up handling results.
- API endpoint details.
- Pytest results.
- Any unresolved issues.