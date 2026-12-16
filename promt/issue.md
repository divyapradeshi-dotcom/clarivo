Answers for Phase 10:

1. Truncated 10.4. The intended steps are:
   1) Receive the user message.
   2) Load conversation state and context.
   3) Run the Clarification Engine. If it needs more info, return type "clarification" and stop.
   4) Otherwise use the rewritten standalone question to generate SQL (Phase 8).
   5) Validate the SQL with the Phase 9 validator. Never skip this.
   6) Execute with the read-only executor (timeout and row limit apply).
   7) Format the result (10.1), choose chart/KPI (10.2), build the summary (10.3).
   8) Save the generated SQL and a result preview in the conversation messages.
   9) Return type "result". Any failure returns type "error" with a safe generic message; log full details server-side only.
   Tests: end-to-end flow with mocked LLM for clear question, ambiguous question, validation failure, execution error, and empty result. No other sections are missing.

2. Extend the existing POST /api/conversations/{conversation_id}/messages and ConversationMessageResponse. Do not add a new route. The response has a "type" field with values "clarification", "result" or "error". Keep existing clarification responses backward compatible and keep existing tests passing.

3. Summary (10.3):
   - Use the existing app.llm provider (GeminiProvider).
   - Deterministic summary (no LLM) for: empty results, single-value results, and errors.
   - Try Gemini for multi-row results. Use a short timeout. On any error, rate limit, or missing API key, fall back to the deterministic summary.
   - Send Gemini only column names, row count, and at most 20 sample rows. Never send the full result set.
   - Never include blocked/sensitive columns in what is sent.
   - Numbers in the summary must come from the data, not be invented. Always list assumptions and defaults that were applied (for example, "no time filter, so all-time data").

4. Visualization and limits (10.1 and 10.2):
   - Use a generic frontend-agnostic schema, not a library format: chart_type (kpi, line, bar, table), title, x_field, y_fields, series, kpi {label, value, unit}. The frontend maps it to Recharts later.
   - Use SQLExecutionResult from executor.py as-is. Do not change the executor.
   - Keep the executor row cap. The response returns all rows up to that cap plus row_count and a truncated flag. Charts use at most 50 data points (top N by value for bar charts).
   - Chart rules (deterministic code, no LLM):
       * 1 row and 1 numeric column -> kpi
       * date/time column + numeric column(s) -> line
       * text/category column + numeric column with 20 or fewer categories -> bar
       * anything else, or empty result -> table only
   - Always include the table data too, whatever the chart type.

Rules: do only Phase 10. Write tests for each rule above. Do not change earlier working code without telling me. Report exactly which tests you ran and which you could not run in the sandbox.