"""Stage 5: interview requests. Submit, status, owner decision (signed link) and the WhatsApp webhook."""

import asyncio
import hmac
import html
import logging
import re
import secrets
from datetime import datetime, time, timedelta
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel

from app import availability as av
from app import actions, runtime, scheduling
from app.approvals import InvalidToken, make_token, verify_token
from app.config import get_settings
from app.google.mcp_client import CalendarUnavailable, fetch_busy
from app.notify import owner_message, webhook_secret
from app.ratelimit import client_ip, guard
from app.requests_store import APPROVED, EXPIRED, PENDING, REJECTED, ScheduleRequest

log = logging.getLogger("schedule")
router = APIRouter()
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
FORMATS = ("video", "phone", "in-person")
DURATION = 30
UTC = ZoneInfo("UTC")
CALLBACK_RE = re.compile(r"^(approve|reject|retry):([a-f0-9]{32})$")


class ScheduleIn(BaseModel):
    sessionId: str = ""
    organisation: str
    role: str
    email: str
    date: str  # YYYY-MM-DD in the visitor's timezone
    time: str  # HH:MM
    timezone: str
    format: str = "video"


def _contact() -> str:
    e = get_settings().owner_email
    return f"email Ganesh at {e}" if e else "email Ganesh directly"


def _err(message: str, status: int, alternatives: list[str] | None = None) -> JSONResponse:
    return JSONResponse({"error": message, "alternatives": alternatives or []}, status_code=status)


def _db(fn, *args):
    return asyncio.to_thread(fn, *args)


def _links(r: ScheduleRequest) -> tuple[str, str]:
    s = get_settings()
    base = (s.public_base_url or "http://127.0.0.1:8000").rstrip("/")
    exp = int(r.expires_at.timestamp())
    return (
        f"{base}/schedule/decision?token={make_token(s.approval_signing_secret, r.id, 'approve', exp)}",
        f"{base}/schedule/decision?token={make_token(s.approval_signing_secret, r.id, 'reject', exp)}",
    )


async def _alternatives(anchor: datetime, visitor: ZoneInfo, now: datetime) -> list[str]:
    rules = av.Rules.from_settings()
    try:
        busy = await scheduling.all_busy(min(anchor, now), max(anchor, now) + timedelta(days=scheduling.SEARCH_DAYS + 2))
    except CalendarUnavailable:
        return []
    return [scheduling._fmt(x, visitor, rules.zone) for x in av.free_slots(max(anchor, now), DURATION, busy, now, rules, limit=3)]


@router.post("/schedule")
async def submit(body: ScheduleIn, request: Request, background: BackgroundTasks):
    s = get_settings()
    if (denied := guard(request, "schedule", [(s.schedule_per_ip_hour, 3600)])) is not None:
        return denied
    now = scheduling._now()
    org, role, email = body.organisation.strip(), body.role.strip(), body.email.strip()
    if not (org and role) or len(org) > 120 or len(role) > 120:
        return _err("Please enter your organisation and the role (up to 120 characters each).", 422)
    if not EMAIL_RE.match(email) or len(email) > 200:
        return _err("Please enter a valid email address.", 422)
    if body.format not in FORMATS:
        return _err("Please choose video, phone or in-person.", 422)
    try:
        visitor = ZoneInfo(body.timezone)
        anchor = datetime.combine(datetime.strptime(body.date, "%Y-%m-%d").date(), time.fromisoformat(body.time), tzinfo=visitor)
    except Exception:
        return _err("Please check the date, time and timezone.", 422)

    ip = client_ip(request)
    await _db(runtime.store.expire_due, now)
    if await _db(runtime.store.count_pending, email, "") >= s.max_pending_per_email:
        return _err(f"You already have pending requests. Please wait for Ganesh's reply, or {_contact()}.", 429)
    if await _db(runtime.store.count_pending, "", ip) >= s.max_pending_per_ip:
        return _err("Too many pending requests from this connection. Please try again later.", 429)

    rules = av.Rules.from_settings()
    try:
        busy = await scheduling.all_busy(min(anchor, now), max(anchor, now) + timedelta(days=1))
    except CalendarUnavailable:
        return _err(f"The calendar could not be checked right now. Please try again shortly, or {_contact()}.", 503)
    if await _db(runtime.store.has_active, email, anchor.astimezone(UTC)):
        return _err("You have already requested this time.", 409)
    status = av.classify(anchor, DURATION, busy, now, rules)
    if status != av.FREE:
        msg = {
            av.BUSY: "Ganesh is not available at that time.",
            av.OUTSIDE_HOURS: "That is outside Ganesh's interview hours (9 AM-12 PM and 6 PM-9 PM IST).",
            av.TOO_SOON: f"Ganesh needs at least {rules.notice_hours} hours' notice.",
            av.PAST: "That time has already passed.",
        }[status]
        return _err(msg, 409, await _alternatives(anchor, visitor, now))

    start = anchor.astimezone(UTC)
    r = ScheduleRequest(
        id=secrets.token_hex(16), code="".join(secrets.choice(CODE_ALPHABET) for _ in range(4)), session_id=body.sessionId[:64],
        organisation=org, role=role, email=email, start_utc=start, end_utc=start + timedelta(minutes=DURATION),
        visitor_tz=body.timezone, format=body.format, status=PENDING, client_ip=ip, created_at=now,
        expires_at=min(now + timedelta(hours=s.request_ttl_hours), start),
    )
    if not await _db(runtime.store.create_if_free, r):  # someone took the slot between the check and the insert
        return _err("That slot was just taken.", 409, await _alternatives(anchor, visitor, now))

    approve, reject = _links(r)
    await _db(runtime.notifier.send_owner, owner_message(r), r.id)
    background.add_task(actions.send_owner_email, r, approve, reject)
    log.info("request %s created; email-fallback links (Stage 6 will email them): approve=%s reject=%s", r.id, approve, reject)
    return {"id": r.id, "status": r.status}


@router.get("/schedule/{request_id}/status")
async def status(request_id: str, request: Request):
    if (denied := guard(request, "status", [(get_settings().status_per_ip_minute, 60)])) is not None:
        return denied
    await _db(runtime.store.expire_due, scheduling._now())
    r = await _db(runtime.store.get, request_id)
    if not r:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return {"id": r.id, "status": r.status}


# ---------------------------------------------------------------- owner decisions
async def decide(request_id: str, action: str) -> tuple[str, ScheduleRequest | None]:
    """Apply the owner's decision. Outcomes: approved, rejected, already, expired, conflict, not_found."""
    now = scheduling._now()
    store = runtime.store
    await _db(store.expire_due, now)
    r = await _db(store.get, request_id)
    if not r:
        return "not_found", None
    if r.status != PENDING:
        return ("expired" if r.status == EXPIRED else "already"), r
    if action == "reject":
        done = await _db(store.transition, r.id, (PENDING,), REJECTED, "rejected by owner", now)
        return ("rejected", done) if done else ("already", r)
    try:  # re-check the real calendar before approving (holds are not counted: this request's own hold is one of them)
        busy = await fetch_busy(r.start_utc - timedelta(hours=1), r.end_utc + timedelta(hours=1))
    except CalendarUnavailable:
        return "conflict", r
    if av.is_busy(r.start_utc, r.end_utc, busy, av.Rules.from_settings().buffer_minutes):
        return "conflict", r
    done = await _db(store.transition, r.id, (PENDING,), APPROVED, "approved by owner", now)
    return ("approved", done) if done else ("already", r)


OUTCOME_TEXT = {
    "approved": "Approved. The visitor will see it in the chat.",
    "rejected": "Declined. The visitor will see it in the chat.",
    "already": "This request was already decided. Nothing changed.",
    "expired": "This request has expired. Nothing changed.",
    "conflict": "Your calendar now has an event at that time (or could not be read), so it was NOT approved. Reject it or clear the time first.",
    "not_found": "Request not found.",
}


def _page(title: str, body: str) -> HTMLResponse:
    return HTMLResponse(
        f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{html.escape(title)}</title>"
        f"<body style='font-family:system-ui;max-width:32rem;margin:3rem auto;padding:0 1rem'><h1>{html.escape(title)}</h1>{body}</body>",
        headers={"Cache-Control": "no-store"},
    )


@router.get("/schedule/decision")
async def decision_page(token: str = ""):
    s = get_settings()
    try:
        request_id, action = verify_token(s.approval_signing_secret, token, scheduling._now().timestamp())
    except InvalidToken:
        return _page("Link not valid", "<p>This link is invalid or has expired.</p>")
    r = await _db(runtime.store.get, request_id)
    if not r:
        return _page("Not found", "<p>Request not found.</p>")
    ist = r.start_utc.astimezone(ZoneInfo(s.availability_tz))
    summary = (f"<p><b>{html.escape(r.organisation)}</b> - {html.escape(r.role)}<br>{html.escape(r.email)}<br>"
               f"{ist:%a %d %b %Y, %I:%M %p} IST, {html.escape(r.format)}<br>Status: {r.status}</p>")
    if r.status != PENDING:
        return _page("Already decided", summary)
    label = "Approve" if action == "approve" else "Decline"
    return _page(f"{label} this interview?", summary + f"<form method=post action='/schedule/decision'><input type=hidden name=token value='{html.escape(token)}'>"
                 f"<button style='padding:.7rem 1.2rem;font-size:1rem'>{label}</button></form>")


@router.post("/schedule/decision")
async def decision_submit(request: Request, background: BackgroundTasks):
    form = parse_qs((await request.body()).decode("utf-8", "ignore"))
    token = (form.get("token") or [""])[0]
    try:
        request_id, action = verify_token(get_settings().approval_signing_secret, token, scheduling._now().timestamp())
    except InvalidToken:
        return _page("Link not valid", "<p>This link is invalid or has expired.</p>")
    outcome, _ = await decide(request_id, action)
    if outcome in ("approved", "rejected"):
        background.add_task(actions.run_actions, request_id)
    return _page(outcome.replace("_", " ").title(), f"<p>{OUTCOME_TEXT[outcome]}</p>")


@router.post("/webhooks/telegram")
async def telegram_webhook(request: Request, background: BackgroundTasks):
    """Owner taps Approve or Decline under the Telegram message. Telegram proves it is the caller with a secret header."""
    s = get_settings()
    if not hmac.compare_digest(request.headers.get("x-telegram-bot-api-secret-token", ""), webhook_secret()):
        return Response(status_code=403)
    try:
        update = await request.json()
        cb = update.get("callback_query")
    except Exception:
        return Response(status_code=400)
    if not cb:
        return {"ok": True}  # other updates (the owner typing, etc.) are ignored
    if str(cb.get("from", {}).get("id", "")) != s.telegram_chat_id:
        log.warning("telegram button press from an unknown user ignored")
        return {"ok": True}
    m = CALLBACK_RE.match(cb.get("data", ""))
    if not m:
        return {"ok": True}
    msg = cb.get("message") or {}
    if m.group(1) == "retry":
        background.add_task(actions.run_actions, m.group(2))
        await _tg("answerCallbackQuery", {"callback_query_id": cb["id"], "text": "Retrying..."})
        return {"ok": True}
    outcome, r = await decide(m.group(2), m.group(1))
    if outcome in ("approved", "rejected"):
        background.add_task(actions.run_actions, m.group(2))
    await _tg("answerCallbackQuery", {"callback_query_id": cb["id"], "text": OUTCOME_TEXT[outcome][:190]})
    if msg.get("message_id") and msg.get("chat", {}).get("id"):
        label = {"approved": "APPROVED", "rejected": "DECLINED", "conflict": "NOT APPROVED (calendar conflict)"}.get(outcome, outcome.upper())
        body = {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"], "text": msg.get("text", "") + "\n\n" + label}
        if outcome != "conflict":  # on a conflict the buttons stay, so the owner can still decline
            body["reply_markup"] = {"inline_keyboard": []}
        await _tg("editMessageText", body)
    return {"ok": True}


async def _tg(method: str, payload: dict) -> None:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            await client.post(f"https://api.telegram.org/bot{get_settings().telegram_bot_token}/{method}", json=payload)
    except Exception as exc:
        log.error("Telegram %s failed: %s", method, type(exc).__name__)
