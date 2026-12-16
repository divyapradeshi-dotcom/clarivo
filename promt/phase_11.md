Task: Build Phase 11 (React frontend) of the Clarivo project. Do ONLY Phase 11. Do NOT build Phase 12 (full results table, Recharts charts, KPI cards). Do NOT change backend logic except the small CORS change described below.

STEP 0: INSPECT FIRST (no coding yet)
- Read docs/ (especially API_DESIGN.md and the Phase 11 section of the roadmap) and the existing backend routes and schemas, mainly backend/app/routes/conversation.py and the response models.
- Find the REAL endpoints and response shapes for: creating a conversation, sending a message, loading a conversation's history, listing conversations, deleting a conversation.
- Report what you found in a short list. Use the real shapes in the frontend. Do not invent fields. If something the UI needs is missing in the backend, tell me and propose the smallest change instead of making it silently.
- Check backend CORS settings.

STEP 1: 11.1 Setup
- Create frontend/ with Vite + React (JavaScript is fine; use TypeScript only if I already use it elsewhere) + Tailwind CSS. Follow the CURRENT official Tailwind installation guide for Vite, since setup differs between Tailwind versions. Do not copy old setup steps from memory.
- Folder structure: src/api/ (one client file), src/components/, src/hooks/, src/pages/ or App.jsx.
- API base URL comes from an env variable (VITE_API_BASE_URL) with a frontend/.env.example. Never put API keys, database details or secrets in the frontend. The frontend talks ONLY to the backend.
- Backend CORS: allow only the frontend dev origin (http://localhost:5173), read from config/env. No wildcard "*".
- Make sure frontend/node_modules and frontend/.env are in .gitignore.

STEP 2: 11.2 Chat UI
- Layout: left sidebar (conversation list + New conversation button), main chat area, message input at the bottom.
- Components: ChatWindow, MessageBubble, MessageInput, ConversationSidebar, LoadingIndicator, ErrorMessage.
- Flow: if no conversation exists, create one on first message. Send the message, show a loading indicator, render the response by its "type" field.
- Response types:
  * "result": show the natural-language summary, the assumptions/defaults applied, and a simple plain preview of rows (basic table, maybe first 10 rows, labeled as a preview). The full dashboard comes in Phase 12; leave a clear placeholder component named ResultView for it.
  * "clarification": handled in 11.3.
  * "error": show the safe message in a friendly error bubble. Never show raw backend internals.
- Auto-scroll to the newest message. Enter sends, Shift+Enter makes a new line. Disable input while waiting. Prevent sending empty messages.
- Loading history: opening an existing conversation loads its messages.
- Responsive layout for laptop and mobile widths. Clean, simple design.

STEP 3: 11.3 Clarification buttons
- When the response type is "clarification", render each question with clickable option buttons.
- Clicking an option sends that answer to the same conversation endpoint and shows it as the user's message.
- Support more than one question in the same turn (up to 2). Send answers in whatever shape the backend expects (confirm in Step 0).
- Also allow typing a free-text answer if the backend supports it.
- After an option is chosen, disable the buttons of that clarification so it cannot be answered twice.

STEP 4: 11.4 SQL panel and new conversation
- SqlPanel: collapsible "Show generated SQL" section under each result message, with monospaced formatting and a Copy button. Collapsed by default.
- Show tables_used and assumptions if the backend returns them.
- New conversation button: creates a fresh conversation, clears the chat, no state carried over.
- Optional if the backend already supports it: delete conversation.

QUALITY RULES
- Small reusable components, no unnecessary libraries (no Redux, no UI kits). Use React state/hooks and fetch.
- Handle network failure (backend down) with a friendly message and a retry option.
- Render all text as text. Do not use dangerouslySetInnerHTML.
- Accessibility basics: labels, focus states, keyboard usable buttons.
- Add tests only if cheap: Vitest + React Testing Library for MessageBubble, clarification buttons and the API client with mocked fetch. If you add tests, run them.

VERIFICATION
- Run npm run build and npm run lint (if configured) and report the output.
- You cannot reach the network in your sandbox. Do not claim the app works end to end. Give me exact PowerShell commands to run locally:
  1) Backend: docker compose up -d db, then uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
  2) Frontend: cd frontend, npm install, npm run dev, then open http://localhost:5173
- Give me a manual test checklist:
  * Ask "total revenue last month" -> a result with summary and SQL panel.
  * Ask "show me the sales performance" -> clarification buttons appear, click one, get a result.
  * Ask "delete all orders" -> a safe error, nothing executed.
  * Click New conversation -> the chat is cleared.
  * Stop the backend and send a message -> a friendly error with retry.

FINAL REPORT
- What you built, a file list, what you tested and what you could not test in the sandbox.
- Any backend gaps or API mismatches you found.
- A clear final line: "Phase 11 complete (needs local verification)" or "Phase 11 NOT complete because: ..."

Rules: do only Phase 11, explain simply, don't change earlier working code without telling me, and don't mark anything tested unless you actually ran it.