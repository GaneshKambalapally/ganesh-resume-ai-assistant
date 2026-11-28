"""Stage 4.7-4.9: availability engine. Pure functions: no network, no clock reads (callers pass `now`).

Given the owner's rules and the busy intervals from the calendar, decide whether a requested slot is
bookable and propose the nearest free alternatives. Only busy/free is known here, never why a time is busy.
"""

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.config import get_settings

Interval = tuple[datetime, datetime]  # timezone-aware, any zone


@dataclass(frozen=True)
class Rules:
    tz: str = "Asia/Kolkata"
    windows: tuple[tuple[time, time], ...] = ((time(9), time(12)), (time(18), time(21)))
    notice_hours: int = 24
    buffer_minutes: int = 0
    step_minutes: int = 30

    @classmethod
    def from_settings(cls) -> "Rules":
        s = get_settings()
        wins = []
        for part in s.availability_windows.split(","):
            a, b = part.strip().split("-")
            wins.append((time.fromisoformat(a), time.fromisoformat(b)))
        return cls(s.availability_tz, tuple(wins), s.notice_hours, s.buffer_minutes, s.slot_step_minutes)

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.tz)


FREE, BUSY, OUTSIDE_HOURS, TOO_SOON, PAST = "free", "busy", "outside_hours", "too_soon", "past"


def within_windows(start: datetime, end: datetime, rules: Rules) -> bool:
    s, e = start.astimezone(rules.zone), end.astimezone(rules.zone)
    if s.date() != e.date():
        return False
    return any(ws <= s.time() and e.time() <= we for ws, we in rules.windows)


def is_busy(start: datetime, end: datetime, busy: list[Interval], buffer_minutes: int = 0) -> bool:
    pad = timedelta(minutes=buffer_minutes)
    return any(start < b_end + pad and end > b_start - pad for b_start, b_end in busy)


def classify(start: datetime, minutes: int, busy: list[Interval], now: datetime, rules: Rules) -> str:
    end = start + timedelta(minutes=minutes)
    if start <= now:
        return PAST
    if start < now + timedelta(hours=rules.notice_hours):
        return TOO_SOON
    if not within_windows(start, end, rules):
        return OUTSIDE_HOURS
    if is_busy(start, end, busy, rules.buffer_minutes):
        return BUSY
    return FREE


def free_slots(frm: datetime, minutes: int, busy: list[Interval], now: datetime, rules: Rules, limit: int = 3, days: int = 14) -> list[datetime]:
    """The next `limit` bookable start times at or after `frm` (timezone-aware), on the rules' step grid."""
    zone = rules.zone
    earliest = max(frm, now + timedelta(hours=rules.notice_hours))
    day = earliest.astimezone(zone).date()
    out: list[datetime] = []
    step = timedelta(minutes=rules.step_minutes)
    for offset in range(days + 1):
        d = day + timedelta(days=offset)
        for ws, we in rules.windows:
            cur = datetime.combine(d, ws, tzinfo=zone)
            stop = datetime.combine(d, we, tzinfo=zone)
            while cur + timedelta(minutes=minutes) <= stop:
                if cur >= earliest and classify(cur, minutes, busy, now, rules) == FREE:
                    out.append(cur.astimezone(timezone.utc))
                    if len(out) >= limit:
                        return out
                cur += step
    return out


def slots_on_date(d, minutes: int, busy: list[Interval], now: datetime, rules: Rules, tz: ZoneInfo) -> list[datetime]:
    """All bookable start times whose local date (in the owner's zone) is `d`."""
    out: list[datetime] = []
    step = timedelta(minutes=rules.step_minutes)
    for ws, we in rules.windows:
        cur = datetime.combine(d, ws, tzinfo=rules.zone)
        stop = datetime.combine(d, we, tzinfo=rules.zone)
        while cur + timedelta(minutes=minutes) <= stop:
            if classify(cur, minutes, busy, now, rules) == FREE:
                out.append(cur.astimezone(tz))
            cur += step
    return out
