# Web Resume with an AI Chat Assistant

A one-page resume site with a chat assistant that:

- answers recruiters' questions about the owner's profile (RAG over private profile documents),
- checks Google Calendar availability (free/busy only, never event details),
- takes interview requests through a form; the owner approves them from Telegram, and the requester gets an email.

![Architecture](docs/architecture.png)

**Stack:** Next.js 16 (TypeScript, Tailwind) | FastAPI | LangChain 1.x with Groq | FastEmbed + Qdrant (hybrid search) | Postgres (Supabase) | Google Calendar and Gmail through a small MCP server | Telegram bot.

Operations: [`docs/RUNBOOK.md`](docs/RUNBOOK.md) (rotate keys, update content, repair a stuck request, deploy checklist).

The build is staged: see [`docs/STAGES.md`](docs/STAGES.md) (tasks and status), [`docs/PLAN.md`](docs/PLAN.md) (architecture and decisions) and [`CLAUDE.md`](CLAUDE.md) (working notes for contributors and AI assistants).

## Run locally

**Frontend** (`frontend/`, Node 20+)

```
npm install
npm run dev          # http://localhost:3000 (or the next free port)
```

Without `BACKEND_URL` the chat returns mock replies. Put `BACKEND_URL=http://127.0.0.1:8000` in `frontend/.env.local` to use the real backend.

**Backend** (`backend/`, Python 3.14 tested)

```
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then fill in the keys (see below)
uvicorn app.api:app --port 8000
```

Evaluation tooling (RAGAS) is optional and lives in `requirements-eval.txt`; on Python 3.14 install `ragas` with `--no-deps` (its `scikit-network` dependency does not build there).

## Your own profile data

The owner's profile documents are private and not in this repository. To run the chatbot on your own data:

1. Write your documents as Markdown in `knowledge_base/` (resume, education, projects, FAQ, availability...).
2. `pip install reportlab`, then `python scripts/md2pdf.py` to create `pdfs_corrected/*.pdf`.
3. `cd backend && python -m app.rag.ingest --recreate` to index them in Qdrant.

Tests that need these documents skip themselves when they are absent.

## Configuration (`backend/.env`, names only)

| Group | Keys |
|---|---|
| LLM | `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_FALLBACK_MODELS` |
| Vector DB | `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_COLLECTION` (empty URL = local on-disk Qdrant) |
| Database | `DATABASE_URL` (empty = in-memory store, for development only) |
| Google | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_CALENDAR_ID`; run `python -m app.google.consent` once |
| Approval | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (run `python -m app.telegram_setup`), `APPROVAL_SIGNING_SECRET`, `PUBLIC_BASE_URL` |
| Owner | `OWNER_EMAIL`, `OWNER_PHONE` (email signature and reply-to) |
| Production | `PROXY_SECRET` (same value on the website and the API), `GOOGLE_TOKEN_JSON` (hosting secret instead of the token file) |

Never commit `.env`; `.env.example` is the template.

## Tests

```
cd backend  && python -m pytest -q
cd frontend && npm run lint && npm run typecheck && npm test
```

Browser smoke test (accessibility included): `npm run build`, then `BACKEND_URL= npm run start -- -p 3100`, then `npm run e2e`.
