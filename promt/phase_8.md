# Phase 8: Text-to-SQL Generation for Clarivo

Implement Phase 8 of the Clarivo Text-to-SQL application.

## Objective

Build a Text-to-SQL generation engine that converts the user's natural-language question into valid PostgreSQL SQL using:

- Actual PostgreSQL schema extracted in Phase 3.
- Gemini provider implemented in Phase 4.
- Intent detection from Phase 5.
- Clarification results from Phase 6.
- Conversation history and resolved slots from Phase 7.

The generated SQL must reflect the user's actual question and database structure.

IMPORTANT:
- Inspect existing Phase 1–7 code before implementation.
- Reuse existing Gemini integration.
- Reuse existing Pydantic models and services where appropriate.
- Do not duplicate existing functionality.
- Do not hardcode dataset-specific table or column names.
- Do not execute generated SQL in this phase.
- Preserve all existing functionality.

# 8.1 Date Resolver

Create a deterministic date resolver.

It must understand natural-language date expressions, including:

- Today
- Yesterday
- Tomorrow
- This week
- Last week
- This month
- Last month
- This quarter
- Last quarter
- This year
- Last year
- Last 7 days
- Last 30 days
- Specific years such as 2025
- Specific date ranges

Requirements:

1. Use Python datetime and zoneinfo.
2. Use configurable application timezone, defaulting to Asia/Kolkata.
3. Read the current date dynamically. Never hardcode today's date.
4. Convert date expressions into explicit start and end dates.
5. Use half-open intervals [start_date, end_date_exclusive) when generating SQL.
6. Handle leap years and month/year boundaries correctly.
7. Identify the appropriate date column from actual schema metadata and semantic mappings.
8. Do not assume every table has a column called created_at or order_date.
9. If multiple date columns are possible and the choice changes the meaning, request clarification.
10. If the question contains no date restriction, do not invent one.
11. Preserve explicit dates supplied by the user.
12. Use resolved date slots from Phase 7.

Example:

Question:
"Show revenue last month."

Resolved date information:

{
  "expression": "last_month",
  "start_date": "2026-11-01",
  "end_date_exclusive": "2026-12-01",
  "timezone": "Asia/Kolkata"
}

The dates above are illustrative and must be calculated dynamically.

# 8.2 SQL Prompt with Few-Shot Examples

Build a dynamic SQL generation prompt.

The prompt must include:

1. User's original question.
2. Clarified or rewritten question from Phase 6.
3. Relevant conversation context from Phase 7.
4. Resolved slots.
5. Actual database schema from Phase 3.
6. Table and column descriptions.
7. Primary and foreign key relationships.
8. Resolved date ranges from 8.1.
9. Relevant few-shot examples.
10. PostgreSQL-specific generation instructions.

## Few-Shot Examples

Create a reusable collection of question-to-SQL examples.

Examples should cover:

- Simple SELECT queries.
- WHERE filters.
- ORDER BY.
- LIMIT.
- COUNT and SUM.
- AVG and MIN/MAX.
- GROUP BY.
- JOIN operations.
- Date filtering.
- Multiple conditions.
- Subqueries where appropriate.

Important:
- Examples must use the actual dataset schema.
- Do not assume customers, orders or sales tables exist.
- If examples are generic templates, adapt them only after verifying actual table and column names.
- Prefer selecting a small number of relevant examples instead of sending every example to Gemini.
- Never allow an example to override the actual schema.

## SQL Generation Rules

Instruct Gemini to:

- Generate PostgreSQL-compatible SQL.
- Use only tables and columns present in the supplied schema.
- Use correct JOIN relationships.
- Avoid unnecessary JOINs.
- Use explicit column names instead of SELECT * when appropriate.
- Use correct aggregation and GROUP BY clauses.
- Use parameterized values where the application supports them.
- Respect resolved date ranges.
- Preserve the user's intended filters and sorting.
- Never invent database fields.
- Never generate destructive SQL.
- Generate only read-only query statements.
- Avoid multiple SQL statements in one response.
- Return structured output only.

The prompt must explicitly distinguish SQL generation from SQL execution.

# 8.3 Structured Response and Retry

Create a Pydantic response model.

Suggested structure:

SQLGenerationResponse:

- sql: str
- explanation: str
- confidence: float
- tables_used: list[str]
- columns_used: list[str]
- parameters: dict
- requires_clarification: bool
- clarification_reason: optional str

Validation requirements:

- SQL must not be empty.
- Confidence must be between 0 and 1.
- Tables must exist in the supplied schema.
- Columns must exist in the relevant tables.
- Reject unsupported response formats.
- Validate required fields.
- Reject destructive statements.
- Reject multiple SQL statements.
- Do not execute SQL during validation.

Use the existing Gemini provider's structured output and Pydantic validation functionality.

## Retry Handler

Implement bounded retry logic.

Retry when:
- Gemini returns malformed structured output.
- Pydantic validation fails.
- Generated SQL references unknown tables or columns.
- A generation attempt produces an invalid response.

Retry behaviour:

1. Make an initial generation request.
2. Validate the response.
3. If validation fails, prepare concise validation feedback.
4. Send the feedback to Gemini for correction.
5. Validate the corrected response.
6. Stop after the configured maximum number of attempts.
7. Return a clear error if all attempts fail.

Requirements:
- Configure maximum retries through environment variables.
- Use exponential backoff for transient API failures.
- Do not retry permanent authentication or configuration errors.
- Do not retry indefinitely.
- Do not expose API keys or sensitive prompts in logs.
- Keep the original question and resolved slots unchanged across retries.
- Distinguish LLM API retries from SQL correction retries.

Suggested environment variables:

SQL_GENERATION_MAX_RETRIES=2
SQL_GENERATION_TIMEOUT_SECONDS=30
APP_TIMEZONE=Asia/Kolkata

# Integration with Previous Phases

Create a SQL generation service that accepts the output of the existing pipeline.

Inputs:

- User question.
- IntentAnalysis result.
- Clarification result.
- Rewritten question.
- Conversation ID and relevant context.
- Resolved slots.
- Extracted PostgreSQL schema.
- Resolved date information.

Before generating SQL:

1. Verify intent is sql_query.
2. Check that clarification is complete.
3. Check for unsupported schema references.
4. Retrieve relevant conversation context.
5. Resolve date expressions.
6. Build the dynamic SQL prompt.
7. Call the existing Gemini provider.
8. Validate structured output.
9. Return the validated result.

If clarification is still required, do not generate SQL.

If the question is unsupported by the schema, return a clear explanation rather than inventing SQL.

# API Integration

Create:

POST /api/sql/generate

Example request:

{
  "conversation_id": "existing-conversation-uuid",
  "question": "Show the top 5 products by sales"
}

Example response:

{
  "sql": "SELECT ...",
  "explanation": "Finds the five products with the highest sales.",
  "confidence": 0.95,
  "tables_used": [],
  "columns_used": [],
  "parameters": {},
  "requires_clarification": false
}

The example is illustrative. Actual table and column names must come from the database schema.

Follow existing FastAPI request validation and error-handling conventions.

Do not execute the generated SQL in this endpoint.

# Testing Requirements

Create comprehensive pytest tests.

## Date Resolver Tests

Test:
- Today.
- Yesterday.
- This month.
- Last month.
- This year.
- Last year.
- Last 7 days.
- Explicit date ranges.
- Leap year.
- Year boundaries.
- Month boundaries.
- Missing date columns.
- Ambiguous date columns.
- Timezone handling.

## SQL Generation Tests

Test:
- Simple SELECT generation.
- Filtering.
- Aggregation.
- GROUP BY.
- JOIN generation.
- Sorting and LIMIT.
- Date filtering.
- Use of actual database schema.
- Unknown table rejection.
- Unknown column rejection.
- Invalid SQL response.
- Invalid confidence values.
- Malformed structured output.
- Retry after validation failure.
- Maximum retry limit.
- Gemini API timeout.
- Permanent API errors.
- Clarification-required requests.
- Unsupported schema requests.
- Conversation context integration.

Use mocked Gemini responses for normal automated tests.

Include separate optional integration tests using the real Gemini API.

Do not consume API credits unnecessarily.

# Security Requirements

This phase must generate queries only.

- Never execute SQL.
- Never allow destructive SQL generation.
- Treat generated SQL as untrusted.
- Do not assume Pydantic validation alone makes SQL safe.
- Do not bypass the database read-only role.
- Prepare generated SQL for a later independent SQL safety validation phase.

# Completion Criteria

Phase 8 is complete only when:

1. Date resolver works correctly.
2. SQL prompt includes actual database schema.
3. Few-shot examples are relevant to the dataset.
4. Gemini generates PostgreSQL SQL.
5. Structured Pydantic responses validate correctly.
6. Invalid generations trigger bounded retries.
7. Unknown tables and columns are rejected.
8. API endpoint works.
9. Automated tests pass.
10. Existing Phase 1–7 functionality remains unaffected.

Do not implement SQL execution in this phase.

At completion, provide:
- Files created and modified.
- Date resolver examples and test results.
- Few-shot examples used.
- Sample natural-language question and generated SQL.
- Pydantic validation results.
- Retry test results.
- Pytest summary.
- Any unresolved issues.