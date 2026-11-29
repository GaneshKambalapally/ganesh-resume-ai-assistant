# Runbook

How to run, change and repair the site. Secrets are named here, never written. Commands run from `backend/` with the venv active unless stated.

## 1. Moving parts

| Part | Where | Needs |
|---|---|---|
| Website (Next.js) | Vercel (production) or `npm run dev` (local) | `BACKEND_URL`, `PROXY_SECRET`, `NEXT_PUBLIC_SITE_URL` |
| API (FastAPI) | Hugging Face Space `GaneshKambalapally/resume-assistant-api` (redeploy: `python scripts/deploy_hf_space.py --space GaneshKambalapally/resume-assistant-api --push` with `HF_TOKEN` set), or `uvicorn app.api:app --port 8000` locally | all keys in `backend/.env.example` |
| Vector search | Qdrant Cloud, collection `profile_kb` | `QDRANT_URL`, `QDRANT_API_KEY` |
| Requests database | Supabase Postgres | `DATABASE_URL` |
| LLM | Groq | `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_FALLBACK_MODELS` |
| Calendar and email | Google (calendar free/busy, events, Gmail send) | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, token |
| Owner approval | Telegram bot | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` |

`PROXY_SECRET` is one random string set on **both** the website and the API. With it set, the API accepts `/chat` and `/schedule` only from the website and trusts the visitor address the website forwards.

## 2. Rotate a key

After rotating, update the value where it lives (`backend/.env` locally, the host's secret settings in production), restart the API, then check `/health` and send one chat message.

- **Groq:** console.groq.com, API Keys, create a new key, delete the old one.
- **Qdrant:** cloud.qdrant.io, cluster, API Keys.
- **Supabase password:** Project Settings, Database, Reset password. Put the new password in `DATABASE_URL`; URL-encode special characters (`@` becomes `%40`).
- **Telegram bot token:** in BotFather send `/revoke`, pick the bot, copy the new token into `TELEGRAM_BOT_TOKEN`. Restart the API: it re-registers the webhook.
- **Google:** to revoke access, remove the app at myaccount.google.com, Security, Third-party access. To reconnect run `python -m app.google.consent`; in production copy the content of `backend/.google_token.json` into the host secret `GOOGLE_TOKEN_JSON`.
- **`APPROVAL_SIGNING_SECRET`:** any new random string (`python -c "import secrets; print(secrets.token_hex(32))"`). Approve/decline links already emailed stop working; Telegram buttons are unaffected.
- **`PROXY_SECRET`:** change it on the website and the API at the same time.

Never paste keys into chat or commit them. Check a value is set by its length only.

## 3. Update the profile content

1. Edit the facts in **both** places: `frontend/src/content/profile.ts` (the website) and `knowledge_base/*.md` (what the chatbot knows; private, local). `profile.test.ts` cross-checks the main facts.
2. Regenerate the PDFs: `pip install reportlab` once, then `python scripts/md2pdf.py`.
3. Re-index: `python -m app.rag.ingest --recreate` (only `profile_kb` is rebuilt; never touch `hr_policy_handbook_v1`).
4. Check: `python -m app.eval.run_ragas retrieval`, then ask the chat a few questions.
5. Downloadable resume: replace `frontend/public/Ganesh_Kambalapally_Resume.pdf`.

## 4. A stuck or odd request

List recent requests (values are visitor data, handle with care):

```
python - <<'EOF'
import psycopg
from app.config import get_settings
with psycopg.connect(get_settings().database_url) as c:
    for r in c.execute("select code,organisation,status,start_utc,calendar_event_id<>'' as event,emailed_at is not null as emailed,actions_error from scheduling_requests order by created_at desc limit 15"):
        print(r)
EOF
```

| Situation | What to do |
|---|---|
| Pending request, Telegram message missing | Open the fallback email (signed links) or the link in the API log; the request expires by itself after 48 h. |
| APPROVED but no event or email (`actions_error` set) | Tap **Retry** in the Telegram alert. Retries are safe: they never duplicate the event or the email. |
| Visitor says they received nothing | Check `emailed` above; look in the Gmail "Sent" folder. |
| Slot blocked by a request you no longer want | Decline it in Telegram or delete the row (also delete the calendar event if there is one). |
| Many junk requests | Lower `MAX_PENDING_PER_IP` and `SCHEDULE_PER_IP_HOUR`, then restart. |

Requests that are decided or expired are deleted automatically after `RETENTION_DAYS` (90).

## 5. When something is down

| Failure | What visitors see | What you do |
|---|---|---|
| Groq rate limit or outage | The next model in `GROQ_FALLBACK_MODELS` answers; if all fail, "The assistant is busy right now" | Wait, or add another Groq model to the fallback list |
| Qdrant down | The chat gives a friendly error | Check the Qdrant cluster status; the site itself stays up |
| Google token expired (every 7 days while the consent screen is in Testing) | Availability says the calendar could not be checked | You get a Telegram alert ("Google sign-in needs attention", at most one per 12 hours; the API also checks every 6 hours). Re-run `python -m app.google.consent`, then update the `GOOGLE_TOKEN_JSON` secret on the host. Publishing the consent screen to production removes the 7-day expiry. |
| Telegram down | The request is still stored; you only get the fallback email | Use the email links |
| Database down | The form shows a friendly error; chat still works | Check Supabase (free projects pause after a week idle: click Restore) |
| API asleep (free host) | The first chat after a quiet period is slow | Add a free uptime monitor pinging `/health` every 5 minutes |

## 6. Local development extras

- Free tunnel for the Telegram webhook: `cloudflared tunnel --url http://localhost:8000`, put the printed address in `PUBLIC_BASE_URL`, restart the API (it re-registers the webhook). The address changes every time the tunnel restarts.
- Fake calendar and outbox for tests: `GOOGLE_FAKE_BUSY_FILE` (busy intervals) and `GOOGLE_FAKE_OUTBOX_FILE` (events and emails are written to a file, nothing is sent).
- Clean up after a live test: delete the test rows in `scheduling_requests` and the test event on the calendar.

## 7. Deploy checklist

1. Google consent screen: **Publish app** (In production), or accept re-signing in every 7 days. Reconnect, then put the token JSON in `GOOGLE_TOKEN_JSON`.
2. API host (Hugging Face Space, secrets under Settings, Variables and secrets; `DATABASE_URL` must be the Supabase Session pooler address): set every key from `backend/.env.example`, plus `PUBLIC_BASE_URL` (the API's own public address), `PROXY_SECRET`, `CORS_ORIGINS` left empty. Leave `GOOGLE_FAKE_*` unset.
3. Website host (Vercel, root directory `frontend`): `BACKEND_URL` (the API address), `PROXY_SECRET`, `NEXT_PUBLIC_SITE_URL`.
4. After deploy: `GET <api>/health`; open the site; send a chat message; make one real test booking, tap Approve in Telegram, check the calendar and the email, then delete the test data.
