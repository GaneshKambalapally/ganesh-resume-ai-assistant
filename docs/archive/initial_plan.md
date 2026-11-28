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

## Delivery stages (stack to be added to each later)
| # | Stage | Output | Stack |
|---|-------|--------|-------|
| 1 | Resume site + chat UI shell | Responsive site, chat widget (mock replies) | TBD |
| 2 | Knowledge base + RAG | Ingestion pipeline, retriever, grounded Q&A | TBD |
| 3 | Agent core | LLM + tool loop, guardrails, streaming | TBD |
| 4 | Google MCP (Calendar read) | Availability + conflict reporting | TBD |
| 5 | Scheduling form + approval workflow | Form card, pending store, owner approval UI | TBD |
| 6 | Mail + calendar write | Confirmation email, event creation | TBD |
| 7 | Hardening and deploy | Rate limits, abuse protection, monitoring, hosting | TBD |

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
