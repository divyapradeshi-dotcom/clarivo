Task: Build Phase 12 (Dashboard and visualization) of the Clarivo project. Do ONLY Phase 12. Do NOT change backend logic. If you find a backend gap, report it and propose the smallest fix instead of changing it silently.

STEP 0: INSPECT FIRST (no coding yet)
- Read docs/ (Phase 12 section of the roadmap) and the existing frontend from Phase 11, especially the ResultView placeholder, MessageBubble and the API client.
- Read the backend Phase 10 response models (result formatter, chart selector, summary generator). Find the REAL shape of: columns, rows, row_count, truncated, chart/visualization config (chart_type, title, x_field, y_fields, series, kpi {label, value, unit}), summary, assumptions, sql.
- Report what you found in a short list. Use the real field names. Do not invent fields.
- Check which versions of React and Recharts are installed or compatible, and follow the CURRENT official Recharts docs for that version. Do not rely on memory for the API.

STEP 1: 12.1 Result table
- Component ResultTable that renders columns and rows from the response.
- Features: sticky header, horizontal scroll for wide tables, client-side sorting by clicking a column header, pagination (for example 10 / 25 / 50 rows per page), row count display.
- Show a clear notice when the backend says truncated is true (for example "Showing the first N rows. Results were limited.").
- Format values: numbers with thousands separators, currency columns with 2 decimals where the column name suggests money (revenue, total, price, cost, profit, amount), dates in a readable format, null shown as a dash. Do not change the underlying data, only the display.
- Right-align numeric columns, left-align text.
- Empty result state: friendly message such as "No rows matched your question."
- Add a "Download CSV" button that exports the currently returned rows. Escape quotes and commas correctly, and protect against CSV formula injection by prefixing cells that start with =, +, - or @ with a single quote.
- Render all values as text. Never use dangerouslySetInnerHTML.

STEP 2: 12.2 Recharts charts
- Component ChartView that reads the backend visualization config and renders:
  * "line": LineChart with x_field and one or more y_fields.
  * "bar": BarChart with x_field and y_fields. Long category labels must not overlap (rotate or truncate with a tooltip).
  * "table" or unknown chart_type: no chart, table only.
- Tooltips, legend (only when more than one series), axis labels from field names, readable number formatting on axes, responsive container that fits the chat width.
- Cap the points drawn at 50, as the backend already does. If more arrive, show the first 50 and note it.
- Add a toggle "Chart / Table" so the user can switch views. Default to the chart when chart_type is line or bar, otherwise the table.
- If the visualization config references a field that does not exist in the columns, do not crash. Fall back to the table and log a console warning.
- Use a small, accessible color palette that works for color-blind users.

STEP 3: 12.3 KPI cards
- Component KpiCard showing label, formatted value and unit (currency, percent, count).
- Use it when chart_type is "kpi". Render a clean, large-number card, with the summary text below it.
- Format large numbers sensibly (for example 1,234,567.89) and keep the exact value available in a tooltip or title.
- If the backend returns several KPI values, show them in a responsive grid.

STEP 4: Wire it together
- Replace the ResultView placeholder with a real component that composes: summary text, assumptions/defaults list, KpiCard or ChartView, ResultTable, and the existing SqlPanel.
- Layout order: summary, KPI or chart, table, then the collapsible SQL panel.
- Keep everything inside the chat message flow so earlier results stay visible when the user asks follow-up questions.
- Handle loading, error and empty states without crashing.

QUALITY RULES
- Only add Recharts if it is not already installed. No other new libraries (no table libraries, no UI kits). Write the table and pagination yourself.
- Small, reusable components. Put formatting helpers in one file (src/utils/format.js) so they can be tested.
- Responsive for laptop and mobile widths.
- Accessibility: table headers use th with scope, buttons are keyboard usable, charts have a text alternative (for example an aria-label that summarizes the chart title).
- Add tests (Vitest + React Testing Library if already set up in Phase 11): format helpers, sorting, pagination, CSV export (including the formula-injection case), ChartView fallback when a field is missing, KpiCard rendering, and empty state. Run them.

VERIFICATION
- Run npm run build, npm run lint and the tests. Report the real output.
- You cannot reach the network or database in your sandbox. Do not claim the dashboard works end to end. Give me exact PowerShell commands to run locally:
  1) docker compose up -d db
  2) uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
  3) cd frontend; npm install; npm run dev; open http://localhost:5173
- Give me a manual test checklist:
  * "Total revenue last month" -> a KPI card with a correct, formatted number.
  * "Revenue by product category for last quarter" -> a bar chart plus a table, and the toggle works.
  * "Average order value by month for the last 6 months" -> a line chart.
  * "Top 5 customers by total spend this year" -> a table or bar chart, sorting works.
  * A question with no matching rows -> a friendly empty state.
  * A question returning many rows -> pagination works and the truncated notice appears.
  * Download CSV opens correctly in Excel and the numbers match the table.
  * Narrow the browser window -> the layout stays usable.
  * Compare the KPI and table numbers with the same SQL run in DBeaver. They must match exactly.

FINAL REPORT
- What you built, a file list, tests you ran, what you could not test in the sandbox, and any backend gaps found.
- A clear final line: "Phase 12 complete (needs local verification)" or "Phase 12 NOT complete because: ..."

Rules: do only Phase 12, explain simply, don't change earlier working code without telling me, and don't mark anything tested unless you actually ran it.