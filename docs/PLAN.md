# Web Resume + AI Chat Agent (Calendar/Mail via Google MCP) - High-Level Plan

## Context
Build a web-based resume site with an embedded robot chat window. Visitors can ask about the owner's profile and projects (RAG-grounded answers). The agent can also check the owner's Google Calendar availability, report conflicts, and, if the slot is free, collect interview details through a form. The request then goes to the owner for approval. On approval, a confirmation email is sent to the visitor. Tech stack is deliberately left open and will be added per stage later. The workspace (E:\webbased-resume) is empty, so this is a greenfield build.

Deliverables of this planning step (produced after plan approval, since plan mode forbids file creation):
1. `E:\webbased-resume\docs\architecture.png` - architecture diagram (generated via a small script, e.g. Python matplotlib/graphviz, kept in scratchpad; only the PNG lands in the repo).
2. `E:\webbased-resume\docs\PLAN.md` - this plan, with a stack placeholder under each stage.

## Architecture (layers shown in the PNG)
1. **Visitor layer** - Browser: resume pages (About, Experience, Projects, Skills, Contact) + floating robot chat widget (streaming replies, inline scheduling form card).
2. **Backend / API layer** - Chat endpoint (streaming), session management, rate limiting + bot protection, request validation, scheduling-request endpoints.
3. **Agent layer** - LLM orchestrator with a tool-calling loop. Tools: `search_profile` (RAG), `check_availability`, `propose_schedule_form` (emits a UI form event), `submit_schedule_request`. Guardrails: stays on-topic (profile/scheduling only), prompt-injection defences, never reveals calendar event details (only free/busy).
4. **Knowledge layer (RAG)** - Ingestion pipeline (resume, projects, bio, FAQs -> chunk -> embed) -> vector store -> retriever (+ optional reranker) returning cited context.
5. **Google integration layer (MCP)** - MCP client in the agent talks to a Google MCP server exposing Calendar (free/busy, create event) and Gmail (send mail), using OAuth2 with the owner's account and least-privilege scopes.
6. **Approval layer** - Pending-requests store, owner notification (email/Telegram/push with approve/reject links or an admin page), owner-authenticated approval UI.
7. **Data / Ops layer** - Database (sessions, requests, status), secrets management, logging/observability, CI/CD + hosting.

## Key flows
- **Q&A:** question -> agent -> `search_profile` -> RAG context -> grounded answer (with "I don't know" fallback).
- **Availability:** "Are you free Tue 3pm?" -> agent -> MCP free/busy -> reports free, or reports conflict plus suggests the nearest free slots.
- **Scheduling:** free slot + visitor wants to book -> agent shows form (Organisation, Role, Email, Date, Time, timezone) -> visitor submits -> server re-checks availability -> status `PENDING` -> owner notified -> owner approves/rejects -> on approve: calendar event created, email sent to visitor's address via Gmail MCP (reject: polite decline email, optional) -> status `APPROVED/REJECTED`, chat updated.

## Working agreement (owner, 2026-11-28)
- Build follows `docs/STAGES.md` (Stages 0-7, numbered tasks). Framework: **LangChain** (agents, tools, retrievers, Groq chat model via `langchain-groq`, Qdrant via `langchain-qdrant`, MCP tools via `langchain-mcp-adapters`); LangGraph is only used underneath/for the approval pause, not as a separate design.
- Each task is built AND tested before moving on (unit tests, scripts or manual checks as listed in the task's "Done when"). Test output is reported after every task.
- After each stage I stop, present a demo + test results + any deviations, and wait for the owner's approval. The next stage starts only after approval.
- Owner may change flow at any time; on a change I update `docs/STAGES.md` (and `docs/DECISIONS.md`) first, then build.
- No external side effects (real emails, WhatsApp messages, calendar events, deployments) without the owner's confirmation at that moment.

## Plan changes triggered by LangChain
- Stage 2: chunking via LangChain `MarkdownHeaderTextSplitter` (+ size splitter), `Document` objects, `QdrantVectorStore`, embeddings via `FastEmbedEmbeddings`; retriever is a LangChain retriever exposed as a tool.
- Stage 3: replace the hand-built LangGraph graph with LangChain `create_agent` (ChatGroq + tools + middleware/guardrails, max tool steps), streaming via `astream`/`astream_events`; conversation memory through a checkpointer. Task 3.3 becomes "assemble LangChain agent"; 3.5 guardrails implemented as input/output middleware or chain steps.
- Stage 4: Google MCP tools loaded with `langchain-mcp-adapters`.
- Stage 5: owner-approval pause uses LangGraph interrupt/checkpoint only if needed; otherwise plain DB state machine.
- Verify exact package names/versions against current docs at Stage 0 (APIs change quickly) and pin them in `requirements.txt`.

## Status update (2026-11-28)
- Done: `docs/archive/checkpoints.md`, `docs/architecture.png`, cleaned `knowledge_base/*.md` (8 docs) and `pdfs_corrected/*.pdf`.
- Still open from the owner: LinkedIn/GitHub URLs, dates of earlier TCS roles, confirmation that certification names follow the certifications PDF, Google Cloud/OAuth setup, WhatsApp account choice, hosting and budget.

## Chosen stack (owner decisions) and open items
| Concern | Choice | Notes |
|---|---|---|
| Frontend | Next.js + TypeScript | Resume pages + floating chat widget, SSE streaming, inline form card |
| Backend | Python FastAPI (recommended, matches resume skills) | Confirm; alternative is Next.js API routes |
| LLM | Groq API (owner choice) | Pick a tool-calling model at Stage 3 (check Groq's current model list); Groq has no embeddings API |
| Agent framework | LangChain (owner choice) + `langchain-groq` | Tool-calling agent, retrievers, MCP adapters; LangGraph only underneath |
| Embeddings | Local/open model (e.g. bge-small via fastembed or sentence-transformers) | Needed because Groq does not serve embeddings; confirm |
| Vector DB | Qdrant Cloud | Free tier; collection built from `knowledge_base/*.md` |
| Relational DB | Postgres (Neon/Supabase free tier) | Sessions, scheduling requests, status |
| Google | Google MCP server (Calendar + Gmail), OAuth2 | Existing community server vs custom thin one, decided at Stage 4 |
| Approval | WhatsApp notification with Approve/Reject buttons | See WhatsApp note below; email approve/reject links as fallback |
| Observability | Langfuse (on resume) | Optional, Stage 7 |

**WhatsApp note:** the WhatsApp Business Cloud API (Meta) or Twilio is required; personal WhatsApp has no bot API. Business-initiated messages need a pre-approved template (quick-reply buttons allowed), and Meta business verification can take days. Dev path: Twilio WhatsApp sandbox. Prod path: Cloud API template with Approve/Reject buttons posting to a webhook that verifies a signed request ID. Keep email-link approval as fallback so the flow never depends on WhatsApp approval timing.

## Delivery stages
| # | Stage | Output | Stack |
|---|-------|--------|-------|
| 1 | Resume site + chat UI shell | Responsive site from resume content, chat widget (mock replies) | Next.js, TypeScript, Tailwind, SSE |
| 2 | Knowledge base + RAG | Ingestion of `knowledge_base/*.md`, retriever, grounded Q&A with citations | Qdrant Cloud, open embedding model, Python |
| 3 | Agent core | Groq tool-calling loop, guardrails, streaming, "I don't know" fallback | FastAPI, LangGraph, Groq API |
| 4 | Google MCP (Calendar read) | Availability + conflict reporting, nearest free slots, busy/free only | Google MCP server, OAuth2, MCP client |
| 5 | Scheduling form + approval workflow | Form card (Organisation, Role, Email, Date/Time), PENDING store, WhatsApp approve/reject | Postgres, WhatsApp Cloud API/Twilio, signed webhooks |
| 6 | Mail + calendar write | Confirmation email to visitor, event creation (optional Meet link) | Gmail + Calendar via MCP |
| 7 | Hardening and deploy | Rate limits, bot protection, prompt-injection tests, monitoring, hosting | Vercel (frontend), Render/Fly (API), Langfuse |

## Immediate next steps after approval
1. Update `docs/archive/checkpoints.md` and `docs/PLAN.md` with the chosen stack; regenerate `docs/architecture.png` to show Groq, Qdrant, Postgres and WhatsApp.
2. Scaffold repo: `frontend/` (Next.js), `backend/` (FastAPI), `knowledge_base/` (existing), `docs/`.
3. Start Stage 1 and Stage 2 in parallel (no external accounts needed beyond Qdrant Cloud and a Groq API key).
4. In parallel, owner starts Google Cloud OAuth setup and the WhatsApp (Twilio sandbox) account.

## Accounts / keys the owner must create
Groq API key, Qdrant Cloud cluster + API key, Neon/Supabase Postgres, Google Cloud project (OAuth client, Calendar + Gmail APIs), Twilio (WhatsApp sandbox) or Meta WhatsApp Business account, Vercel and Render/Fly accounts.

## What we need BEFORE implementation starts
**A. Content / data for RAG (biggest dependency)**
- Latest resume (PDF/DOCX) and any extended CV
- Per-project write-ups: problem, role, tech, outcomes, links (GitHub/demo), screenshots
- Bio / summary, skills with proficiency, education, certifications, achievements
- Work history details (employers, dates, responsibilities) and what you are OK sharing publicly
- FAQ: availability for roles, notice period, location/remote preference, salary stance (answer or deflect), languages
- Tone/persona guidance for the bot, plus a list of topics it must refuse or deflect (salary, personal data, etc.)
- Social links (LinkedIn, GitHub, etc.), photo, branding/colors/theme preference

**B. Google / scheduling setup**
- Google account to use, and whether to use a dedicated calendar for interviews
- Google Cloud project, OAuth consent screen, OAuth client; scopes: Calendar free/busy + events, Gmail send (least privilege)
- Decision: which Google MCP server (existing community one vs. custom thin MCP server wrapping Google APIs)
- Working hours, timezone, buffer between meetings, slot length(s) (30/45/60 min), min notice, days off
- Privacy rule: expose only busy/free, never event titles
- Interview type (video link e.g. Google Meet auto-generated? phone? onsite?)
- Email templates: confirmation, rejection, reschedule; sender display name

**C. Approval workflow decisions**
- How you get notified (email, Telegram/WhatsApp, admin dashboard) and how you approve (link vs. login)
- Approval timeout/expiry behaviour; whether to hold the slot while pending; double-booking policy
- Email verification of visitor address (to prevent spam/abuse) - yes/no

**D. Platform decisions**
- LLM provider/model and budget (cost cap per day, per session)
- Hosting preference + domain name; budget constraints
- Expected traffic, languages supported (English only?)
- Auth for owner/admin area
- Compliance: privacy notice/consent for storing visitor emails and chat logs, retention period

**E. Open questions to confirm with you**
- Visitor sees real-time approval status in chat, or only gets an email?
- Should the agent propose alternative slots on conflict (assumed yes)?
- Any must-have/forbidden technologies for later stage selection?

## Risks to design for
Prompt injection via chat or form fields; spam/bot bookings; LLM hallucinating about the profile (mitigate with RAG-only grounding + citations); OAuth token security/refresh; timezone mistakes; race conditions between availability check and approval (re-check at approve time); LLM cost abuse.

## Verification (after PNG/PLAN.md are generated)
- Open `docs\architecture.png`; confirm all 7 layers, the 3 flows, and the MCP/Google boundary are legible.
- Walk each flow in the diagram against the flows above for missing arrows.
- Confirm checklist A-E with the owner before stage 1 begins.
