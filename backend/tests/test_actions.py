import asyncio
import json

import pytest

from app import actions, emails, runtime
from app.google.mcp_client import CalendarUnavailable
from app.mcp_server import calendar_server
from app.requests_store import APPROVED, REJECTED
from tests.test_schedule import env, link_token, make_client, submit, tg, tokens_for, decide  # noqa: F401  (env is a fixture)


def outbox(env) -> list[dict]:
    path = env["outbox"]
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


class SpyNotifier:
    def __init__(self):
        self.calls = []

    def send_owner(self, text, request_id="", kind="decision"):
        self.calls.append((kind, text))
        return True


# ---------------------------------------------------------------- end to end through the real MCP server (fake outbox)
def test_approval_creates_event_and_sends_confirmation(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        before = len(outbox(env))  # the owner fallback email for the new request
        tg(c, f"approve:{rid}")
        items = outbox(env)[before:]
        event = next(i for i in items if i["kind"] == "event")
        mail = next(i for i in items if i["kind"] == "email")
        assert event["event_id"] == rid and event["summary"] == "Interview: Acme - AI Engineer"
        assert "meet" not in json.dumps(event).lower()  # no video link
        assert mail["to"] == "rec@acme.com" and mail["subject"].startswith("Interview request accepted")
        assert not mail["ics"]  # the interviewer sends the invite
        assert mail["reply_to"] == "owner@example.test"
        r = runtime.store.get(rid)
        assert r.calendar_event_id == rid and r.emailed_at and not r.actions_error


def test_replay_never_duplicates_event_or_email(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        tg(c, f"approve:{rid}")
        n = len(outbox(env))
        tg(c, f"approve:{rid}")  # same decision again
        asyncio.run(actions.run_actions(rid))  # and a manual re-run
        assert len(outbox(env)) == n


def test_decline_sends_polite_email_and_no_event(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        tg(c, f"reject:{rid}")
        kinds = [(i["kind"], i.get("subject", "")) for i in outbox(env)]
        assert not any(k == "event" for k, _ in kinds)
        mail = [i for i in outbox(env) if i["kind"] == "email" and i["to"] == "rec@acme.com"]
        assert len(mail) == 1 and mail[0]["subject"].startswith("Your interview request")
        assert "not able to take an interview" in mail[0]["text"] and not mail[0]["ics"]
        assert runtime.store.get(rid).status == REJECTED


def test_owner_gets_fallback_email_with_links_on_new_request(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        owner_mail = next(i for i in outbox(env) if i["kind"] == "email" and i["to"] == "owner@example.test")
        approve, reject = tokens_for(rid)
        assert approve in owner_mail["text"] and reject in owner_mail["text"]
        # the link works: page, then the confirm button
        assert "Approve this interview" in c.get(f"/schedule/decision?token={approve}").text
        assert "Approved" in decide(c, approve).text
        assert runtime.store.get(rid).status == APPROVED
        assert any(i["kind"] == "event" for i in outbox(env))


# ---------------------------------------------------------------- failure injection (no MCP, scripted calls)
def test_email_failure_alerts_owner_then_retry_finishes_without_duplicate_event(env, monkeypatch):
    spy = SpyNotifier()
    runtime.configure(notifier_=spy)
    sent = {"event": 0, "email": 0}
    state = {"email_ok": False}

    async def fake_call(name, args, timeout=0):
        if name == "send_email" and args["to"] == "rec@acme.com":
            if not state["email_ok"]:
                raise CalendarUnavailable("gmail down")
            sent["email"] += 1
        elif name == "create_event":
            sent["event"] += 1
        return {}

    monkeypatch.setattr(actions, "call_tool", fake_call)
    with make_client() as c:
        rid = submit(c).json()["id"]
        tg(c, f"approve:{rid}")
        r = runtime.store.get(rid)
        assert r.status == APPROVED and r.calendar_event_id and not r.emailed_at and "gmail down" in r.actions_error
        assert sent == {"event": 1, "email": 0}
        kind, text = spy.calls[-1]
        assert kind == "retry" and "Tap Retry" in text
        # the owner fixes things and taps Retry (only the owner can)
        state["email_ok"] = True
        tg(c, f"retry:{rid}", sender="999")
        assert sent["email"] == 0
        tg(c, f"retry:{rid}")
        r = runtime.store.get(rid)
        assert r.emailed_at and not r.actions_error
        assert sent == {"event": 1, "email": 1}  # the event was NOT created a second time
        assert spy.calls[-1][0] == "info" and "Accepted" in spy.calls[-1][1]


def test_event_failure_is_retried_then_reported(env, monkeypatch):
    spy = SpyNotifier()
    runtime.configure(notifier_=spy)
    attempts = []

    async def fake_call(name, args, timeout=0):
        if name == "create_event":
            attempts.append(1)
            raise CalendarUnavailable("calendar down")
        return {}

    monkeypatch.setattr(actions, "call_tool", fake_call)
    with make_client() as c:
        rid = submit(c).json()["id"]
        tg(c, f"approve:{rid}")
    assert len(attempts) == 3  # 1 try + 2 retries
    r = runtime.store.get(rid)
    assert r.status == APPROVED and not r.calendar_event_id and not r.emailed_at
    assert "the calendar event" in spy.calls[-1][1]


# ---------------------------------------------------------------- email wording
def test_confirmation_wording_and_signature(env):
    with make_client() as c:
        rid = submit(c, timezone="America/New_York", time="08:30", format="phone").json()["id"]
    r = runtime.store.get(rid)
    m = emails.confirmation(r)
    assert "Thursday, 03 December 2026" in m.text and "08:30 AM EST" in m.text and "07:00 PM IST" in m.text
    assert "feel free to block my calendar for this time" in m.text and "send me a calendar invite" in m.text
    assert "the number I should call" in m.text and "30 minutes" in m.text and "Phone call" in m.text
    assert "accepted your interview request for the AI Engineer role at Acme" in m.text and "I am available at the time you requested" in m.text and "scheduled" not in m.text.lower()
    assert m.text.rstrip().endswith("GitHub: " + emails.GITHUB) and "Warm regards," in m.text and "+91 00000 00000" in m.text
    assert "Acme" in m.html and "<table" in m.html and "meet.google" not in m.text.lower()


def test_html_escapes_visitor_input(env):
    with make_client() as c:
        rid = submit(c, organisation="<script>alert(1)</script>").json()["id"]
    assert "<script>" not in emails.confirmation(runtime.store.get(rid)).html


# ---------------------------------------------------------------- MCP tool guards
def test_mcp_tools_reject_bad_input(env):
    with pytest.raises(ValueError):
        calendar_server.send_email("not-an-address", "s", "t")
    with pytest.raises(ValueError):
        calendar_server.send_email("a@b.co", "line" + chr(10) + "Bcc: x@y.z", "t")
    with pytest.raises(ValueError):
        calendar_server.create_event("short", "s", "d", "2026-12-03T13:30:00Z", "2026-12-03T14:00:00Z")
    with pytest.raises(ValueError):
        calendar_server.create_event("a" * 32, "s", "d", "2026-12-03T14:00:00Z", "2026-12-03T13:30:00Z")
