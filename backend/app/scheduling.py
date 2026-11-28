"""Agent tools for Stage 4: current time and calendar availability (busy/free only)."""

import asyncio
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from langchain_core.tools import tool

from app import availability as av
from app import runtime
from app.config import get_settings
from app.google.mcp_client import CalendarUnavailable, fetch_busy

SEARCH_DAYS = 14
CALENDAR_DOWN = "The calendar could not be checked right now. Tell the visitor kindly and suggest emailing ganeshkambalapally@gmail.com."


async def all_busy(lo: datetime, hi: datetime) -> list[av.Interval]:
    """Calendar busy time plus slots held by pending or approved requests (so two visitors cannot take one slot)."""
    busy = await fetch_busy(lo, hi)
    holds = await asyncio.to_thread(runtime.store.holds, lo, hi)
    return list(busy) + holds


def _now() -> datetime:  # a function so tests can freeze the clock
    return datetime.now(timezone.utc)


def _fmt(dt: datetime, visitor: ZoneInfo, owner: ZoneInfo) -> str:
    v, o = dt.astimezone(visitor), dt.astimezone(owner)
    text = f"{v:%a %d %b %Y, %I:%M %p} {v.tzname()}"
    if visitor.key != owner.key:
        text += f" ({o:%I:%M %p} {o.tzname()} for Ganesh)"
    return text


def _zone(name: str) -> ZoneInfo | None:
    try:
        return ZoneInfo(name)
    except Exception:
        return None


@tool
def current_datetime(timezone_name: str = "Asia/Kolkata") -> str:
    """Today's date, weekday and time in the given IANA timezone (default Asia/Kolkata). Call this before
    resolving words like 'today', 'tomorrow', 'next Friday' or 'this evening' into a concrete date."""
    z = _zone(timezone_name) or ZoneInfo("Asia/Kolkata")
    n = _now().astimezone(z)
    return f"Now: {n:%A %Y-%m-%d %H:%M} ({z.key})"


@tool
async def check_availability(date_iso: str, time_24h: str = "", timezone_name: str = "Asia/Kolkata", duration_minutes: int = 30) -> str:
    """Check whether Ganesh is free for an interview. date_iso is YYYY-MM-DD and time_24h is HH:MM (24-hour) in the
    VISITOR's timezone timezone_name (IANA, e.g. Asia/Kolkata, America/New_York). Leave time_24h empty to list the
    free slots on that date. duration_minutes is 30, 45 or 60. Returns the status and nearest alternatives. It only
    knows free or busy, never why."""
    s = get_settings()
    rules = av.Rules.from_settings()
    visitor, owner = _zone(timezone_name), rules.zone
    if visitor is None:
        return f"Unknown timezone '{timezone_name}'. Ask the visitor for their city or timezone."
    if duration_minutes not in (30, 45, 60):
        duration_minutes = s.slot_minutes
    try:
        d = date.fromisoformat(date_iso)
        t = time.fromisoformat(time_24h) if time_24h else None
    except ValueError:
        return "Could not read that date or time. Ask the visitor to restate it (for example 'Friday 3 PM')."

    now = _now()
    anchor = datetime.combine(d, t or time(0), tzinfo=visitor)
    try:
        busy = await all_busy(min(anchor, now), max(anchor, now) + timedelta(days=SEARCH_DAYS + 2))
    except CalendarUnavailable:
        return CALENDAR_DOWN

    if t is None:  # list free slots on that day (the owner's day, shown in the visitor's zone)
        day_slots = []
        for od in {anchor.astimezone(owner).date(), (anchor + timedelta(hours=23)).astimezone(owner).date()}:
            day_slots += [x for x in av.slots_on_date(od, duration_minutes, busy, now, rules, visitor) if x.date() == d]
        day_slots.sort()
        if not day_slots:
            nxt = av.free_slots(anchor, duration_minutes, busy, now, rules, limit=3)
            alt = "; ".join(_fmt(x, visitor, owner) for x in nxt) or "none in the next two weeks"
            return f"No free {duration_minutes}-minute slots on {d:%A %d %b %Y}. Nearest free slots: {alt}."
        return f"Free {duration_minutes}-minute start times on {d:%A %d %b %Y} ({visitor.key}): " + ", ".join(f"{x:%I:%M %p}" for x in day_slots[:8]) + "."

    status = av.classify(anchor, duration_minutes, busy, now, rules)
    asked = _fmt(anchor, visitor, owner)
    if status == av.FREE:
        return f"FREE: {asked} for {duration_minutes} minutes is available. Echo this exact date and time back to the visitor."
    reason = {
        av.BUSY: "Ganesh is not available then (say only that, never why).",
        av.OUTSIDE_HOURS: "That is outside Ganesh's interview hours (9 AM-12 PM and 6 PM-9 PM IST).",
        av.TOO_SOON: f"Ganesh needs at least {rules.notice_hours} hours' notice.",
        av.PAST: "That time has already passed.",
    }[status]
    alts = av.free_slots(max(anchor, now), duration_minutes, busy, now, rules, limit=3)
    alt = "; ".join(_fmt(x, visitor, owner) for x in alts) or "none in the next two weeks"
    return f"NOT AVAILABLE: {asked}. {reason} Nearest free alternatives: {alt}."


@tool(response_format="content_and_artifact")
async def propose_schedule_form(date_iso: str, time_24h: str, timezone_name: str, format: str = "video", duration_minutes: int = 30) -> tuple[str, dict | None]:
    """Show the interview request form to the visitor, pre-filled with the date and time agreed in chat. Call it only
    after check_availability said FREE and the visitor wants to book. date_iso is YYYY-MM-DD, time_24h is HH:MM in the
    visitor's timezone timezone_name (IANA); format is video, phone or in-person. The form itself collects
    organisation, role and email, so do not ask for those in chat. Ganesh must approve before anything is confirmed."""
    rules = av.Rules.from_settings()
    visitor = _zone(timezone_name)
    fmt = format if format in ("video", "phone", "in-person") else "video"
    if visitor is None:
        return f"Unknown timezone '{timezone_name}'. Ask the visitor for their timezone.", None
    try:
        anchor = datetime.combine(date.fromisoformat(date_iso), time.fromisoformat(time_24h), tzinfo=visitor)
    except ValueError:
        return "Could not read that date or time. Ask the visitor to restate it.", None
    duration = duration_minutes if duration_minutes in (30, 45, 60) else get_settings().slot_minutes
    now = _now()
    try:
        busy = await all_busy(min(anchor, now), max(anchor, now) + timedelta(days=SEARCH_DAYS + 2))
    except CalendarUnavailable:
        return CALENDAR_DOWN, None
    if av.classify(anchor, duration, busy, now, rules) != av.FREE:
        return "That slot is not available, so no form was shown. Run check_availability and offer alternatives.", None
    form = {"date": date_iso, "time": time_24h, "timezone": timezone_name, "format": fmt}
    return "The request form is now shown to the visitor with these details. Tell them to check the form, add their organisation, role and email, and send it; Ganesh will then approve or decline.", form
