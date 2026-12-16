Task: Verify Phase 8 (Text-to-SQL generation) of the Clarivo project. Do NOT start Phase 9. Do NOT write new features. Do NOT execute generated SQL against the database.

Environment: Windows, project at C:\Users\divya\OneDrive\Desktop\Clarivo, virtual env at .venv, PostgreSQL runs in Docker.

Known limitation: your sandbox cannot make network connections (Starlette TestClient, live PostgreSQL, live Gemini). For anything you cannot run, do not claim it passed. Instead, give me the exact PowerShell command to run myself and tell me what output to expect.

Do these steps in order and report the result of each one:

1. CONFIG CHECK (read-only)
   - Check that .env.example exists and lists every variable the code needs (database URLs for the read-only and app users, GEMINI_API_KEY, and any others).
   - Check that .env is listed in .gitignore and is not tracked by git (run: git ls-files .env, it must print nothing).
   - Search the whole repo for hard-coded API keys or passwords. Report any you find. Never print the real values of my secrets.

2. UNIT TESTS
   - Run: pytest -v
   - If tests fail, fix the cause in the code (not by deleting or weakening tests) and rerun. Show me the final summary line.

3. INTEGRATION TESTS
   - Check that an "integration" pytest marker is registered (pytest.ini or pyproject.toml) so there is no warning.
   - Try: pytest -v -m integration
   - If your sandbox cannot connect, say so clearly and give me the exact commands to run locally, including how to start Docker PostgreSQL (docker compose up -d) and how to confirm it is healthy.

4. SQLITE vs POSTGRESQL RISK CHECK
   - List every place where conversation context is tested with in-memory SQLite.
   - Point out any code or model that may behave differently on PostgreSQL (JSON/JSONB columns, UUID types, datetime/timezone handling, date functions, boolean types). Suggest fixes but do not change working code without telling me first.

5. SQL GENERATION QUALITY TEST (read-only, no execution)
   - Create a small script at scripts/check_sql_generation.py that sends these questions through the same SQL generation function the API uses, and prints for each: the question, the generated SQL, the tables and columns used, and the resolved date range:
       a) Total revenue last month
       b) Number of orders yesterday
       c) Top 5 customers by total spend this year
       d) Revenue by product category for last quarter
       e) Average order value by month for the last 6 months
       f) Orders that were cancelled this week
       g) Total profit for last month (profit = price minus cost)
       h) Show me all customer emails
   - The script must NOT execute the SQL. It only generates and prints.
   - After each result, automatically check that every table and column in the SQL exists in the real schema (use the existing schema extraction module) and print PASS or FAIL.
   - If you cannot call live Gemini, say so and tell me the exact command to run: python scripts/check_sql_generation.py
   - Question (h) is expected to be flagged as sensitive. Note what the current code does with it; do not fix it now, it belongs to Phase 9.

6. HTTP ENDPOINT CHECK
   - Give me the exact steps to run the server locally (uvicorn command), open http://127.0.0.1:8000/docs, and call the SQL generation endpoint with the example JSON body for "total revenue last month". Show the example request body and what a good response looks like.

7. GIT
   - Run git status and show me what would be committed. Make sure .env, .venv, __pycache__ and any local database files are not included.
   - Do not commit until I confirm. Then suggest this commit message: "Phase 8: SQL generation with date resolver and tests"

Final report format:
- A table: Step | Done by you | Needs me to run locally | Result
- A list of bugs or risks found
- A clear final line: "Phase 8 verified" or "Phase 8 NOT verified because: ..."
- The exact PowerShell commands I should run, in order

Rules: be honest about what you could not run. Do not mark anything passed unless you actually ran it. Do not change earlier working code without explaining why. Explain in simple language.