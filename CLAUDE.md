# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Web-based resume for Ganesh Kambalapally with an AI chat assistant. The assistant answers profile questions via RAG, checks Google Calendar availability (free/busy only), and takes interview requests that the owner approves from Telegram before the requester is emailed. The build follows `docs/STAGES.md` (Stages 0-7, numbered tasks); `docs/PLAN.md` holds architecture and stack decisions, `docs/STAGE1_REPORT.md` the Stage 1 results, `docs/archive/` the original plan and open-items list.

## Working agreement with the owner

- Build and test each task before the next. After each stage, stop and show a demo, test results and deviations, and wait for approval before starting the next stage. The owner changes the flow at runtime: update `docs/STAGES.md` first, then build.
- No external side effects (real emails, Telegram messages, calendar events, deployments, pushing to GitHub) without confirmation at that moment. Test requests create real calendar events and send real emails: clean them up afterwards (delete the rows in `scheduling_requests` and the calendar event).
- Never print, log or paste secrets. Check that a `.env` value is set by its length, not its content. Never put real keys in `.env.example`.
- Stack: Next.js + TypeScript, FastAPI, LangChain 1.x with Groq, Qdrant Cloud, Postgres (Supabase), a custom Google MCP server, Telegram approval.

## Current state

Stages 1-6 are built and approved (Stage 6 was verified live: approval creates the calendar event and sends the acceptance email). Stage 7 (hardening and deployment) is in progress: rate limits, `PROXY_SECRET`, security headers, retention, privacy page, CI, Dockerfile and `docs/RUNBOOK.md` are built. **Deployed and verified live (2026-11-29):** website on Vercel (`https://ganesh-resume-ai-assistant.vercel.app`, root `frontend`), API on a Hugging Face Space (`https://ganeshkambalapally-resume-assistant-api.hf.space`, redeploy with `scripts/deploy_hf_space.py --push`, `HF_TOKEN` in the owner's own terminal). Turnstile and monitoring are still open (see `docs/STAGES.md`). Do not run the local backend while the Space is live: both register the same Telegram webhook. The repo is public, so private data must stay out of it (see Repository policy).

## Commands

Frontend (run from `frontend/`):
- `npm run dev` serves on port 3000, or the next free port. Port 3000 is taken here by an unrelated PM2 app, so Next moves to 3001.
- `npm run lint`, `npm run typecheck`, `npm run build`, `npm test` (vitest; single test: `npx vitest run -t "handles CRLF"`).
- Browser smoke test (Playwright on the system Chrome, plus axe accessibility): build, run `BACKEND_URL= npm run start -- -p 3100` (empty `BACKEND_URL` forces mock replies), then `npm run e2e`. It targets the production build.
- Run `npm run build` and `npm run dev` in separate cycles: stop the dev server and `rm -rf .next` before restarting dev after a build, or it serves stale CSS.

Backend (from `backend/`, Python 3.14; activate `.venv`; set `PYTHONIOENCODING=utf-8` on Windows):
- Setup: `pip install -r requirements.txt`, copy `.env.example` to `.env`, fill it. RAGAS and its helpers live in `requirements-eval.txt` (not needed to run or deploy); it was installed with `--no-deps` (its `scikit-network` dependency does not build on 3.14), so do not reinstall it with dependencies.
- `uvicorn app.api:app --port 8000` serves the API. The first start takes about 30 s (models and database).
- `python -m pytest -q` runs everything (about 3 minutes; the real MCP subprocess tests are slow). Tests use a throwaway local Qdrant, a scripted fake LLM, an in-memory store and a fake outbox file, so they need no keys and send nothing. Tests needing the private corpus skip when `pdfs_corrected/` has no PDFs.
- `python -m app.rag.ingest [--recreate]` indexes `pdfs_corrected/*.pdf` (regenerate them from `knowledge_base/*.md` with `python scripts/md2pdf.py` first when the markdown changed). Qdrant Cloud if `QDRANT_URL` is set, else local `.qdrant_local/`.
- `python -m app.eval.run_ragas retrieval` (no LLM) writes `docs/eval/stage2-rag-report.*`; `python -m app.eval.chat_suite` runs the live chat suite against a running server and writes `docs/eval/stage3-chat-report.md`; `python -m app.eval.build_golden` rebuilds the golden dataset.
- `python -m app.google.consent` is the one-time Google sign-in (scopes in `GOOGLE_SCOPES`; token in git-ignored `backend/.google_token.json`). In "Testing" status the token expires after 7 days: rerun it. `python -m app.telegram_setup` finds the owner's chat id (after pressing Start in the bot) and registers the webhook.

## Architecture

**Two content sources that must stay in sync.** `frontend/src/content/profile.ts` drives the website; `knowledge_base/*.md` (private, local) feeds RAG. `frontend/src/content/profile.test.ts` cross-checks them. Change a fact in both places.

**Chat protocol:** Server-Sent Events whose `data:` lines are JSON `ChatEvent`s (`token`, `tool_start`, `tool_end`, `sources`, `form`, `status`, `done`, `error`), typed in `frontend/src/lib/chat-types.ts`, parsed by `src/lib/sse.ts`, consumed by `components/chat/useChatStream.ts`. `src/app/api/chat/route.ts` proxies to FastAPI when `BACKEND_URL` is set (`frontend/.env.local`) and serves mock replies (`src/lib/mock-chat.ts`) otherwise; `/api/schedule` and `/api/schedule/[id]` do the same for requests and status polling. The widget has minimize (keeps the conversation) and close (clears it and starts a new session).

**Backend modules (`backend/app/`)**
- `api.py`: FastAPI app, `/chat` SSE streaming, lifespan wiring (store, notifier, agent, Telegram webhook registration). `guard.py`: input guard (length, injection patterns), prompt-leak output check, per-session (20) and per-day (500) caps.
- `rag/`: `loader.py` (PyMuPDF) -> `chunking.py` (300/100) -> `enrich.py` (metadata, "Document | Section" header, keyword line) -> `store.py` (FastEmbed bge-small dense + BM25 sparse, one Qdrant collection, payload indexes) -> `retriever.py` (strips the owner's name, hybrid search, neighbour expansion) -> `agent.py` (LangChain `create_agent`; `search_profile`, `check_availability`, `current_datetime`, `propose_schedule_form`; `ModelFallbackMiddleware`; in-memory checkpointer per session).
- `ratelimit.py` (per-IP limits; `PROXY_SECRET` check and forwarded-address trust), `retention.py` (deletes old requests).
- Booking: `availability.py` (pure rules engine: IST 9-12 and 18-21, 24 h notice, busy overlap, nearest alternatives), `scheduling.py` (agent tools; busy = calendar plus held requests), `schedule_api.py` (`POST /schedule`, `GET /schedule/{id}/status`, signed approve/reject page, `POST /webhooks/telegram`), `requests_store.py` (state machine PENDING/APPROVED/REJECTED/EXPIRED/CANCELLED; Postgres and in-memory stores; advisory-locked insert), `approvals.py` (HMAC tokens), `notify.py` (Telegram message with buttons, or a log line), `actions.py` (after a decision: calendar event, then email; each step recorded on the request so retries never duplicate; Retry button on failure), `emails.py` (wording), `runtime.py` (process-wide store and notifier).
- Google: `google/auth.py`, `google/consent.py`, `google/mcp_client.py` (spawns the MCP server over stdio per call), `mcp_server/calendar_server.py` (tools `get_free_busy`, `create_event` with event id = request id, `send_email`). `GOOGLE_FAKE_BUSY_FILE` and `GOOGLE_FAKE_OUTBOX_FILE` replace Google with files in dev and tests.
- Migrations are plain SQL in `backend/migrations/`, applied at startup by `PgStore.init_schema`.

**Request lifecycle:** visitor asks in chat -> agent checks availability -> `propose_schedule_form` emits a `form` event -> `POST /schedule` re-checks the calendar and holds the slot -> Telegram message to the owner (plus a fallback email with signed links) -> owner taps Approve/Decline -> `actions.run_actions` creates the event and emails the requester -> the widget polls the status and posts the outcome.

**Next.js 16:** Cache Components is on: do not export `dynamic` from route handlers; avoid `new Date()` in prerendered components. `frontend/AGENTS.md` says to read the bundled docs in `frontend/node_modules/next/dist/docs/` before writing Next code.

**Qdrant Cloud** also holds an unrelated collection (`hr_policy_handbook_v1`): never touch it. Hybrid scores are rank-fusion scores, so refusals come from the agent prompt, not a score threshold.

## Rules learned the hard way

- **Email wording:** the requester email says the owner has *accepted* and is *available*, asks for the meeting link or a calendar invite and says to feel free to block his calendar. Never say the interview is "scheduled" (the interviewer schedules), never add a Meet link or an `.ics` attachment.
- **Editing `.env`:** keep newlines. Appending to a file without a trailing newline once glued `OWNER_EMAIL=` onto the chat id and silently broke approvals. Verify by value length, never print values.
- **Logging:** `httpx` INFO lines contain Telegram URLs with the bot token; `api.py` sets `httpx` and `httpcore` to WARNING. Keep it that way.
- **Models:** Groq models have separate daily token limits. Order is `GROQ_MODEL` then `GROQ_FALLBACK_MODELS` (the 120b model is the reliable one for tool calls; the 20b one sometimes mishandles terse scheduling messages). Fallback triggers on errors only.
- **Twilio WhatsApp was dropped:** trial senders only send fixed templates. Telegram replaced it.
- **Tunnel:** in dev `PUBLIC_BASE_URL` is a free cloudflared quick tunnel whose address changes on restart; the API re-registers the Telegram webhook at every start.
- **Hugging Face Space:** free accounts only get ZeroGPU. `deploy/hf_space/server.py` mounts a hidden Gradio page with an `@spaces.GPU` function (`ssr_mode=False`) to satisfy it; without that the Space errors or port 7860 is taken. `DATABASE_URL` must be the Supabase Session pooler (`postgres.<ref>@...pooler.supabase.com:5432`). Chat session ids must be long enough to pass validation.
- **Tool quirk:** multi-line Python or shell heredocs with backslashes get mangled in this environment; write files with the Write/Edit tools.

## Content rules

- The website shows no exam scores or percentages; the private knowledge base keeps them. Never invent facts: the earlier TCS roles have no dates because the owner has not supplied them.
- `phone` in `profile.ts` is published on the page at the owner's request. Downloadable resume: `frontend/public/Ganesh_Kambalapally_Resume.pdf` (the owner's original; its wording differs from the knowledge base in places). Avatar: `frontend/public/ganesh-avatar.png`.

## Repository policy (public repo)

- Never commit: `.env*` (except `.env.example`), `.google_token.json`, `knowledge_base/`, `pdfs_corrected/`, `private/`, `*.tmp.json`. These are in `.gitignore`.
- The first public commit starts a clean history on `main`; the old `master` history contains private files and is never pushed.
- Commit after each approved stage; push after each stage approval and before each deploy.
