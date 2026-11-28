"""Google MCP server (stdio). Tools: get_free_busy (busy intervals only: no titles, attendees, locations or
descriptions ever leave this process), create_event (idempotent: the event id is derived from the request id) and
send_email (Gmail).

    python -m app.mcp_server.calendar_server
"""

import json
from datetime import datetime, timedelta, timezone

from mcp.server.fastmcp import FastMCP

from app.config import get_settings

MAX_RANGE = timedelta(days=62)
mcp = FastMCP("calendar")


def _parse(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError(f"{value!r} needs a timezone offset (use UTC, e.g. 2026-12-01T00:00:00Z)")
    return dt.astimezone(timezone.utc)


def busy_from_freebusy_response(resp: dict, calendar_id: str) -> list[dict]:
    """Reduce a Google freeBusy response to bare {start, end} pairs (the only fields kept)."""
    raw = resp.get("calendars", {}).get(calendar_id, {})
    if raw.get("errors"):
        raise RuntimeError(f"Calendar not readable: {raw['errors'][0].get('reason', 'unknown')}")
    return [{"start": b["start"], "end": b["end"]} for b in raw.get("busy", [])]


def _fake_busy(path: str, lo: datetime, hi: datetime) -> list[dict]:
    items = json.loads(open(path, encoding="utf-8").read())
    return [{"start": b["start"], "end": b["end"]} for b in items if _parse(b["end"]) > lo and _parse(b["start"]) < hi]


@mcp.tool()
def get_free_busy(time_min: str, time_max: str) -> str:
    """Return the owner's busy time ranges between two ISO-8601 timestamps with timezone (max 62 days).
    Output is JSON {"busy": [{"start": ..., "end": ...}]} in UTC and contains no event details."""
    lo, hi = _parse(time_min), _parse(time_max)
    if hi <= lo or hi - lo > MAX_RANGE:
        raise ValueError("time_max must be after time_min and within 62 days")
    s = get_settings()
    if s.google_fake_busy_file:
        return json.dumps({"busy": _fake_busy(s.google_fake_busy_file, lo, hi)})

    from googleapiclient.discovery import build

    from app.google.auth import load_credentials

    service = build("calendar", "v3", credentials=load_credentials(), cache_discovery=False)
    body = {"timeMin": lo.isoformat(), "timeMax": hi.isoformat(), "items": [{"id": s.google_calendar_id}]}
    resp = service.freebusy().query(body=body).execute()
    return json.dumps({"busy": busy_from_freebusy_response(resp, s.google_calendar_id)})


def _outbox(kind: str, payload: dict) -> str:
    """Dev/test mode: record what would have been created or sent instead of touching Google."""
    with open(get_settings().google_fake_outbox_file, "a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, **payload}) + chr(10))
    return json.dumps({"fake": True})


@mcp.tool()
def create_event(request_id: str, summary: str, description: str, start: str, end: str, timezone_name: str = "Asia/Kolkata") -> str:
    """Create the interview event on the owner's calendar (no attendees, no video link). `request_id` (32 hex
    characters) becomes the event id, so calling this twice for one request never creates two events.
    start and end are ISO-8601 with timezone. Returns JSON {"event_id": ...}."""
    import re

    if not re.fullmatch(r"[a-f0-9]{32}", request_id):
        raise ValueError("request_id must be 32 lowercase hex characters")
    lo, hi = _parse(start), _parse(end)
    if hi <= lo:
        raise ValueError("end must be after start")
    s = get_settings()
    if s.google_fake_outbox_file:
        _outbox("event", {"event_id": request_id, "summary": summary, "description": description, "start": lo.isoformat(), "end": hi.isoformat()})
        return json.dumps({"event_id": request_id})

    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError

    from app.google.auth import load_credentials

    service = build("calendar", "v3", credentials=load_credentials(), cache_discovery=False)
    body = {"id": request_id, "summary": summary[:200], "description": description[:2000],
            "start": {"dateTime": lo.isoformat(), "timeZone": timezone_name}, "end": {"dateTime": hi.isoformat(), "timeZone": timezone_name},
            "reminders": {"useDefault": True}}
    try:
        service.events().insert(calendarId=s.google_calendar_id, body=body).execute()
    except HttpError as exc:
        if exc.resp.status != 409:  # 409 = this request's event already exists: fine, that is the idempotency
            raise
    return json.dumps({"event_id": request_id})


@mcp.tool()
def send_email(to: str, subject: str, text: str, html: str = "", ics: str = "", reply_to: str = "") -> str:
    """Send an email from the owner's Gmail account: plain text, optional HTML alternative, optional .ics invite
    attachment (the full text of the .ics file). Returns JSON {"message_id": ...}."""
    import re

    if not re.fullmatch(r"[^@\s<>,;]{1,64}@[^@\s<>,;]+\.[^@\s<>,;]{2,}", to):
        raise ValueError("invalid recipient address")
    if chr(10) in subject or chr(13) in subject:
        raise ValueError("invalid subject")
    s = get_settings()
    if s.google_fake_outbox_file:
        return _outbox("email", {"to": to, "subject": subject, "text": text, "html": html, "ics": ics, "reply_to": reply_to})

    import base64
    from email.message import EmailMessage
    from email.utils import formataddr

    from googleapiclient.discovery import build

    from app.google.auth import load_credentials

    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    if s.owner_email:
        msg["From"] = formataddr(("Ganesh Kambalapally", s.owner_email))
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    if ics:
        msg.add_attachment(ics.encode("utf-8"), maintype="text", subtype="calendar", filename="interview.ics", params={"method": "PUBLISH"})
    service = build("gmail", "v1", credentials=load_credentials(), cache_discovery=False)
    sent = service.users().messages().send(userId="me", body={"raw": base64.urlsafe_b64encode(msg.as_bytes()).decode()}).execute()
    return json.dumps({"message_id": sent.get("id", "")})


if __name__ == "__main__":
    mcp.run("stdio")
