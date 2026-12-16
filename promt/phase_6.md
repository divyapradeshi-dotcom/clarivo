# Phase 6: Clarification Engine for Clarivo

Implement Phase 6 of the Clarivo Text-to-SQL application.

## Objective

Build an intelligent clarification engine that determines whether a user's natural-language database question is sufficiently clear to generate SQL.

If the question is clear, skip clarification.

If the question is ambiguous or missing important information, generate 1 or 2 targeted clarification questions with selectable options.

After receiving the user's answers, combine the original question and answers into a complete, unambiguous rewritten question.

IMPORTANT:
- Inspect the existing Phase 1–5 implementation before coding.
- Preserve all existing functionality.
- Reuse the existing Gemini provider, Pydantic models, intent analyzer and PostgreSQL schema extraction.
- Do not duplicate LLM integration.
- Do not generate or execute SQL in this phase.

# 6.1 Semantic Layer

Create a semantic layer that understands business terminology using the actual PostgreSQL schema.

It should identify:

1. Available tables.
2. Available columns.
3. Column descriptions.
4. Data types.
5. Primary and foreign key relationships.
6. Business terminology and possible mappings.
7. Ambiguous terms.
8. Missing filters, metrics, grouping and time periods.

Examples:

- Revenue: Map to an appropriate monetary column or configured metric.
- Customer: Identify the relevant customer table.
- Orders: Identify the orders table.
- Monthly sales: Identify an appropriate date column and grouping.
- Best-selling product: Determine whether the intended metric is revenue or quantity.

Requirements:

- Never invent tables or columns.
- Use actual extracted schema metadata.
- Support optional business definitions.
- Clearly distinguish known mappings from assumptions.
- Do not assume every database has sales, revenue or customer tables.

Suggested structure:

backend/app/clarification/
- __init__.py
- semantic_layer.py
- decision_engine.py
- option_generator.py
- question_rewriter.py
- clarification_service.py
- prompts.py

# 6.2 Decision Rules

Implement deterministic decision rules to decide whether clarification is required.

The engine should examine:

- Missing metric.
- Missing time period when required.
- Ambiguous business terms.
- Missing grouping.
- Unclear ranking criteria.
- Multiple possible database columns for the same term.
- Missing filters that materially affect the result.
- Ambiguous references to previous questions.

Classification:

1. CLEAR:
   The question contains enough information to proceed.

2. NEEDS_CLARIFICATION:
   Important information is missing or ambiguous.

3. UNSUPPORTED:
   The requested information cannot be answered using the available schema.

Important rules:

- Do not ask unnecessary questions.
- Do not ask questions when the schema already provides an unambiguous interpretation.
- Do not assume a default time period without explicitly defined business rules.
- Do not ask for optional information that does not materially change the answer.
- Ask at most 2 clarification questions per turn.
- Avoid repeatedly asking questions already answered.
- Never classify a harmless question as unsafe just because it mentions database terminology.

# 6.3 Option Generation

When clarification is needed, generate 1 or 2 concise and relevant clarification questions.

Each question should contain:

- A unique question ID.
- A clear question.
- A list of selectable options.
- An optional default only when supported by an explicit business rule.
- An optional allow_custom_input flag.

Example:

Original question:
"Show me the sales."

Clarification question 1:
"What would you like to measure?"

Options:
- Total sales revenue
- Number of orders
- Units sold

Clarification question 2:
"How would you like to group the results?"

Options:
- Overall total
- Monthly
- Product-wise

Requirements:

- Options must be grounded in the actual schema and semantic layer.
- Do not invent column names or metrics.
- Avoid irrelevant options.
- Support custom user answers where appropriate.
- Return structured Pydantic objects.

# 6.4 Question Rewriting

Implement a question rewriter.

Inputs:
- Original user question.
- Semantic mappings.
- User clarification answers.

Output:
- One complete rewritten natural-language question.
- Resolved metrics.
- Filters.
- Grouping.
- Time range.
- Any remaining unresolved ambiguity.

Example:

Original:
"Show me the sales."

Answers:
- Metric: Total sales revenue.
- Grouping: Monthly.

Rewritten:
"Show the total sales revenue grouped by month."

Requirements:

- Preserve the original user intent.
- Incorporate all clarification answers.
- Never invent values or assumptions.
- Do not modify the meaning of the user's question.
- If ambiguity remains, request clarification rather than silently guessing.

# API Integration

Create suitable endpoints following existing FastAPI conventions.

Suggested endpoints:

POST /api/clarification/analyze

Input:
{
  "question": "Show me the sales."
}

Output for a clear question:
{
  "status": "clear",
  "needs_clarification": false,
  "rewritten_question": "Show me the sales."
}

Output for an ambiguous question:
{
  "status": "needs_clarification",
  "needs_clarification": true,
  "questions": [
    {
      "id": "metric",
      "question": "What would you like to measure?",
      "options": [
        "Total sales revenue",
        "Number of orders",
        "Units sold"
      ]
    }
  ]
}

POST /api/clarification/resolve

Input:
- Original question.
- Clarification session or context.
- User's selected answers.

Output:
- Rewritten question.
- Resolved semantic mappings.
- Remaining ambiguity status.

Use Pydantic request and response models.

Keep clarification sessions separate between users. Do not rely on global mutable state.

# Testing

Create comprehensive pytest tests.

Test at least:

1. Clear questions skip clarification.
2. Ambiguous questions trigger clarification.
3. Maximum 2 clarification questions.
4. Options are generated correctly.
5. Options are grounded in actual schema.
6. Unsupported questions are identified.
7. User answers are incorporated into rewriting.
8. Original intent is preserved.
9. Missing answers are handled.
10. Previously answered details are not asked again.
11. Empty questions are rejected.
12. LLM errors are handled.
13. Mocked Gemini calls work.
14. Schema changes are reflected after refresh.
15. Multiple clarification sessions do not interfere with one another.

Include representative questions from the actual PostgreSQL dataset.

Mock Gemini calls in normal unit tests. Do not consume API credits unnecessarily.

# Completion Criteria

Phase 6 is complete only when:

- Semantic layer works with actual database metadata.
- Decision engine correctly distinguishes clear and ambiguous questions.
- Clear questions skip clarification.
- Ambiguous questions generate 1 or 2 useful questions with options.
- User answers are incorporated into rewritten questions.
- Unsupported requests are identified.
- API endpoints work.
- Automated tests pass.
- Existing Phase 1–5 tests remain unaffected.

Do not implement SQL generation or SQL execution yet.

At completion, report:
- Files created and modified.
- Semantic mappings implemented.
- Decision rules.
- Example clear and ambiguous questions.
- Clarification API responses.
- Test results.
- Unresolved issues.