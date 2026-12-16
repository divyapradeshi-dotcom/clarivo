# Clarivo — Phase 10: Result Processing

You are working on the existing Clarivo Text-to-SQL application.

## Current Project Status

Phases 1–9.5 are implemented.

Verified test results:
- SQL security tests: 56 passed.
- PostgreSQL integration tests: 3 passed.
- Non-integration regression tests: 200 passed.
- Wildcard column-level security bypass addressed.

Your task is to implement Phase 10 without breaking existing functionality.

## Phase 10 Objectives

### 10.1 Result Formatter

Create a result formatting layer that converts PostgreSQL execution results into structured JSON.

Requirements:
- Preserve column names and data types.
- Handle NULL values.
- Handle dates and timestamps.
- Handle Decimal and numeric values.
- Handle empty result sets.
- Handle large result sets safely.
- Preserve row limits and truncation metadata.
- Return a consistent response structure.

Suggested structure:

{
  "columns": [],
  "rows": [],
  "row_count": 0,
  "truncated": false,
  "metadata": {}
}

Adapt this to the existing project architecture rather than blindly copying it.

### 10.2 Chart and KPI Rules

Build deterministic rules to identify useful visualizations.

Support:
- KPI cards for single-value results.
- Bar charts for categorical comparisons.
- Line charts for time-series data.
- Pie charts for meaningful proportions.
- Tables for detailed records.

Requirements:
- Do not generate charts for unsuitable data.
- Detect date/time columns.
- Identify categorical and numeric columns.
- Avoid pie charts with too many categories.
- Handle NULL values.
- Never invent data points.
- Return visualization configuration as structured JSON.

### 10.3 Summary Generator

Implement a natural-language result summary.

Requirements:
- Explain the main result.
- Highlight important values.
- Mention relevant trends when supported by the data.
- Handle empty results.
- Avoid unsupported conclusions.
- Never fabricate values.
- Use Gemini only for summarization when appropriate.
- Include deterministic fallback summarization when Gemini is unavailable or quota is exhausted.
- Do not make unit tests dependent on live Gemini API calls.

### 10.4 End-to-End /messages Endpoint

Integrate the complete Clarivo workflow:

1. Accept the user's natural-language question.
2. Load relevant conversation context.
3