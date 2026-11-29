# Codebase guide

A plain-language tour of the whole project: what each part does, why it exists, how GitHub, CI, Vercel and Hugging Face fit together, and where to look when something breaks. Operations steps (rotate a key, update content) are in [`RUNBOOK.md`](RUNBOOK.md); decisions and stages are in [`PLAN.md`](PLAN.md) and [`STAGES.md`](STAGES.md). Secrets are named here, never written.

## 1. The big picture

```
 Visitor's browser
        |
        v
 +----------------------+        POST /chat, /schedule         +-------------------------------+
 |  Website (Next.js)   |  --- adds x-proxy-secret + visitor ->|  API (FastAPI)                |
 |  on Vercel           |        address, streams back SSE     |  on a Hugging Face Space      |
 +----------------------+                                      +-------------------------------+
                                                                 |      |       |        |
                                      +--------------------------+      |       |        +--------------+
                                      v                                 v       v                       v
                              Groq (LLM answers)              Qdrant Cloud   Supabase Postgres    Google (Calendar + Gmail)
                                                              (profile search) (booking requests)   via a small MCP server
                                                                                  ^
 Owner's phone (Telegram) <---- message with Approve / Decline buttons -----------+
        |  taps a button
        +--------> Telegram calls  POST /webhooks/telegram  on the API --> event created + acceptance email sent
```

What a visitor can do: read the page, chat with the assistant (answers come from the owner's private profile documents), ask if the owner is free, and submit an interview request. Nothing is booked until the owner taps **Approve** in Telegram.

Why it is split in two: the website is static-ish and fast on Vercel, while the assistant needs Python (LangChain, embeddings, Google libraries), which Vercel does not run well. The website forwards chat to the API; a shared secret (`PROXY_SECRET`) makes the API accept calls only from the website.

## 2. Repository map

| Path | What it is |
|---|---|
| `frontend/` | The website (Next.js 16, TypeScript, Tailwind). Deployed to Vercel. |
| `backend/app/` | The API and assistant (FastAPI, LangChain). Deployed to the Hugging Face Space. |
| `backend/migrations/` | Plain SQL files that create the database tables. Applied automatically at API start. |
| `backend/tests/` | The Python test suite (no keys needed, nothing is sent). |
| `deploy/hf_space/` | The two files that make the backend run on Hugging Face (`README.md` settings and `server.py` entry point). |
| `scripts/` | `deploy_hf_space.py` (publish the backend), `md2pdf.py` (turn knowledge-base Markdown into PDFs). |
| `.github/workflows/ci.yml` | The automatic checks that run on every push. |
| `docs/` | Plan, stages, runbook, this guide, reports. |
| `knowledge_base/`, `pdfs_corrected/`, `private/` | Private data, **git-ignored**, never in the public repo. |

## 3. Backend modules (`backend/app/`)

### Entry and plumbing
| File | What it does | Why it matters |
|---|---|---|
| `api.py` | Creates the FastAPI app. `/chat` runs the agent and streams the answer as Server-Sent Events (tokens, tool steps, sources, a booking form, done or error). `/` and `/health` for checks. Adds security headers, turns crashes into a friendly 500, and in its startup wires everything: database store, Telegram notifier, webhook registration, the agent, background jobs. | The front door. If this does not start, nothing works. `/health` is what uptime monitors call. |
| `config.py` | Reads every setting from environment variables (`.env` locally, Space secrets in production) into one validated object. | One place to see all configuration. A missing or malformed key shows up here first. |
| `runtime.py` | Holds the process-wide store and notifier so any module can reach them. | Lets tests swap in fakes. |
| `guard.py` | Input checks (length, known prompt-injection phrases), an output check that blocks leaking the system prompt, and usage caps (20 messages per session, 500 per day). | Protects the free Groq quota and stops abuse. |
| `ratelimit.py` | Per-IP rate limits. Verifies the `x-proxy-secret` header and trusts the visitor address the website forwards. | Without it, anyone could call the API directly and burn the quota. |
| `retention.py` | Daily job deleting decided or expired requests older than `RETENTION_DAYS` (90). | Privacy promise on the `/privacy` page. |

### The assistant (RAG: retrieval-augmented generation)
RAG means the model does not guess facts about the owner. It first searches the owner's documents and answers from what it finds.

| File | What it does |
|---|---|
| `rag/loader.py` | Reads the PDFs (PyMuPDF), cleans the text, tags each with a document type. |
| `rag/chunking.py` | Cuts documents into overlapping pieces (about 300 characters with 100 overlap) so a search returns focused passages. |
| `rag/enrich.py` | Adds metadata and a "Document / Section" header and keywords to each piece so search can tell where it came from. |
| `rag/store.py` | Embeddings (FastEmbed, meaning-based plus BM25, keyword-based) and the Qdrant collection `profile_kb`. Hybrid search finds both paraphrases and exact terms. |
| `rag/ingest.py` | The command that runs loader, chunking, enrich and store to (re)build the index: `python -m app.rag.ingest --recreate`. |
| `rag/retriever.py` | Runs the search at question time: strips the owner's name from the query, hybrid search, pulls in neighbouring pieces, merges overlaps. |
| `rag/agent.py` | The brain. A LangChain agent on Groq with four tools (`search_profile`, `check_availability`, `current_datetime`, `propose_schedule_form`), the system prompt (tone, salary rule, booking rules, refuse off-topic), and automatic fallback to the next Groq model when one hits its daily limit. Keeps each visitor's conversation in memory by session id. |

Important: the system prompt is where refusals and tone come from. The search scores are rank scores, so there is no "score threshold" to tune.

### Booking flow
| File | What it does |
|---|---|
| `availability.py` | Pure rules, no network: available windows (IST 9-12 and 18-21), 24 h notice, buffers, overlap with busy times, nearest alternative slots. Easy to test, so booking rules stay trustworthy. |
| `scheduling.py` | The agent's tools for dates: asks the calendar for busy times (plus slots already held by pending requests) and replies "free" or suggests alternatives; `propose_schedule_form` makes the form appear in the chat. |
| `requests_store.py` | Where requests live. A small state machine: PENDING, APPROVED, REJECTED, EXPIRED, CANCELLED. `PgStore` is Postgres (with a lock so two people cannot take the same slot at once); `MemoryStore` is for tests and local use. |
| `schedule_api.py` | The booking endpoints: `POST /schedule` (re-checks the calendar, holds the slot, notifies the owner), `GET /schedule/{id}/status` (the widget polls it), the signed approve or decline web page, and `POST /webhooks/telegram` (the button taps). |
| `approvals.py` | HMAC-signed, expiring tokens for the email links. Nobody can forge an approval link. |
| `notify.py` | Sends the Telegram message with Approve / Decline buttons (or just logs it when Telegram is not configured). |
| `telegram_setup.py` | Finds the owner's chat id and registers the webhook address with Telegram. The API calls the registration at every start. |
| `actions.py` | After a decision: creates the calendar event, then emails the requester. Each step is recorded so a retry never duplicates anything; on failure the owner gets a Telegram alert with a Retry button. |
| `emails.py` | The wording of every email. The acceptance email says the owner has **accepted and is available** and asks for the meeting link; it must never say "scheduled". |

### Google (calendar and email)
| File | What it does |
|---|---|
| `google/consent.py` | One-time sign-in that creates the token (`python -m app.google.consent`). |
| `google/auth.py` | Loads the token from `GOOGLE_TOKEN_JSON` (production secret) or the local file, refreshes it. |
| `mcp_server/calendar_server.py` | A small MCP server (a standard way to expose tools to AI apps) with three tools: `get_free_busy`, `create_event`, `send_email`. Only free/busy is read, never event details. Fake-calendar and fake-outbox modes exist for tests. |
| `google/mcp_client.py` | Starts that server for each call and uses its tools; turns failures into a clear "calendar unavailable". |
| `google/alerts.py` | While the Google consent screen is in "Testing", the token expires every 7 days. This sends a Telegram alert (at most one per 12 hours, plus a check every 6 hours) so the owner finds out before a visitor does. |

### Evaluation (not deployed)
`eval/build_golden.py`, `run_ragas.py`, `chat_suite.py` measure answer quality against a golden question set. They are tools for the owner and are left out of the Hugging Face bundle.

## 4. Frontend (`frontend/src/`)

| Area | What it does |
|---|---|
| `app/page.tsx` and `components/` | The one-page resume: hero, experience, skills, projects, contact, footer. |
| `content/profile.ts` | **The** source of the facts shown on the page. The private knowledge base must say the same things; `profile.test.ts` cross-checks them. |
| `components/chat/ChatWidget.tsx`, `useChatStream.ts`, `FormCard.tsx` | The floating chat: minimize keeps the conversation, close clears it and starts a new session; renders streamed tokens, source labels and the interview form. |
| `lib/sse.ts`, `lib/chat-types.ts` | Reads the Server-Sent Events stream and defines its event types. |
| `app/api/chat/route.ts`, `app/api/schedule/...` | Server-side proxies to the backend. They add `PROXY_SECRET` and the visitor address, handle rate-limit replies, and fall back to mock replies (`lib/mock-chat.ts`) when `BACKEND_URL` is empty. The browser never sees the secret or the backend address. |
| `app/privacy/page.tsx`, `app/sitemap.ts` | Privacy page and sitemap. |
| `next.config.ts` | Security headers; the strict CSP and HSTS only in production. |

## 5. How GitHub, CI, Vercel and Hugging Face connect

**The most important fact: the two hosts are connected to your code in different ways.**

```
                 you: git push to main
                          |
                          v
                 +------------------+
                 |  GitHub (main)   |  public repo: GaneshKambalapally/ganesh-resume-ai-assistant
                 +------------------+
                   |              |
      (automatic)  |              |  (automatic, runs in parallel)
                   v              v
        +-----------------+   +-------------------------+
        | Vercel          |   | GitHub Actions (CI)     |
        | builds frontend |   | tests backend + frontend|
        | and publishes   |   | and audits; shows green |
        +-----------------+   | or red on the commit    |
                              +-------------------------+

   Hugging Face Space is NOT connected to GitHub.
   You publish it by hand:  python scripts/deploy_hf_space.py --space GaneshKambalapally/resume-assistant-api --push
```

### GitHub
- Holds the code and history (public). Branch `main` is the only branch. The old `master` branch (it had private files in its history) was never pushed.
- Private data is protected by `.gitignore`. Before every push check `git status`: no `.env*`, `.google_token.json`, `knowledge_base/`, `pdfs_corrected/`, `private/`.
- Tag `v1.0.0` marks the first version that was live and verified.

### CI (GitHub Actions, `.github/workflows/ci.yml`)
- Runs on every push and pull request. Three jobs: **backend** (pytest on Python 3.14), **frontend** (lint, type check, unit tests, production build) and **audit** (package vulnerability scan, non-blocking).
- CI is a **safety net only**. It does not deploy anything, and Vercel does not wait for it: a red CI does not stop Vercel from publishing. Look at the green or red mark on the commit before you rely on a deploy.
- CI starts from a clean checkout, so it has none of your private files. Tests that need `knowledge_base/` or PDFs skip themselves there. If a test passes locally but fails in CI, that is the first thing to suspect (a missing private file, a missing generated file, a different Python version).

### Vercel (the website)
- Linked to the GitHub repo with **Root Directory = `frontend`**. Every push to `main` builds and publishes automatically to `https://ganesh-resume-ai-assistant.vercel.app`. Other branches and pull requests get private preview URLs.
- The long address with a random part (`...-po98oa4yk-webresume.vercel.app`) is one specific deployment and sits behind Vercel login (Deployment Protection). Share the short address.
- Environment variables (Settings, Environment Variables): `BACKEND_URL` (the Space address), `PROXY_SECRET` (same value as on the Space), `NEXT_PUBLIC_SITE_URL`. A change only takes effect after **Redeploy**.
- Vercel never talks to Google, Telegram or the database. It only calls the Space.

### Hugging Face Space (the API)
- Space `GaneshKambalapally/resume-assistant-api` is a Git repo of its own. `scripts/deploy_hf_space.py` builds a small bundle from `backend/` (no tests, no evaluation data, no secrets; it scans for secret-like text and refuses to continue if it finds any) and **force-pushes it** to the Space. Hugging Face then installs `requirements.txt` and starts `server.py`.
- The Space's Git repo contains **only that snapshot**. The code history lives on GitHub; the Space is a deployment target.
- Settings that matter: **Secrets** (about 18: Groq, Qdrant, `DATABASE_URL`, Google, Telegram, `PROXY_SECRET`, `PUBLIC_BASE_URL`, owner details). `PUBLIC_BASE_URL` is the Space address, because the API registers its Telegram webhook there at every start.
- Free accounts get ZeroGPU hardware only. The wrapper `deploy/hf_space/server.py` therefore mounts a hidden Gradio page with an `@spaces.GPU` placeholder (`ssr_mode=False`) so the Space starts; no GPU is used. The database address must be the Supabase **Session pooler** (the direct host is IPv6 only and unreachable).
- Do not run the backend locally while the Space is live: both would register themselves as the Telegram webhook, and the buttons would go to whichever started last.

### Everything else
| Service | Role | Where its key lives |
|---|---|---|
| Groq | Language model | Space secret `GROQ_API_KEY` |
| Qdrant Cloud | Profile search index (`profile_kb`; never touch `hr_policy_handbook_v1`) | `QDRANT_URL`, `QDRANT_API_KEY` |
| Supabase | Postgres for booking requests | `DATABASE_URL` (Session pooler) |
| Google | Calendar free/busy, create event, send mail | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_TOKEN_JSON` |
| Telegram | Approve / Decline buttons | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` |

## 6. Walk-through of a booking

1. Visitor asks "Is Ganesh free on 3 Dec at 6:30 PM IST?". The widget posts to the website's `/api/chat`, which forwards to the Space `/chat` with the secret.
2. The agent calls `check_availability`. The API asks Google for busy times through the MCP server and combines them with pending requests. The answer is "free".
3. The agent calls `propose_schedule_form`; a form card appears. The visitor fills it in; the website posts to `/api/schedule`, then the Space `POST /schedule`.
4. The API re-checks the slot, stores a PENDING request and holds the slot, sends the Telegram message (and a fallback email with signed links).
5. The owner taps Approve. Telegram calls `/webhooks/telegram`. The API verifies the secret header and chat id, marks the request APPROVED, then in the background creates the calendar event and emails the requester.
6. The widget polls `/schedule/{id}/status` and shows the outcome. If an action failed, the owner gets a Retry button.

## 7. Where to look when something goes wrong

| Symptom | Look at first | Usual cause and fix |
|---|---|---|
| Site is down or shows an old version | Vercel: Deployments, build logs | Build failed. Fix the error, push; or redeploy the last good one (Instant Rollback). |
| Site loads but chat says "assistant is busy" or errors | Open `<Space>/health`; then Space Logs | Space asleep or crashed (restart it); Groq limits (fallback models exist); wrong `BACKEND_URL` or `PROXY_SECRET` mismatch (403 in logs). |
| First chat after a quiet time is slow | Space status | The free host sleeps. Add an UptimeRobot ping to `/health` every 5 minutes. |
| Someone says the site asks for a Vercel login | The address they used | They used a deployment URL. Give them the short `.vercel.app` address; check Settings, Deployment Protection. |
| Chat works but "calendar could not be checked" | Telegram alert "Google sign-in needs attention" | Google token expired (every 7 days in Testing). Run `python -m app.google.consent` locally, copy `backend/.google_token.json` into the Space secret `GOOGLE_TOKEN_JSON`, restart the Space. |
| Request submitted but no Telegram message | Space Logs; the fallback email | Wrong `TELEGRAM_CHAT_ID`, revoked bot token, or the webhook points elsewhere (check `getWebhookInfo`). |
| Tapping Approve does nothing | Webhook address and Space Logs | Webhook registered to a dead address (a stale tunnel or a local run). Restart the Space so it re-registers; keep local backends off. |
| Approved but no event or email | Telegram "Retry" alert; `actions_error` column | Google token expired or Gmail send failed. Fix, then tap Retry (safe, never duplicates). |
| Space stuck in "Runtime error" | Space Logs, Container tab | "No @spaces.GPU function": wrapper missing. "address already in use": Gradio SSR must be off. `ModuleNotFoundError`: add the package to `backend/requirements.txt`. Database `OperationalError`: use the Session pooler address. |
| CI red on GitHub | Actions tab, the failing step | Read the first error. Passing locally but failing there usually means a private file or generated file is missing. |
| Pushed but the Space did not change | You did not run the deploy script | Space does not follow GitHub. Run the deploy command with `HF_TOKEN` set. |
| Environment variable changed but no effect | Vercel or Space | Vercel: Redeploy. Space: restart (a secret change restarts it automatically). |
| Wrong or missing fact in answers | `knowledge_base/*.md`, ingest | Edit the Markdown, `python scripts/md2pdf.py`, `python -m app.rag.ingest --recreate`. Also update `frontend/src/content/profile.ts`. |

Handy checks (replace `<Space>` with `https://ganeshkambalapally-resume-assistant-api.hf.space`):
- `GET <Space>/health` should return `{"status":"ok"}`.
- A chat call without the `x-proxy-secret` header must return 403; that proves the lock works.
- Telegram webhook: `https://api.telegram.org/bot<token>/getWebhookInfo` (never paste the token anywhere public).

## 8. Security rules to keep
- Never commit or paste keys; check a value is set by its length.
- Never push `master`; never commit the private folders listed above.
- Keep `httpx` and `httpcore` logging at WARNING (their INFO lines contain the Telegram token).
- Edit `.env` files with newlines intact (a missing newline once glued two keys together).
- Rotate the Hugging Face token and the Telegram bot token if either was ever pasted outside your own terminal.
