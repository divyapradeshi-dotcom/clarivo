# FOLLOW-UP QUESTIONS (Clarification Flow) for /ask

## Behavior
Before running any SQL, the assistant decides if the question is CLEAR or AMBIGUOUS.

A question is AMBIGUOUS if any of these is missing or unclear:
- Time period (e.g. "last month", "this year")
- Metric (revenue, orders, users, growth %, conversion)
- Grouping/breakdown (overall, by product, region, channel, user)
- Which entity the user means (more than one table could match)

Examples that need follow-up: "Show me sales performance", "How are we doing?", "Show users", "Give me the report".
Examples that are CLEAR: "Total revenue last 30 days by product", "How many new users signed up this week?"

If AMBIGUOUS: do NOT run SQL. Return a clarification response instead.
If CLEAR: run SQL and answer directly.
Ask at most 3 follow-up questions per turn, and only about what is actually missing. Never ask something the user already told me or that is in the chat history.
If the user replies "any" / "just show me" / "default", use defaults (last 30 days, revenue, overall) and state them in the answer: "Showing last 30 days, overall revenue."
After the user answers, combine the original question and the answers, then run SQL.

## Backend response shape
Add a `type` field to the /api/ask response:
```json
// Needs clarification
{
  "type": "clarification",
  "message": "Happy to help! A few quick questions so I show the right data:",
  "questions": [
    {
      "id": "period",
      "label": "Which period?",
      "options": ["Last 7 days", "Last 30 days", "This quarter", "This year"],
      "multiple": false
    },
    {
      "id": "metric",
      "label": "What to measure?",
      "options": ["Revenue", "Number of orders", "Growth %"],
      "multiple": false
    },
    {
      "id": "groupBy",
      "label": "Break down by?",
      "options": ["Overall", "Product", "Region", "Sales rep"],
      "multiple": false
    }
  ]
}

// Clear question -> normal answer
{ "type": "answer", "answer": "...", "sql": "...", "columns": [], "rows": [], "chart": null, "verified": true }
```
Request now also accepts: `{ "question": string, "conversationId": string, "clarificationAnswers"?: { "period": "...", "metric": "...", "groupBy": "..." } }`

## LLM system prompt rule (backend)
"First classify the user's question as CLEAR or AMBIGUOUS using the database schema.
If AMBIGUOUS, return JSON of type 'clarification' with up to 3 questions and 2-5 options each, based only on columns/metrics that really exist in the schema. Do not offer options that the database cannot answer.
If CLEAR, return the SQL. Never guess missing details silently."

## Frontend UI
- Render `type: "clarification"` as an assistant `Card` with the message, then each question as a label + a row of selectable chips (shadcn `ToggleGroup` or `Button variant="outline"`).
- Add a "Show results" `Button`, disabled until every question has an answer, plus a "Skip, use defaults" link.
- Clicking "Show results" sends the original question + `clarificationAnswers`, then renders the normal answer card.
- Selected choices appear as a user bubble, e.g. "Last 30 days · Revenue · Product".
- Keep the clarification card in chat history, read-only after it's answered.
- Also support free-text: the user can ignore the chips and just type their answer.