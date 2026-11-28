import json
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from app import actions, approvals, runtime, scheduling, schedule_api
from app.api import create_app
from app.config import get_settings
from app.notify import LogNotifier, webhook_secret
from app.rag.agent import build_agent
from app.requests_store import APPROVED, EXPIRED, PENDING, REJECTED, MemoryStore
from tests.test_agent import ScriptedModel

NOW = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)  # Tue 1 Dec 2026, 15:30 IST
SECRET = "test-secret-123"
PUBLIC = "https://example.test"
OWNER_CHAT = "555111"
GOOD = dict(organisation="Acme", role="AI Engineer", email="rec@acme.com", date="2026-12-03", time="19:00", timezone="Asia/Kolkata", format="video", sessionId="session-test-0001")


@pytest.fixture
def env(monkeypatch, tmp_path):
    for k, v in dict(APPROVAL_SIGNING_SECRET=SECRET, PUBLIC_BASE_URL=PUBLIC, TELEGRAM_CHAT_ID=OWNER_CHAT, TELEGRAM_BOT_TOKEN="bot-token", TELEGRAM_WEBHOOK_SECRET="", DATABASE_URL="", OWNER_EMAIL="owner@example.test", OWNER_PHONE="+91 00000 00000",
                 GOOGLE_FAKE_OUTBOX_FILE=str(tmp_path / "outbox.jsonl")).items():
        monkeypatch.setenv(k, v)
    get_settings.cache_clear()
    state = {"now": NOW, "busy": [], "outbox": tmp_path / "outbox.jsonl"}
    monkeypatch.setattr(actions, "RETRY_DELAYS", (0.0, 0.0))

    async def fake_fetch(lo, hi):
        return state["busy"]

    monkeypatch.setattr(scheduling, "fetch_busy", fake_fetch)
    monkeypatch.setattr(schedule_api, "fetch_busy", fake_fetch)
    monkeypatch.setattr(scheduling, "_now", lambda: state["now"])
    calls = []

    async def fake_tg(method, payload):
        calls.append((method, payload))

    monkeypatch.setattr(schedule_api, "_tg", fake_tg)
    state["tg"] = calls
    notifier = LogNotifier()
    runtime.configure(MemoryStore(), notifier)
    state["notifier"] = notifier
    yield state
    get_settings.cache_clear()


def make_client(script=None):
    agent = build_agent(ScriptedModel(script=script or [AIMessage(content="ok")]), checkpointer=InMemorySaver(), scheduling_stubs=True)
    return TestClient(create_app(agent, configure_runtime=False))


def link_token(url: str) -> str:
    return re.search(r"token=([\w.]+)", url).group(1)


def tokens_for(rid: str) -> tuple[str, str]:
    approve, reject = schedule_api._links(runtime.store.get(rid))
    return link_token(approve), link_token(reject)


def submit(c, **over):
    return c.post("/schedule", json={**GOOD, **over})


def decide(c, token):
    return c.post("/schedule/decision", content=urlencode({"token": token}), headers={"content-type": "application/x-www-form-urlencoded"})


# ---------------------------------------------------------------- happy paths
def test_submit_approve_and_replay(env):
    with make_client() as c:
        r = submit(c)
        assert r.status_code == 200 and r.json()["status"] == PENDING
        rid = r.json()["id"]
        msg = env["notifier"].sent[-1]
        assert "Acme" in msg and "AI Engineer" in msg and "07:00 PM IST" in msg
        approve, _ = tokens_for(rid)
        assert c.get(f"/schedule/{rid}/status").json()["status"] == PENDING
        assert "Approve this interview" in c.get(f"/schedule/decision?token={approve}").text  # GET only shows a button
        assert c.get(f"/schedule/{rid}/status").json()["status"] == PENDING
        assert "Approved" in decide(c, approve).text
        assert c.get(f"/schedule/{rid}/status").json()["status"] == APPROVED
        assert "already decided" in decide(c, approve).text  # replayed link changes nothing


def test_reject(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        _, reject = tokens_for(rid)
        assert "Declined" in decide(c, reject).text
        assert c.get(f"/schedule/{rid}/status").json()["status"] == REJECTED


# ---------------------------------------------------------------- tokens
def test_tampered_and_expired_tokens(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        approve, _ = tokens_for(rid)
        bad = approve[:-1] + ("0" if approve[-1] != "0" else "1")
        assert "not valid" in decide(c, bad).text
        swapped = approve.replace(".approve.", ".reject.")  # changing the action breaks the signature
        assert "not valid" in decide(c, swapped).text
        old = approvals.make_token(SECRET, rid, "approve", int(NOW.timestamp()) - 10)
        assert "not valid" in decide(c, old).text
        assert "not valid" in decide(c, "garbage").text
        assert c.get(f"/schedule/{rid}/status").json()["status"] == PENDING


# ---------------------------------------------------------------- validation and availability
def test_validation_errors(env):
    with make_client() as c:
        assert submit(c, email="not-an-email").status_code == 422
        assert submit(c, organisation=" ").status_code == 422
        assert submit(c, timezone="Mars/Base").status_code == 422
        assert submit(c, format="carrier-pigeon").status_code == 422
        assert submit(c, date="31-12-2026").status_code == 422
        assert not env["notifier"].sent


def test_busy_outside_hours_and_short_notice_rejected_with_alternatives(env):
    env["busy"] = [(datetime(2026, 12, 3, 13, 30, tzinfo=timezone.utc), datetime(2026, 12, 3, 14, 30, tzinfo=timezone.utc))]
    with make_client() as c:
        r = submit(c)
        assert r.status_code == 409 and "not available" in r.json()["error"] and len(r.json()["alternatives"]) == 3
        assert "Private" not in r.text
        assert submit(c, time="14:00").status_code == 409
        assert submit(c, date="2026-12-02", time="09:00").json()["error"].startswith("Ganesh needs at least 24")
        assert not env["notifier"].sent


def test_second_visitor_cannot_take_a_held_slot(env):
    with make_client() as c:
        assert submit(c).status_code == 200
        r = submit(c, email="other@corp.com")
        assert r.status_code == 409 and r.json()["alternatives"]


def test_duplicate_and_pending_caps(env):
    with make_client() as c:
        assert submit(c).status_code == 200
        assert "already requested" in submit(c).json()["error"]
        assert submit(c, time="19:30").status_code == 200
        assert submit(c, time="20:00").status_code == 429  # 2 pending per email
        assert submit(c, time="20:00", email="b@x.com").status_code == 200


def test_slot_taken_in_calendar_while_pending_blocks_approval(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        approve, _ = tokens_for(rid)
        env["busy"] = [(datetime(2026, 12, 3, 13, 0, tzinfo=timezone.utc), datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc))]
        assert "NOT approved" in decide(c, approve).text
        assert c.get(f"/schedule/{rid}/status").json()["status"] == PENDING


def test_expiry(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        approve, _ = tokens_for(rid)
        env["now"] = NOW + timedelta(hours=49)
        assert c.get(f"/schedule/{rid}/status").json()["status"] == EXPIRED
        assert "expired" in decide(c, approve).text.lower() or "not valid" in decide(c, approve).text.lower()
        # the slot is free again for someone else
        env["now"] = NOW
        assert submit(c, email="late@corp.com").status_code == 200


# ---------------------------------------------------------------- Telegram webhook
def tg(c, data, sender=OWNER_CHAT, secret=None, message=True):
    cb = {"id": "cb1", "from": {"id": int(sender)}, "data": data}
    if message:
        cb["message"] = {"message_id": 7, "chat": {"id": int(OWNER_CHAT)}, "text": "New interview request"}
    return c.post("/webhooks/telegram", json={"update_id": 1, "callback_query": cb}, headers={"x-telegram-bot-api-secret-token": webhook_secret() if secret is None else secret})


def test_telegram_approve_decline_and_security(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        assert tg(c, f"approve:{rid}", secret="wrong").status_code == 403  # not from Telegram
        assert tg(c, f"approve:{rid}", secret="").status_code == 403
        tg(c, f"approve:{rid}", sender="999")  # not the owner: ignored
        tg(c, "approve:not-an-id")
        assert c.get(f"/schedule/{rid}/status").json()["status"] == PENDING
        assert tg(c, f"approve:{rid}").status_code == 200
        assert c.get(f"/schedule/{rid}/status").json()["status"] == APPROVED
        methods = [m for m, _ in env["tg"]]
        assert methods == ["answerCallbackQuery", "editMessageText"]
        assert "APPROVED" in env["tg"][1][1]["text"] and env["tg"][1][1]["reply_markup"] == {"inline_keyboard": []}
        env["tg"].clear()
        tg(c, f"reject:{rid}")  # replay after the decision
        assert c.get(f"/schedule/{rid}/status").json()["status"] == APPROVED
        assert "already decided" in env["tg"][0][1]["text"]


def test_telegram_decline(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        tg(c, f"reject:{rid}")
        assert c.get(f"/schedule/{rid}/status").json()["status"] == REJECTED


def test_telegram_approval_blocked_by_calendar_conflict_keeps_buttons(env):
    with make_client() as c:
        rid = submit(c).json()["id"]
        env["busy"] = [(datetime(2026, 12, 3, 13, 0, tzinfo=timezone.utc), datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc))]
        tg(c, f"approve:{rid}")
        assert c.get(f"/schedule/{rid}/status").json()["status"] == PENDING
        assert "reply_markup" not in env["tg"][1][1]  # buttons stay so the owner can still decline


def test_notifier_sends_buttons_for_the_request(env, monkeypatch):
    import httpx

    from app.notify import TelegramNotifier

    sent = {}

    class R:
        def raise_for_status(self):
            pass

    monkeypatch.setattr(httpx, "post", lambda url, json, timeout: sent.update(url=url, json=json) or R())
    assert TelegramNotifier("tok", "555111").send_owner("hello", "a" * 32) is True
    row = sent["json"]["reply_markup"]["inline_keyboard"][0]
    assert [b["callback_data"] for b in row] == ["approve:" + "a" * 32, "reject:" + "a" * 32]
    assert all(len(b["callback_data"].encode()) <= 64 for b in row)  # Telegram's limit


# ---------------------------------------------------------------- agent tool and form event
def test_form_event_only_when_slot_is_free(env):
    call = AIMessage(content="", tool_calls=[{"name": "propose_schedule_form", "args": {"date_iso": "2026-12-03", "time_24h": "19:00", "timezone_name": "Asia/Kolkata", "format": "phone"}, "id": "f1"}])
    with make_client([call, AIMessage(content="Please fill the form.")]) as c:
        ev = [json.loads(line[6:]) for line in c.post("/chat", json={"message": "book 7pm thursday", "sessionId": "session-test-0002"}).text.splitlines() if line.startswith("data: ")]
    form = next(e for e in ev if e["type"] == "form")["form"]
    assert form == {"date": "2026-12-03", "time": "19:00", "timezone": "Asia/Kolkata", "format": "phone"}

    env["busy"] = [(datetime(2026, 12, 3, 13, 0, tzinfo=timezone.utc), datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc))]
    with make_client([call, AIMessage(content="Sorry, not free.")]) as c:
        ev = [json.loads(line[6:]) for line in c.post("/chat", json={"message": "book 7pm thursday", "sessionId": "session-test-0003"}).text.splitlines() if line.startswith("data: ")]
    assert not any(e["type"] == "form" for e in ev)
