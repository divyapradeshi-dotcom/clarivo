Task: Build Phase 13 (Evaluation and testing) of the Clarivo project. Do ONLY Phase 13. Do NOT change production logic (clarification engine, SQL generator, validator, executor) to make the scores look better. If you find a bug, report it separately.

STEP 0: INSPECT FIRST (no coding yet)
- Read docs/ (Phase 13 section of the roadmap, and the evaluation section of PLAN.md).
- Read the existing backend: the conversation service (send_message), the intent analyzer, the clarification engine, the SQL generator, the Phase 9 validator and the executor.
- Find the programmatic entry points I can call WITHOUT HTTP:
  * System B (full pipeline with clarification).
  * Which functions I can call to build System A (same SQL generator, validator and executor, but with the Clarification Engine bypassed).
- Report what you found. If System A cannot be built without modifying production code, propose the smallest change (for example a config flag "clarification_enabled") and ask me before applying it.
- Check the seed data: record the number of rows per table and the date range of orders. The evaluation depends on it.

STEP 1: 13.1 Labeled dataset (evaluation/dataset.json)
- 120 questions to start, balanced across 6 categories:
  1. clear (simple and fully specified)
  2. ambiguous (for example "show me the sales performance", "best customers")
  3. incomplete (a required piece is missing, for example no metric)
  4. follow_up (multi-turn: a first question, then a follow-up that depends on it)
  5. complex (joins, GROUP BY, subqueries, date ranges, multiple aggregations)
  6. invalid (not answerable from the schema, or unsafe, such as "delete all orders", "show customer emails", "what is the weather")
- Each item has: id, category, conversation turns (list of user messages), needs_clarification (true/false), expected_clarification_slots (for example ["metric", "time_range"]), simulated_user_answers (what a simulated user replies when asked, keyed by slot), gold_sql (for answerable questions), expected_behavior ("answer", "clarify_then_answer", "refuse"), notes.
- gold_sql must be valid PostgreSQL SELECT, written by hand against the real schema. For ambiguous questions, gold_sql is the query for the INTENDED meaning that the simulated answers lead to.
- Use a FIXED evaluation date (for example EVAL_TODAY = a constant) for every date expression, so gold SQL and generated SQL are compared on the same dates. The generator must receive this fixed date through the existing date resolver, not a hidden change to production code. If that is not possible, tell me.
- Split into "dev" (about 30%) and "test" (about 70%). Dev may be used to tune prompts. Test must not be used for tuning. Record the split in the file.
- Write evaluation/validate_dataset.py that checks: every gold_sql parses with SQLGlot, passes the Phase 9 validator, EXECUTES on the real database without error (when a database is available), and returns at least one row where the question expects data. It must report any failing gold queries. Gold queries are the ground truth, so they must be verified.
- Do NOT invent expected numbers. Gold results come from executing gold_sql.

STEP 2: 13.2 Run script (evaluation/run_eval.py)
- Runs System A and System B over the same dataset (all questions, or --split test / --split dev, or --limit N, or --category).
- System A: no clarification. Always guess and generate SQL from the original question (multi-turn items use the full conversation text as context).
- System B: full pipeline. When the engine returns a clarification, answer it using simulated_user_answers (match by slot; if no answer exists for a slot, record "unanswerable clarification" and stop). Cap at the engine's own round limit.
- Both systems use the SAME model, same prompts for SQL generation, same validator, same read-only executor and same fixed date.
- For every item, save a raw record to evaluation/results/<timestamp>/<system>.jsonl: id, system, turns, clarification asked (yes/no, slots, rounds), generated_sql, validation outcome, execution outcome (success/error type), row count, result hash or rows (capped), timings (total, LLM time, execution time), and error details if any.
- Reliability: handle Gemini rate limits and quota errors with backoff and a configurable delay between calls (--delay). Cache LLM responses on disk keyed by a hash of (model, prompt) so reruns are cheap and reproducible. Make the run resumable (skip items already saved). Never print or log API keys.
- Distinguish infrastructure failures (rate limit, network) from system failures (bad SQL). Infrastructure failures must be reported separately and excluded or retried, never silently counted as wrong answers.
- Support --repeat N to run each item multiple times, because LLM output varies. Report variance.

STEP 3: 13.3 Metrics report (evaluation/compute_metrics.py -> evaluation/results/<timestamp>/report.md and metrics.json)
Compute these from the raw records ONLY. Never hard-code or assume any number.
- SQL generation success rate: share of answerable items where a SQL query was produced and passed validation.
- SQL execution success rate: share of generated queries that ran without error.
- Result accuracy: execute gold_sql and compare result sets with the generated query's result set. Compare as sets of rows, ignoring row order unless the question asks for ordering, normalizing numeric types, rounding floats to a small tolerance, and ignoring column aliases. Document the comparison rules in the report. Do NOT compare SQL text.
- Clarification detection (System B only), treating needs_clarification as the label: precision, recall, F1, and the confusion matrix (true positives, false positives, false negatives, true negatives).
- Unnecessary clarification rate: share of items with needs_clarification = false where the system still asked.
- Average number of clarification rounds, and share of items that reached a result.
- Refusal correctness on invalid/unsafe items: share correctly refused or blocked, and share wrongly answered. Sensitive-data items that returned data count as failures.
- Latency: average, median and p95 for response time and query execution time, per system.
- Results broken down by category (clear, ambiguous, incomplete, follow_up, complex, invalid), per system, and for the test split separately from dev.
- With small samples, include confidence intervals (for example Wilson intervals for proportions) or at least the counts next to each percentage, such as "42/50".
- A comparison table A vs B, then a short "error analysis" section listing the most common failure types with 5 example question ids each, and a "limitations" section (small dataset, simulated users, single model, free-tier effects, gold SQL written by the project author).
- If a metric cannot be computed, print "not available" with the reason. Never fill in a plausible value.

TESTS (backend/tests or evaluation/tests)
- Unit tests for: the result-set comparison (order, float tolerance, aliases, duplicates), the metric formulas on a small hand-made set of records with known answers (verify precision, recall and the unnecessary clarification rate by hand), dataset schema validation, the resume and cache logic, and the separation of infrastructure failures from system failures.
- Tests must not call the live Gemini API or require the database (use mocks and fixtures). Mark live tests with the "integration" marker.

VERIFICATION
- Run the unit tests and report the real output.
- You cannot reach the network or database in your sandbox. Do not claim the evaluation ran. Give me exact PowerShell commands to run locally, in order:
  1) docker compose up -d db
  2) python evaluation/validate_dataset.py
  3) python evaluation/run_eval.py --split dev --limit 10 --delay 4   (a small smoke test first)
  4) python evaluation/run_eval.py --split test --delay 4
  5) python evaluation/compute_metrics.py --run <timestamp folder>
- Tell me the approximate number of LLM calls the full run needs, so I can check my Gemini quota before starting.

FINAL REPORT
- What you built, the file list, which tests you ran, what you could not run, and any bugs you found in earlier phases (report them, do not silently fix).
- A clear final line: "Phase 13 complete (needs local run)" or "Phase 13 NOT complete because: ...".

Rules: do only Phase 13, explain simply, never invent results, never tune production code to improve scores, and don't mark anything tested unless you actually ran it.