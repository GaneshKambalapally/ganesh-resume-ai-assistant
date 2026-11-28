"""Owner notification: a Telegram message with Approve / Decline buttons, or a log line when Telegram is not configured.

The email fallback (signed links) is only logged until Stage 6 adds Gmail sending.
"""

import hashlib
import hmac
import logging
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx

from app.config import get_settings
from app.requests_store import ScheduleRequest

log = logging.getLogger("notify")
FORMAT_LABEL = {"video": "Video call", "phone": "Phone call", "in-person": "In person (Hyderabad)"}
API = "https://api.telegram.org"


class Notifier(Protocol):
    def send_owner(self, text: str, request_id: str = "", kind: str = "decision") -> bool: ...


class LogNotifier:
    """Used when Telegram is not configured: the message is only logged. Records what was 'sent' for tests."""

    def __init__(self):
        self.sent: list[str] = []

    def send_owner(self, text: str, request_id: str = "", kind: str = "decision") -> bool:
        self.sent.append(text)
        log.info("OWNER NOTIFICATION (not sent, Telegram not configured):\n%s", text)
        return False


def approval_buttons(request_id: str, kind: str = "decision") -> dict:
    if kind == "retry":
        return {"inline_keyboard": [[{"text": "Retry", "callback_data": f"retry:{request_id}"}]]}
    return {"inline_keyboard": [[
        {"text": "Approve", "callback_data": f"approve:{request_id}"},
        {"text": "Decline", "callback_data": f"reject:{request_id}"},
    ]]}


class TelegramNotifier:
    def __init__(self, token: str, chat_id: str):
        self.token, self.chat_id = token, chat_id

    def send_owner(self, text: str, request_id: str = "", kind: str = "decision") -> bool:
        payload: dict = {"chat_id": self.chat_id, "text": text}
        if request_id and kind != "info":
            payload["reply_markup"] = approval_buttons(request_id, kind)
        try:
            httpx.post(f"{API}/bot{self.token}/sendMessage", json=payload, timeout=15).raise_for_status()
            return True
        except Exception as exc:  # never log the URL: it contains the bot token
            log.error("Telegram send failed: %s", type(exc).__name__)
            return False


def get_notifier() -> Notifier:
    s = get_settings()
    if s.telegram_bot_token and s.telegram_chat_id:
        return TelegramNotifier(s.telegram_bot_token, s.telegram_chat_id)
    return LogNotifier()


def webhook_secret() -> str:
    """Secret Telegram echoes in a header on every webhook call (derived from the signing secret unless set)."""
    s = get_settings()
    if s.telegram_webhook_secret:
        return s.telegram_webhook_secret
    return hmac.new(s.approval_signing_secret.encode(), b"telegram-webhook", hashlib.sha256).hexdigest()[:48]


def owner_message(r: ScheduleRequest) -> str:
    ist = r.start_utc.astimezone(ZoneInfo(get_settings().availability_tz))
    visitor = r.start_utc.astimezone(ZoneInfo(r.visitor_tz))
    return "\n".join([
        f"New interview request [{r.code}]",
        f"Organisation: {r.organisation}",
        f"Role: {r.role}",
        f"Email: {r.email}",
        f"When: {ist:%a %d %b %Y, %I:%M %p} IST ({visitor:%I:%M %p} {r.visitor_tz})",
        f"Format: {FORMAT_LABEL.get(r.format, r.format)}",
    ])
