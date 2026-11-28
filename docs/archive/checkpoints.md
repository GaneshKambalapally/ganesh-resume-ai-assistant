# Pre-Implementation Checkpoints

## Status (2026-11-28)
**Done:** knowledge-base documents received, cleaned (`knowledge_base/*.md`) and regenerated as PDFs (`pdfs_corrected/`); stack chosen; architecture diagram updated.

**Stack chosen:** Next.js + TypeScript frontend, Python FastAPI backend, LangGraph, Groq API (LLM), open embedding model, Qdrant Cloud, Postgres, Google MCP (Calendar + Gmail), WhatsApp approval with email fallback.

**Still needed from you:**
- LinkedIn and GitHub URLs; start/end dates of earlier TCS roles; confirm certification names follow the certifications PDF.
- Accounts and keys: Groq API key, Qdrant Cloud cluster, Neon/Supabase Postgres, Google Cloud project (OAuth, Calendar + Gmail APIs), Twilio WhatsApp sandbox (later Meta WhatsApp Business), Vercel and Render/Fly.
- Remaining decisions: items B8-B11, C12-C18 (Google account/calendar, Meet vs phone, email templates), D21-D23, E24-E28 below.
- Confirm FastAPI backend and open embedding model (Groq has no embeddings API).

Items marked **(blocker)** stop us from starting the related stage. The rest can be decided as we go.

## A. Content for the RAG knowledge base (blocker for Stage 2)
1. **Latest resume** as PDF or DOCX.
2. **Project write-ups**, one per project:
   - Problem, your role, tech used, outcome or impact.
   - GitHub or demo links, and screenshots if available.
3. **Work history details**: employers, dates, responsibilities, achievements.
4. **Education, certifications, and skills** with rough proficiency levels.
5. **Bio or summary** in your own words, in first or third person.
6. **FAQ answers**:
   - Notice period and availability to join.
   - Location and remote preference.
   - Salary: answer or deflect.
   - Languages, visa status, and relocation.
7. **Bot rules**:
   - Tone (formal or friendly).
   - Topics it must refuse or deflect, such as personal data and salary.
   - What it says when it doesn't know.

## B. Website basics (blocker for Stage 1)
8. **Branding**: photo, color or theme preference, and any reference sites you like.
9. **Links**: LinkedIn, GitHub, and other profiles.
10. **Pages wanted**: single page or multi-page, and whether a downloadable PDF resume is needed.
11. **Domain name**, if you have one or plan to buy one.

## C. Google and scheduling setup (blocker for Stage 4)
12. **Which Google account** and calendar to use. A dedicated "Interviews" calendar is safer.
13. **Google Cloud project** with:
    - An OAuth consent screen and OAuth client.
    - The Calendar and Gmail APIs enabled.
    - Scopes limited to Calendar free/busy, Calendar events, and Gmail send.
14. **MCP server choice**: an existing community Google MCP server, or a custom thin one (decide at Stage 4).
15. **Availability rules**:
    - Working hours and timezone.
    - Days off and holidays.
    - Interview length (30, 45, or 60 minutes).
    - Buffer between meetings and minimum notice.
16. **Privacy rule**: confirm the bot shows only busy/free and never event titles.
17. **Interview format**: auto-generated Google Meet link, phone, or onsite.
18. **Email templates**: confirmation, rejection, and optionally reschedule, plus the sender display name.

## D. Approval workflow decisions (blocker for Stage 5)
19. **How you get notified**: email, Telegram, WhatsApp, or an admin page.
20. **How you approve**: one-click link or a login to an admin page.
21. **Pending behavior**:
    - Hold the slot while pending, or not.
    - Expiry if you don't respond.
    - What the visitor sees after submitting.
22. **Visitor email verification**: yes or no. It reduces spam but adds friction.
23. **Live status in chat** versus email only.

## E. Platform and budget (blocker for Stage 3)
24. **LLM provider** and monthly or daily spend cap.
25. **Hosting preference**: free tier (Vercel, Render, etc.), a cloud account, or self-hosted.
26. **Expected traffic**: a few recruiters a day, or a public launch?
27. **Languages** the bot should support (English only?).
28. **Privacy and compliance**:
    - Whether to show a consent notice for chat logs and visitor emails.
    - How long to keep them.

## F. Technical preferences (needed before we pick the stack)
29. **Languages and frameworks** you know or want to use, and any you want to avoid.
30. **Dev environment**: Windows with Python 3.14 and Node installed. Is Docker available, or to be avoided?
31. **Must-have or forbidden tech**, such as a specific vector DB or cloud provider.

## Where to start
Items 1-5 plus branding (item 8) let us begin Stages 1 and 2 right away. The Google setup (items 12-13) takes the longest because of the OAuth consent screen, so start it early even though it's only needed at Stage 4.

Minimum to kick off: A1-A5 and F29. Defaults for the rest can be proposed for you to veto.
