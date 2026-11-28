"""Email wording (Stage 6): confirmation, decline and the owner's fallback email. Written in the owner's voice,
warm and polite, and signed with his signature. Pure functions: easy to review and to test."""

import html
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.requests_store import ScheduleRequest

NAME = "Ganesh Kambalapally"
TITLE = "Agentic AI Engineer | Hyderabad, India"
LINKEDIN = "https://www.linkedin.com/in/ganesh-kambalapally-7a3048249"
GITHUB = "https://github.com/GaneshKambalapally"
FORMAT_LABEL = {"video": "Video call", "phone": "Phone call", "in-person": "In person, Hyderabad"}
JOINING = {
    "video": "the meeting link",
    "phone": "the number I should call",
    "in-person": "the address and any entry instructions",
}


@dataclass(frozen=True)
class Email:
    subject: str
    text: str
    html: str


def signature_lines() -> list[str]:
    s = get_settings()
    contact = " | ".join(x for x in (s.owner_phone, s.owner_email) if x)
    return ["Warm regards,", NAME, TITLE] + ([contact] if contact else []) + [f"LinkedIn: {LINKEDIN}", f"GitHub: {GITHUB}"]


def _html(paragraphs: list[str], table: list[tuple[str, str]] | None = None) -> str:
    p = lambda t: f"<p style='margin:0 0 14px'>{html.escape(t)}</p>"  # noqa: E731
    parts = [p(x) for x in paragraphs[:-1]]
    if table:
        rows = "".join(f"<tr><td style='padding:2px 14px 2px 0;color:#555'>{html.escape(k)}</td><td><b>{html.escape(v)}</b></td></tr>" for k, v in table)
        parts.insert(1, f"<table style='margin:0 0 16px'>{rows}</table>")
    parts.append(p(paragraphs[-1]))
    sig = signature_lines()
    sig_html = f"<p style='margin:18px 0 0'>{html.escape(sig[0])}<br><b>{html.escape(sig[1])}</b><br>" + "<br>".join(html.escape(x) for x in sig[2:]) + "</p>"
    return f"<div style='font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.5;color:#111'>{''.join(parts)}{sig_html}</div>"


def _when(r: ScheduleRequest) -> tuple[str, str]:
    visitor = r.start_utc.astimezone(ZoneInfo(r.visitor_tz))
    ist = r.start_utc.astimezone(ZoneInfo(get_settings().availability_tz))
    clock = f"{visitor:%I:%M %p} {visitor.tzname()} ({r.visitor_tz})"
    if visitor.utcoffset() != ist.utcoffset():  # only add the IST equivalent when the visitor is elsewhere
        clock += f", which is {ist:%I:%M %p} IST"
    return f"{visitor:%A, %d %B %Y}", clock


def confirmation(r: ScheduleRequest) -> Email:
    day, clock = _when(r)
    minutes = int((r.end_utc - r.start_utc).total_seconds() // 60)
    intro = f"Thank you for your interest and for taking the time to reach out. I am happy to let you know that I have accepted your interview request for the {r.role} role at {r.organisation}, and I am available at the time you requested:"
    ask = (
        f"Could you please reply to this email with {JOINING.get(r.format, 'the joining details')}, or send me a calendar invite? "
        "Please feel free to block my calendar for this time. "
        "If anything changes on your side, or you would like a different time, just let me know and we will sort it out together."
    )
    close = "I am looking forward to speaking with you."
    rows = [("Date", day), ("Time", clock), ("Duration", f"{minutes} minutes"), ("Format", FORMAT_LABEL.get(r.format, r.format))]
    text = "\n".join(["Hello,", "", intro, "", *(f"  {k}: {v}" for k, v in rows), "", ask, "", close, "", *signature_lines()])
    return Email(f"Interview request accepted: {day} | {NAME}", text, _html(["Hello,", intro, ask, close], rows))


def decline(r: ScheduleRequest) -> Email:
    day, clock = _when(r)
    body = [
        "Hello,",
        f"Thank you very much for reaching out about the {r.role} role at {r.organisation}, and for your interest in speaking with me.",
        f"I am sorry to say that I am not able to take an interview at the time you requested ({day}, {clock}).",
        "If you would still like to speak, I would be glad to find another time that works for both of us. Please reply to this email with a few options, or send a new request through the chat on my resume website.",
        "Thank you for your understanding, and I hope we can connect soon.",
    ]
    text = "\n".join([body[0], "", *[x for para in body[1:] for x in (para, "")], *signature_lines()])
    return Email(f"Your interview request | {NAME}", text, _html(body))


def owner_fallback(r: ScheduleRequest, approve_url: str, reject_url: str) -> Email:
    ist = r.start_utc.astimezone(ZoneInfo(get_settings().availability_tz))
    text = "\n".join([
        f"New interview request [{r.code}]", "",
        f"Organisation: {r.organisation}", f"Role: {r.role}", f"Email: {r.email}",
        f"When: {ist:%a %d %b %Y, %I:%M %p} IST ({r.visitor_tz})", f"Format: {FORMAT_LABEL.get(r.format, r.format)}", "",
        f"Approve: {approve_url}", f"Decline: {reject_url}", "",
        "(You also received this on Telegram. Either way works; a decision can only be made once.)",
    ])
    return Email(f"Interview request [{r.code}]: {r.organisation}", text, "")
