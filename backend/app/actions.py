"""Stage 6: what happens after the owner decides.

APPROVED -> create the calendar event, then email the visitor that the request is accepted (the interviewer sends the meeting invite).
REJECTED -> email the visitor a polite decline.
Every step records its result on the request, so running this again (a retry) never creates a second event
or sends a second email. A failure is stored on the request and the owner gets a Telegram alert with a Retry button.
"""

import asyncio
import logging

from app import emails, runtime, scheduling
from app.config import get_settings
from app.google.mcp_client import CalendarUnavailable, call_tool
from app.requests_store import APPROVED, REJECTED, ScheduleRequest

log = logging.getLogger("actions")
RETRY_DELAYS = (1.0, 3.0)  # seconds to wait before attempts 2 and 3 of one step


async def _with_retries(name: str, args: dict) -> dict:
    last: Exception | None = None
    for delay in (0.0, *RETRY_DELAYS):
        if delay:
            await asyncio.sleep(delay)
        try:
            return await call_tool(name, args, timeout=40)
        except CalendarUnavailable as exc:
            last = exc
            log.warning("%s failed (will retry): %s", name, str(exc)[:200])
    raise last or RuntimeError(name)


def _db(fn, *args, **kw):
    return asyncio.to_thread(lambda: fn(*args, **kw))


def event_args(r: ScheduleRequest) -> dict:
    fmt = emails.FORMAT_LABEL.get(r.format, r.format)
    return {
        "request_id": r.id,
        "summary": f"Interview: {r.organisation} - {r.role}",
        "description": f"Requested through the resume website.\nContact: {r.email}\nFormat: {fmt}\nVisitor timezone: {r.visitor_tz}\nRequest code: {r.code}",
        "start": r.start_utc.isoformat(),
        "end": r.end_utc.isoformat(),
        "timezone_name": get_settings().availability_tz,
    }


async def run_actions(request_id: str) -> str:
    """Returns 'done', 'failed' or 'skipped' (nothing to do for this status)."""
    store, notifier, s = runtime.store, runtime.notifier, get_settings()
    r = await _db(store.get, request_id)
    if not r or r.status not in (APPROVED, REJECTED):
        return "skipped"
    now = scheduling._now()
    try:
        if r.status == APPROVED and not r.calendar_event_id:
            res = await _with_retries("create_event", event_args(r))
            await _db(store.record_action, r.id, calendar_event_id=res.get("event_id", r.id), actions_error="")
            r = await _db(store.get, r.id)
        if not r.emailed_at:
            mail = emails.confirmation(r) if r.status == APPROVED else emails.decline(r)
            args = {"to": r.email, "subject": mail.subject, "text": mail.text, "html": mail.html, "reply_to": s.owner_email}
            await _with_retries("send_email", args)
            await _db(store.record_action, r.id, emailed_at=now, actions_error="")
    except Exception as exc:
        reason = f"{type(exc).__name__}: {str(exc)[:160]}"
        await _db(store.record_action, r.id, actions_error=reason)
        log.error("actions failed for %s: %s", r.id, reason)
        step = "the calendar event" if r.status == APPROVED and not r.calendar_event_id else "the email"
        await _db(notifier.send_owner, f"[{r.code}] Could not finish {step} for {r.organisation} ({r.email}). Tap Retry to try again, or check the Google connection.\n{reason[:120]}", r.id, "retry")
        return "failed"
    summary = (f"[{r.code}] Accepted. Calendar event created and acceptance email sent to {r.email}." if r.status == APPROVED
               else f"[{r.code}] Decline email sent to {r.email}.")
    await _db(notifier.send_owner, summary, r.id, "info")
    return "done"


async def send_owner_email(r: ScheduleRequest, approve_url: str, reject_url: str) -> None:
    """Fallback copy of a new request with signed links (best effort; Telegram is the main channel)."""
    s = get_settings()
    if not s.owner_email:
        return
    mail = emails.owner_fallback(r, approve_url, reject_url)
    try:
        await call_tool("send_email", {"to": s.owner_email, "subject": mail.subject, "text": mail.text}, timeout=40)
    except CalendarUnavailable as exc:
        log.warning("owner fallback email not sent: %s", str(exc)[:200])
