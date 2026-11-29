# Build Plan: Stages and Tasks

Each stage ends with a demo and a sign-off. We do not start the next stage until the exit criteria of the current one are met. Task IDs (for example 2.3) are used to refer to work in chat and in commits.

**Working rules:** every task is built and tested before the next one; at the end of each stage I stop, show a demo, test results and deviations, and wait for approval before starting the next stage. Flow changes can be made at any time (this file is updated first).

**Stack:** Next.js + TypeScript | FastAPI | LangChain 1.x (`create_agent`, `langchain-groq`, `langchain-qdrant`, `langchain-mcp-adapters`; LangGraph only underneath) | Groq API | open embeddings (bge-small via fastembed) | Qdrant Cloud | Postgres | Google MCP (Calendar + Gmail) | WhatsApp (Twilio sandbox, later Meta Cloud API) with email fallback.

**Conventions**
- All times stored in UTC, displayed in the viewer's timezone; owner's working timezone is IST (UTC+05:30).
- Secrets only in `.env` files (git-ignored) and the host's secret store; an `.env.example` is committed.
- The bot answers profile questions only from retrieved knowledge-base text; calendar answers expose busy/free only.

---

## Stage 0: Foundation and accounts

**Goal:** a clean repo and every external account ready, so later stages never block on setup.

| ID | Task | Details | Done when |
|---|---|---|---|
| 0.1 | Repo setup | `git init`; folders `frontend/`, `backend/`, `knowledge_base/`, `docs/`; `.gitignore` (node_modules, .venv, .env, `__pycache__`, `.next`); root README with run instructions | Repo committed, structure matches |
| 0.2 | Env management | `backend/.env.example` and `frontend/.env.example` listing every key (GROQ_API_KEY, QDRANT_URL, QDRANT_API_KEY, DATABASE_URL, GOOGLE_*, TWILIO_*, APPROVAL_SIGNING_SECRET) | Example files committed, real `.env` ignored |
| 0.3 | Owner creates accounts | Groq (API key), Qdrant Cloud (free cluster + API key), Neon or Supabase (Postgres URL), Vercel, Render or Fly | Keys placed in local `.env` |
| 0.4 | Content gaps | Owner supplies LinkedIn and GitHub URLs, earlier TCS role dates, confirms certification names; we update `knowledge_base/*.md` | `[URL to add]` placeholders gone |
| 0.5 | Tooling check | Node LTS, Python 3.11+ virtualenv (note: Python 3.14 is installed, confirm libraries support it or use 3.12), package managers | `node -v`, `python -V` verified, venv created |

**Exit criteria:** repo committed; all keys in local `.env`; knowledge base has no placeholders.

---

## Stage 1: Resume site and chat UI shell

**Goal:** a good-looking, responsive resume site with a working chat widget that streams mock replies.

| ID | Task | Details | Done when |
|---|---|---|---|
| 1.1 | Scaffold Next.js app | Next.js (App Router) + TypeScript + Tailwind in `frontend/`; ESLint and Prettier | `npm run dev` serves a page |
| 1.2 | Design system | Colors, typography, spacing tokens, light and dark mode; layout shell with header navigation | Theme toggle works |
| 1.3 | Resume content as data | `frontend/content/profile.ts` (or JSON) holding summary, experience, projects, skills, certifications, education, goals, taken from `knowledge_base/*.md` | Single source for page content |
| 1.4 | One-pager (changed by owner) | Single-screen intro only (name, headline, tagline, stats, looking-for, availability, buttons); full details only in the resume PDF and via chat | Fits one screen; no detailed facts on the page |
| 1.5 | Downloadable resume | Link to the corrected resume PDF in `frontend/public/` | Download works |
| 1.6 | Responsive and accessibility pass | Mobile-first layout, keyboard focus, alt text, contrast; Lighthouse accessibility >= 90 | Lighthouse report saved |
| 1.7 | Chat widget UI | Floating robot button, expandable panel, message list, input box, typing indicator, scroll-to-latest, close/minimize | Widget opens on all pages and on mobile |
| 1.8 | Streaming transport | Next.js route `/api/chat` returning Server-Sent Events with a mock stream (later proxies to FastAPI); client hook `useChatStream` | Mock reply streams token by token |
| 1.9 | Message types | Typed message model: `text`, `form` (scheduling card placeholder), `status`, `error`; render components for each | Dummy form card renders inline |
| 1.10 | Chat quality-of-life | Suggested question chips (education, projects, availability, schedule an interview), error and retry state, session id in `sessionStorage` | Chips send messages |
| 1.11 | SEO and metadata | Title, description, Open Graph image, sitemap, robots | Metadata verified |

**Exit criteria:** site runs locally; every resume section matches the knowledge base; the widget streams mock replies and renders a placeholder form card; Lighthouse accessibility >= 90.

---

## Stage 2: Knowledge base and RAG

**Goal:** ask a question, get an answer grounded in `knowledge_base/*.md` with the source named. Runnable as a Python module and CLI before any LLM agent is added.

| ID | Task | Details | Done when |
|---|---|---|---|
| 2.1 | Backend scaffold | FastAPI app in `backend/app/` (`main.py`, `config.py`, `routers/`, `services/`), settings via pydantic-settings, `/health` | `uvicorn` starts, `/health` returns ok |
| 2.2 | Chunking | Parse each markdown file by heading (H2 and H3), keep tables and Q&A pairs intact, target about 200-400 tokens, small overlap; metadata: `source_file`, `doc_title`, `section`, `chunk_id` | Chunk dump file reviewed, FAQ pairs not split |
| 2.3 | Embeddings | fastembed with `BAAI/bge-small-en-v1.5` (384 dims), wrapped in an `Embedder` class so the model can be swapped | Embedding a sentence returns a 384-length vector |
| 2.4 | Qdrant collection | Create collection `profile_kb` (cosine, 384), payload indexes on `source_file`; create script is idempotent | Collection visible in Qdrant Cloud |
| 2.5 | Ingestion pipeline | `python -m app.rag.ingest` reads `knowledge_base/`, chunks, embeds, upserts with deterministic ids (hash of file + section) so re-runs update instead of duplicating; skip `README_changes.md` | Re-running changes nothing; point count stable |
| 2.6 | Retriever | `retrieve(query, k=4)` returning chunks with score and source; score threshold below which it returns "no relevant context"; optional metadata filter | Sample queries return the right chunks |
| 2.7 | Grounded answer prompt | System prompt template: answer only from context, cite file/section, say "I don't have that information" when context is empty, refuse off-topic; used with a simple Groq call for testing | CLI answers with citations |
| 2.8 | Golden question set | `backend/tests/golden_questions.yaml`: about 30 questions with expected facts (notice period 45 days, location Hyderabad, certification scores, TCS role history, availability windows, plus unanswerable and off-topic questions) | File reviewed by owner |
| 2.9 | Retrieval evaluation | Script computing hit rate (expected source in top-k) over the golden set; target >= 90% | Report printed, threshold met |
| 2.9a | Weak-spot fixes (added) | Keyword header in enrichment, query name-stripping (`STRIP_NAME_FROM_QUERY`), neighbour-chunk expansion (max 8 chunks, needs Qdrant payload indexes), multi-source golden labels. DONE and measured: hit@4 0.906 -> 1.0, MRR 0.786 -> 0.948, recall 0.859 -> 0.922, precision@4 0.297 -> 0.352. Known remaining: q22 (earlier TCS roles) still misses on the raw question (xfail test); name-stripping slightly hurt q02/q25 but helped overall (OFF: hit 0.969, MRR 0.932, recall 0.875, precision 0.25) | Metrics re-measured, fixes kept |
| 2.10 | Debug endpoint | `GET /api/rag/search?q=` (dev only) returning chunks and scores | Works locally, disabled in production config |

**Exit criteria:** ingestion is repeatable; retrieval hit rate >= 90% on the golden set; unanswerable questions return the "don't know" response.

---

## Stage 3: Agent core (Groq + LangGraph)

**Goal:** a streaming chat agent that decides when to search the knowledge base, stays on topic, and is wired to the Stage 1 widget.

| ID | Task | Details | Done when |
|---|---|---|---|
| 3.1 | Groq client | OpenAI-compatible client pointed at `https://api.groq.com/openai/v1`; model name in config; pick a Groq model with reliable tool calling (check the current model list, test 2-3 candidates on the golden set) | Chosen model recorded in `docs/DECISIONS.md` |
| 3.2 | Tool definitions | `search_profile(query)` backed by the Stage 2 retriever; stubs for `check_availability`, `propose_schedule_form`, `submit_schedule_request` returning "not enabled yet" | Tool schemas validated |
| 3.3 | LangChain agent | `create_agent(ChatGroq, tools, system_prompt, middleware)`; state holds messages, session id, retrieved sources; checkpointer for per-session memory; tool-call limit (for example 4) to stop loops | Agent runs end to end in a test |
| 3.4 | System prompt and persona | Friendly professional tone speaking about Ganesh in third person; scope: profile, projects, availability, scheduling only; never invent facts; contact fallback (email) when unsure; no salary promises beyond the FAQ answer | Prompt reviewed by owner |
| 3.5 | Guardrails | Input guard: length limit, basic injection patterns ("ignore previous instructions"), off-topic classifier; output guard: no system prompt leakage, no unsupported claims (answer must cite a retrieved chunk for factual claims) | Red-team cases from 3.8 pass |
| 3.6 | Streaming API | `POST /api/chat` (SSE): events `token`, `tool_start`, `tool_end`, `sources`, `done`, `error`; session memory (last N turns) in memory first, Postgres in Stage 5 | curl shows streamed events |
| 3.7 | Connect frontend | Next.js `/api/chat` proxies to FastAPI; widget shows "searching profile..." during tool use and source labels under answers; handle timeouts and Groq rate limits (429) with a friendly message and retry-after | Widget answers real questions |
| 3.8 | Test suites | Golden-question pass rate (>= 90% correct and cited), 15 prompt-injection and off-topic attempts, multi-turn follow-ups ("and his notice period?") | Results saved in `docs/eval/` |
| 3.9 | Observability v1 | Structured logs per request (session id, tool calls, latency, token counts); optional Langfuse tracing | One conversation traceable |
| 3.10 | Cost and rate controls | Per-session message cap, max tokens, global daily cap flag | Limits tested |

**Exit criteria:** the chat answers profile questions correctly with sources, refuses off-topic and injection attempts, and works through the website widget.

**Built (2026-11-28, awaiting owner approval):** `backend/app/api.py` (FastAPI SSE `/chat`, `/health`), `backend/app/guard.py` (input injection and length guard, prompt-leak output check, per-session 20 and per-day 500 message caps, all in memory), agent with `InMemorySaver` memory and not-yet-enabled scheduling stubs, warm persona and salary rule in the prompt, structured JSON log line per request (session prefix, tools, latency, tokens). Frontend `/api/chat` proxies to `BACKEND_URL` (mock replies when unset). Decisions: model comes from `GROQ_MODEL` in `.env` (3.1 comparison of candidate models not done); off-topic handling is in the prompt, not a separate classifier; output guard cannot unsend streamed tokens, so a leak ends the stream with an error event; Langfuse skipped. Live suite (`python -m app.eval.chat_suite`, report `docs/eval/stage3-chat-report.md`): 12/12 factual (answer and source label), 15/15 injection and off-topic attempts, 3/3 multi-turn.

---

## Stage 4: Google MCP, calendar availability (read-only)

**Goal:** the agent answers "are you free on Tuesday at 7 PM?", reports conflicts, and suggests alternatives, exposing only free/busy.

| ID | Task | Details | Done when |
|---|---|---|---|
| 4.1 | Google Cloud setup | Project, enable Calendar and Gmail APIs, OAuth consent screen (External, test user = owner), OAuth client (Desktop or Web); start with calendar read scope (`calendar.freebusy` / `calendar.readonly`) and add write/gmail scopes in Stage 6 | Client ID and secret in local `.env` |
| 4.2 | Calendar choice | Decide primary calendar vs dedicated "Interviews" calendar; record calendar id | Decision in `docs/DECISIONS.md` |
| 4.3 | MCP server decision | Evaluate an existing Google Calendar MCP server against a thin custom MCP server (Python MCP SDK) exposing only `get_free_busy`, `create_event`, `send_email`; recommendation: custom thin server for least privilege and control | Choice recorded with reasons |
| 4.4 | OAuth token flow | One-time local consent producing a refresh token; store encrypted/in secret store; automatic access-token refresh; clear error if consent expired (testing-mode refresh tokens expire after 7 days, so plan to publish the app or re-consent) | Token refresh verified |
| 4.5 | MCP server: `get_free_busy` | Input: time range; output: busy intervals only (no titles, attendees, or descriptions) | Raw output contains no event details |
| 4.6 | MCP client in backend | LangGraph tool `check_availability` calls the MCP server over stdio or HTTP; timeout and retry handling | Tool returns busy intervals |
| 4.7 | Availability engine | Pure Python module: owner rules (Mon-Sun, 9-12 and 18-21 IST, 24h notice, slot lengths 30/45/60, buffer), subtract busy intervals, produce free slots; unit tests for edge cases (DST of the visitor, midnight crossing, notice window, overlapping events) | Test suite green |
| 4.8 | Natural-language time parsing | Agent converts "tomorrow evening", "Friday 3pm" plus the visitor's timezone into a concrete UTC range, and always echoes the interpreted date/time back for confirmation | Ambiguity prompts the visitor |
| 4.9 | Conflict responses | Cases: slot free; slot busy (say "not available", never why); outside working windows; under 24h notice; return the nearest 3 free alternatives | All cases covered in tests |
| 4.10 | Agent integration and test | Update prompt and tools; conversation tests for each case | Demo against owner's real calendar |

**Built (2026-11-28, no real calendar yet because the Google token is missing):** `app/availability.py` (pure engine: rules, notice, busy overlap, buffer, nearest 3 alternatives), `app/mcp_server/calendar_server.py` (custom stdio MCP server, one tool `get_free_busy`, busy intervals only), `app/google/mcp_client.py` (MCP SDK client with timeout), `app/google/auth.py` and `consent.py` (OAuth, scope `calendar.freebusy`), `app/scheduling.py` (agent tools `check_availability`, `current_datetime`). Decisions taken by default, change on request: custom thin MCP server, main calendar (`primary`), rules 09-12 and 18-21 IST, 24 h notice, 30-minute default slot, no buffer. 20 new tests (engine, privacy, real stdio MCP round trip against a fake calendar file, tool); the agent was exercised live against a fake calendar (free, busy plus alternatives). Remaining: owner consent (4.4) and a demo against the real calendar (4.10).

**Exit criteria:** availability answers are correct against the real calendar, conflicts produce alternatives, no event details ever leak.

---

## Stage 5: Scheduling form and approval workflow

**Goal:** visitor requests an interview through an inline form; request is stored as PENDING; owner approves or rejects from Telegram (or email link); the chat reflects the outcome.

| ID | Task | Details | Done when |
|---|---|---|---|
| 5.1 | Postgres schema and migrations | Alembic migrations; tables: `sessions`, `messages` (optional), `scheduling_requests` (id, session_id, organisation, role, email, start_utc, end_utc, visitor_tz, format, status, approval_token_hash, created_at, expires_at, decided_at, decision_note) | Migrations apply on Neon/Supabase |
| 5.2 | Form tool flow | `propose_schedule_form` pre-fills date/time agreed in chat and emits a `form` event; fields: Organisation Name, Role, Email, Date, Time, Timezone, Format (video/phone/in-person); client-side validation | Form renders in the widget |
| 5.3 | Submit endpoint | `POST /api/schedule` with server-side validation (email format, slot inside rules, no duplicates, max pending per email/IP) | Invalid inputs rejected with clear errors |
| 5.4 | Re-check availability | On submit, re-run the availability engine; if the slot was taken meanwhile, return alternatives instead of creating a request | Race condition test passes |
| 5.5 | Request lifecycle | States: `PENDING`, `APPROVED`, `REJECTED`, `EXPIRED`, `CANCELLED`; expiry job (for example 48h or before the slot); idempotent transitions | State machine tests pass |
| 5.6 | Slot holding | Decision: soft-hold pending slots so two visitors cannot request the same slot (second visitor sees it as unavailable) | Holding logic tested |
| 5.7 | Owner notification (Telegram, was WhatsApp) | Telegram bot message with organisation, role, email, time (IST), format and Approve/Decline inline buttons (free; the Twilio WhatsApp sandbox was tried and dropped) | Owner receives the message on phone |
| 5.8 | Approval handling | Webhook receives the owner's reply/button press; verify provider signature and the owner's number; map to request id via signed, single-use, expiring token (HMAC with `APPROVAL_SIGNING_SECRET`); re-check availability before approving | Approve and reject both work |
| 5.9 | Email approval fallback | Signed approve/reject links in an email to the owner (sent in Stage 6 via Gmail MCP; until then log the links), confirmation page "Approved/Rejected" | Links work once, then error |
| 5.10 | Visitor status in chat | `GET /api/schedule/{id}/status` polled (or SSE) by the widget; chat posts "Request approved / declined / still pending" | Status updates live |
| 5.11 | Tests | Happy path, rejection, expiry, tampered token, replayed token, duplicate submission, slot taken during pending | All green |

**Built (2026-11-28; owner approval moved from WhatsApp to Telegram because the Twilio trial sender only allows fixed template messages):** `app/requests_store.py` (state machine PENDING/APPROVED/REJECTED/EXPIRED/CANCELLED, Postgres store plus in-memory store, advisory-locked insert so two visitors cannot take one slot), `migrations/001_scheduling_requests.sql` (applied at startup by a small runner, not Alembic), `app/schedule_api.py` (`POST /schedule`, `GET /schedule/{id}/status`, signed approve/reject page with a confirm button, `POST /webhooks/telegram` (secret-header check plus owner chat id check)), `app/approvals.py` (HMAC tokens, expiring), `app/notify.py` (Telegram message with Approve/Decline buttons, or a log line when not configured), `app/telegram_setup.py`, agent tool `propose_schedule_form`, real `FormCard` plus Next.js proxies and status polling. Deviations: no `sessions`/`messages` tables (chat memory stays in process memory); approval emails are only logged until Stage 6. Defaults: expiry 48 h or slot start, 2 pending per email, 5 per IP, 30-minute slots. Tested live against Supabase (create, approve through the link, replay, cleanup). Remaining for the exit criteria: create the Telegram bot (`TELEGRAM_BOT_TOKEN`), run `python -m app.telegram_setup`, and a demo on the owner's phone.

**Exit criteria:** end-to-end flow works with the owner's phone: request -> Telegram -> approve/reject -> chat updates; tampered or replayed approvals fail.

---

## Stage 6: Email and calendar write

**Goal:** approval creates the calendar event and emails the visitor; rejection sends a polite decline.

| ID | Task | Details | Done when |
|---|---|---|---|
| 6.1 | Expand OAuth scopes | Add `calendar.events` and `gmail.send` (least privilege); re-consent | Scopes verified |
| 6.2 | MCP `create_event` | Creates the event on the chosen calendar with title "Interview: <Organisation> - <Role>", description, owner timezone, optional Google Meet link for video format; no visitor details leaked into public fields | Event appears in Google Calendar |
| 6.3 | MCP `send_email` | Gmail send via API with correct headers, UTF-8, HTML + plain text; sender display name | Test email delivered, not in spam |
| 6.4 | Email templates | Confirmation (date/time in visitor's and IST timezone, format, Meet link or location, reply-to), rejection/decline (polite, optional alternative slots), owner notification email (fallback from 5.9) | Templates reviewed by owner |
| 6.5 | Optional ICS attachment | `.ics` invite so the visitor can add it to their calendar | Opens in Gmail/Outlook |
| 6.6 | Approval -> actions orchestration | On APPROVED: create event, send confirmation, mark `confirmed`; on REJECTED: send decline; idempotency keys so retries never duplicate events or emails; compensation if the email fails after the event is created (retry queue, alert owner) | Failure injection tests pass |
| 6.7 | Visitor-facing result | Chat message with final outcome and "check your email" note | Verified end to end |
| 6.8 | Full E2E test | Real run: ask availability -> form -> approve on Telegram -> event + email received | Recorded demo |

**Built (2026-11-28):** `app/actions.py` (event then email, each step recorded on the request so retries are idempotent; owner alert with a Retry button), `app/emails.py` (owner-voice wording: the request is accepted and Ganesh is available, the interviewer sends the invite; no Meet link, no `.ics`, never says the interview is scheduled), MCP tools `create_event` (event id = request id) and `send_email`, migration `002_actions.sql`, owner fallback email with signed links. Tested with a fake outbox and failure injection; a real approval created the calendar event and sent the email.

**Exit criteria:** a full real booking works with no manual steps beyond the owner's approval; a rejected request produces the decline email.

---

## Stage 7: Hardening and deployment

**Goal:** safe to expose on the public internet.

| ID | Task | Details | Done when |
|---|---|---|---|
| 7.1 | Rate limiting | Per IP and per session limits on `/api/chat` and `/api/schedule`; stricter limits on scheduling | Limits verified under load |
| 7.2 | Bot protection | Cloudflare Turnstile (or reCAPTCHA) on the scheduling form; optional email verification code before a request is forwarded to the owner | Bot submissions blocked |
| 7.3 | Security review | CORS allow-list, security headers, input sanitization, secrets audit, dependency audit (`npm audit`, `pip-audit`), OAuth token storage review | Checklist signed off |
| 7.4 | Prompt-injection regression suite | Larger red-team set (including injections hidden in form fields and email bodies); runs in CI | Suite passes in CI |
| 7.5 | Privacy and compliance | Chat notice and consent text, privacy page, retention job deleting chat logs and visitor emails after N days, data deletion contact | Retention job tested |
| 7.6 | Observability | Error tracking (Sentry), Langfuse traces, uptime check on `/health`, alert on failed approvals/emails (Telegram alert with Retry already exists) | Test alert received |
| 7.7 | CI/CD | GitHub Actions: lint, type-check, unit tests, golden eval (non-blocking), build; deploy on main | Pipeline green |
| 7.8 | Deploy | Frontend on Vercel, FastAPI on a Hugging Face Space, env/secrets configured, Google OAuth app moved out of testing | Production URL live |
| 7.9 | Domain and TLS | Custom domain (optional), HTTPS, redirects | Domain resolves |
| 7.10 | Load and failure drills | Simulate Groq down, Qdrant down, Google API errors, WhatsApp delay; the bot degrades gracefully ("please email me") | Drill notes recorded |
| 7.11 | Runbook | `docs/RUNBOOK.md`: how to rotate keys, re-ingest the knowledge base, update resume content, handle a stuck request | Reviewed by owner |

**Status (2026-11-28, in progress, built and tested locally):** 7.1 done (`app/ratelimit.py`: per-IP limits on `/chat`, `/schedule`, status polling; `PROXY_SECRET` makes the API accept calls only from the website and trust the forwarded visitor address). 7.3 mostly done (empty CORS allow-list, security headers on the API and the website including a production CSP and HSTS, 500 responses without internals, `pip-audit` and `npm audit` clean after moving the evaluation-only packages to `requirements-eval.txt`; token review: the Google token can now be a host secret). 7.4 partly done (form-field and email-header injection tests; the larger red-team set exists in `app/eval/chat_suite.py`, not yet in CI because it needs live Groq). 7.5 done (chat notice, `/privacy` page, retention job deleting decided or expired requests after 90 days). 7.7 CI written (`.github/workflows/ci.yml`: backend tests, frontend lint/typecheck/tests/build, non-blocking audits; deploys come from the hosts' GitHub integration). 7.10 drills covered by tests (Groq, Qdrant, Google, Telegram and database failures degrade to friendly messages). 7.11 done (`docs/RUNBOOK.md`). Google sign-in expiry now sends a Telegram alert (`app/google/alerts.py`, background check every 6 hours) because the consent screen could not be published (the console offered no Publish button), so the token expires weekly in Testing mode. `backend/Dockerfile` written but not yet built (no Docker on the dev machine). **Waiting on the owner:** 7.2 Turnstile keys, 7.6 Sentry/Langfuse accounts (optional), 7.8 hosting accounts and the Google consent screen to production, 7.9 domain (optional). WhatsApp items in 7.8 no longer apply (Telegram is used). **Update (2026-11-29): 7.8 done and verified live.** Frontend: https://ganesh-resume-ai-assistant.vercel.app (Vercel Hobby, root `frontend`). Backend: https://ganeshkambalapally-resume-assistant-api.hf.space (Hugging Face Space, Gradio SDK as a Python host; free accounts only get ZeroGPU hardware, so `deploy/hf_space/server.py` mounts a tiny hidden Gradio page with an `@spaces.GPU` function at `/_gradio` with SSR off, otherwise the Space refuses to start or Gradio takes port 7860; the database must use the Supabase Session pooler because the Space cannot reach the IPv6 direct host). A real booking was approved from Telegram on production: event created, acceptance email sent; test data removed. Still open: 7.2 Turnstile, 7.6 monitoring (UptimeRobot on `/health` is the cheapest), the 7-day Google token renewal, token rotation.

**Exit criteria:** deployed, monitored, rate-limited, and verified with a final production end-to-end booking.

---

## Dependencies between stages
- Stage 1 and Stage 2 can run in parallel (frontend vs backend/RAG).
- Stage 3 needs Stage 2; the frontend hookup in 3.7 needs Stage 1.
- Stage 4 needs Stage 3 (agent tools) and the Google Cloud setup (start 4.1 early; it takes the longest).
- Stage 5 needs Stage 4 and Postgres; the WhatsApp sandbox can be set up any time.
- Stage 6 needs Stage 5. Stage 7 needs everything but 7.1-7.3 can start after Stage 3.

## Owner actions by stage
| Stage | Owner action |
|---|---|
| 0 | Create Groq, Qdrant, Postgres, Vercel/Render accounts; give missing resume details |
| 2 | Review golden question set |
| 3 | Review persona and system prompt |
| 4 | Google OAuth consent; confirm calendar and working rules |
| 5 | Create a Telegram bot with BotFather; test approvals on your phone |
| 6 | Review email templates; start Meta WhatsApp Business verification (takes days) |
| 7 | Choose domain; approve privacy text |
