import asyncio
import json
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app import availability as av
from app import scheduling
from app.google.mcp_client import fetch_busy
from app.mcp_server.calendar_server import busy_from_freebusy_response

IST = ZoneInfo("Asia/Kolkata")
RULES = av.Rules()
NOW = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)  # Tue 1 Dec 2026, 15:30 IST


def ist(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=IST)


# ---------------------------------------------------------------- engine
def test_free_slot_inside_window():
    assert av.classify(ist(2026, 12, 3, 19), 30, [], NOW, RULES) == av.FREE


def test_outside_hours_and_window_boundaries():
    assert av.classify(ist(2026, 12, 3, 14), 30, [], NOW, RULES) == av.OUTSIDE_HOURS
    assert av.classify(ist(2026, 12, 3, 11, 45), 30, [], NOW, RULES) == av.OUTSIDE_HOURS  # ends 12:15, past the window
    assert av.classify(ist(2026, 12, 3, 11, 30), 30, [], NOW, RULES) == av.FREE  # ends exactly at 12:00
    assert av.classify(ist(2026, 12, 3, 20, 30), 60, [], NOW, RULES) == av.OUTSIDE_HOURS


def test_notice_and_past():
    assert av.classify(ist(2026, 12, 2, 9), 30, [], NOW, RULES) == av.TOO_SOON  # 17.5 h away
    assert av.classify(ist(2026, 12, 2, 18), 30, [], NOW, RULES) == av.FREE  # 26.5 h away
    assert av.classify(ist(2026, 11, 30, 9), 30, [], NOW, RULES) == av.PAST


def test_overlapping_busy_blocks_but_touching_does_not():
    busy = [(ist(2026, 12, 3, 19), ist(2026, 12, 3, 20))]
    assert av.classify(ist(2026, 12, 3, 19, 30), 30, busy, NOW, RULES) == av.BUSY
    assert av.classify(ist(2026, 12, 3, 18, 30), 45, busy, NOW, RULES) == av.BUSY  # overlaps by 15 minutes
    assert av.classify(ist(2026, 12, 3, 18, 30), 30, busy, NOW, RULES) == av.FREE  # ends as the meeting starts
    assert av.classify(ist(2026, 12, 3, 20), 30, busy, NOW, RULES) == av.FREE


def test_buffer_pads_busy_intervals():
    rules = av.Rules(buffer_minutes=15)
    busy = [(ist(2026, 12, 3, 19), ist(2026, 12, 3, 20))]
    assert av.classify(ist(2026, 12, 3, 20), 30, busy, NOW, rules) == av.BUSY
    assert av.classify(ist(2026, 12, 3, 20, 30), 30, busy, NOW, rules) == av.FREE


def test_busy_in_other_timezone_representation():
    busy = [(datetime(2026, 12, 3, 13, 30, tzinfo=timezone.utc), datetime(2026, 12, 3, 14, 30, tzinfo=timezone.utc))]  # 19:00-20:00 IST
    assert av.classify(ist(2026, 12, 3, 19, 30), 30, busy, NOW, RULES) == av.BUSY


def test_window_cannot_cross_midnight_in_owner_zone():
    start = datetime(2026, 12, 3, 23, 45, tzinfo=timezone.utc)  # 05:15 IST next day: outside anyway
    assert av.classify(start, 30, [], NOW, RULES) == av.OUTSIDE_HOURS


def test_alternatives_are_the_nearest_three_free_slots():
    busy = [(ist(2026, 12, 3, 18), ist(2026, 12, 3, 20))]
    alts = av.free_slots(ist(2026, 12, 3, 18), 30, busy, NOW, RULES, limit=3)
    local = [a.astimezone(IST) for a in alts]
    assert [(x.day, x.hour, x.minute) for x in local] == [(3, 20, 0), (3, 20, 30), (4, 9, 0)]


def test_alternatives_respect_notice_window():
    alts = av.free_slots(NOW, 30, [], NOW, RULES, limit=1)
    assert alts[0] >= NOW + timedelta(hours=24)


def test_dst_visitor_shown_correctly():
    ny = ZoneInfo("America/New_York")  # EST in December, UTC-5
    start = datetime(2026, 12, 3, 8, 30, tzinfo=ny)  # 13:30 UTC = 19:00 IST
    assert av.classify(start, 30, [], NOW, RULES) == av.FREE
    summer = datetime(2026, 7, 3, 9, 30, tzinfo=ny)  # EDT, UTC-4 = 13:30 UTC = 19:00 IST
    assert av.classify(summer, 30, [], datetime(2026, 6, 20, tzinfo=timezone.utc), RULES) == av.FREE


# ---------------------------------------------------------------- privacy
def test_freebusy_response_keeps_only_start_and_end():
    resp = {"calendars": {"primary": {"busy": [{"start": "2026-12-03T13:30:00Z", "end": "2026-12-03T14:30:00Z", "summary": "Secret", "attendees": ["a@b.c"]}]}}}
    out = busy_from_freebusy_response(resp, "primary")
    assert out == [{"start": "2026-12-03T13:30:00Z", "end": "2026-12-03T14:30:00Z"}]
    assert "Secret" not in json.dumps(out)


def test_freebusy_error_is_raised():
    with pytest.raises(RuntimeError):
        busy_from_freebusy_response({"calendars": {"primary": {"errors": [{"reason": "notFound"}]}}}, "primary")


# ---------------------------------------------------------------- MCP round trip (real stdio server, fake calendar file)
def test_mcp_server_returns_busy_only(tmp_path, monkeypatch):
    f = tmp_path / "busy.json"
    f.write_text(json.dumps([{"start": "2026-12-03T13:30:00Z", "end": "2026-12-03T14:30:00Z", "summary": "Private meeting"}]), encoding="utf-8")
    monkeypatch.setenv("GOOGLE_FAKE_BUSY_FILE", str(f))
    busy = asyncio.run(fetch_busy(datetime(2026, 12, 1, tzinfo=timezone.utc), datetime(2026, 12, 10, tzinfo=timezone.utc)))
    assert busy == [(datetime(2026, 12, 3, 13, 30, tzinfo=timezone.utc), datetime(2026, 12, 3, 14, 30, tzinfo=timezone.utc))]


# ---------------------------------------------------------------- agent tool
@pytest.fixture
def fake_calendar(monkeypatch):
    state = {"busy": [(datetime(2026, 12, 3, 13, 30, tzinfo=timezone.utc), datetime(2026, 12, 3, 14, 30, tzinfo=timezone.utc))]}

    async def fake_fetch(lo, hi):
        return state["busy"]

    monkeypatch.setattr(scheduling, "fetch_busy", fake_fetch)
    monkeypatch.setattr(scheduling, "_now", lambda: NOW)
    return state


def run(**kw):
    return asyncio.run(scheduling.check_availability.ainvoke(kw))


def test_tool_free(fake_calendar):
    out = run(date_iso="2026-12-04", time_24h="19:00", timezone_name="Asia/Kolkata")
    assert out.startswith("FREE") and "07:00 PM IST" in out


def test_tool_busy_gives_alternatives_and_no_reason(fake_calendar):
    out = run(date_iso="2026-12-03", time_24h="19:00", timezone_name="Asia/Kolkata")
    assert out.startswith("NOT AVAILABLE") and "never why" in out and "Nearest free alternatives" in out
    assert "08:00 PM" in out


def test_tool_converts_visitor_timezone(fake_calendar):
    out = run(date_iso="2026-12-03", time_24h="08:30", timezone_name="America/New_York")  # 19:00 IST, busy
    assert out.startswith("NOT AVAILABLE") and "for Ganesh" in out


def test_tool_outside_hours_and_notice(fake_calendar):
    assert "outside Ganesh's interview hours" in run(date_iso="2026-12-04", time_24h="14:00")
    assert "24 hours" in run(date_iso="2026-12-02", time_24h="09:00")


def test_tool_lists_slots_for_a_day(fake_calendar):
    out = run(date_iso="2026-12-04", timezone_name="Asia/Kolkata")
    assert "09:00 AM" in out and "Free 30-minute" in out


def test_tool_bad_input(fake_calendar):
    assert "Unknown timezone" in run(date_iso="2026-12-04", time_24h="19:00", timezone_name="Mars/Base")
    assert "Could not read" in run(date_iso="not-a-date", time_24h="19:00")


def test_tool_calendar_down(monkeypatch):
    from app.google.mcp_client import CalendarUnavailable

    async def boom(lo, hi):
        raise CalendarUnavailable("x")

    monkeypatch.setattr(scheduling, "fetch_busy", boom)
    monkeypatch.setattr(scheduling, "_now", lambda: NOW)
    assert "could not be checked" in run(date_iso="2026-12-04", time_24h="19:00")
