"""Tell the owner on Telegram when the Google sign-in stops working (it expires every 7 days while the Google
consent screen is in Testing). Alerts are throttled, and a background check finds the problem before a visitor does."""

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone

from app import runtime
from app.config import get_settings

log = logging.getLogger("google-alerts")
THROTTLE_S = 12 * 3600
CHECK_EVERY_S = 6 * 3600
FIRST_CHECK_AFTER_S = 90
AUTH_PROBLEMS = ("consent expired", "not connected", "missing permissions", "invalid_grant", "revoked")
_last_alert = 0.0


def is_auth_problem(text: str) -> bool:
    low = text.lower()
    return any(p in low for p in AUTH_PROBLEMS)


def maybe_alert(error_text: str, now: float | None = None) -> bool:
    """Send one Telegram alert for a Google authorisation problem (at most one per 12 hours). Returns True if sent."""
    global _last_alert
    if not is_auth_problem(error_text) or get_settings().google_fake_busy_file:
        return False
    now = time.monotonic() if now is None else now
    if _last_alert and now - _last_alert < THROTTLE_S:
        return False
    _last_alert = now
    runtime.notifier.send_owner(
        "Google sign-in needs attention: the calendar and email connection stopped working, so availability checks and booking "
        "emails will fail until you sign in again. Run `python -m app.google.consent`, then update the GOOGLE_TOKEN_JSON secret "
        "if the API runs on a host.",
        "", "info",
    )
    return True


def reset_throttle() -> None:
    global _last_alert
    _last_alert = 0.0


async def watch_google() -> None:
    """Every few hours, ask the calendar for the next hour: a failure raises the alert above (through mcp_client)."""
    from app.google.mcp_client import CalendarUnavailable, fetch_busy

    await asyncio.sleep(FIRST_CHECK_AFTER_S)
    while True:
        try:
            now = datetime.now(timezone.utc)
            await fetch_busy(now, now + timedelta(hours=1))
        except CalendarUnavailable:
            pass  # the alert (if it is an authorisation problem) was sent by mcp_client
        except Exception as exc:
            log.warning("google check failed: %s", type(exc).__name__)
        await asyncio.sleep(CHECK_EVERY_S)
