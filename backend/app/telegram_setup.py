"""Telegram setup.

    python -m app.telegram_setup      # after pressing Start in your bot and sending it any message

Finds your chat id (saves it to backend/.env as TELEGRAM_CHAT_ID), then points the bot's webhook at
PUBLIC_BASE_URL/webhooks/telegram. The API also re-registers the webhook at every start, which matters
because a free tunnel gets a new address each time it restarts.
"""

import logging
import re

import httpx

from app.config import BACKEND_DIR, get_settings
from app.notify import API, webhook_secret

log = logging.getLogger("telegram")


def _call(method: str, payload: dict | None = None) -> dict:
    r = httpx.post(f"{API}/bot{get_settings().telegram_bot_token}/{method}", json=payload or {}, timeout=20)
    return r.json()


def register_webhook() -> bool:
    s = get_settings()
    if not (s.telegram_bot_token and s.public_base_url):
        return False
    res = _call("setWebhook", {
        "url": f"{s.public_base_url.rstrip('/')}/webhooks/telegram",
        "secret_token": webhook_secret(),
        "allowed_updates": ["callback_query"],
        "drop_pending_updates": True,
    })
    if not res.get("ok"):
        log.error("Telegram setWebhook failed: %s", res.get("description"))
    return bool(res.get("ok"))


def find_chat_id() -> str | None:
    _call("deleteWebhook")  # getUpdates does not work while a webhook is set
    for upd in reversed(_call("getUpdates").get("result", [])):
        chat = (upd.get("message") or {}).get("chat")
        if chat:
            return str(chat["id"])
    return None


def save_chat_id(chat_id: str) -> None:
    path = BACKEND_DIR / ".env"
    text = path.read_text(encoding="utf-8")
    line = f"TELEGRAM_CHAT_ID={chat_id}"
    text = re.sub(r"^TELEGRAM_CHAT_ID=.*$", line, text, flags=re.M) if re.search(r"^TELEGRAM_CHAT_ID=", text, re.M) else text.rstrip("\n") + "\n" + line + "\n"
    path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    s = get_settings()
    if not s.telegram_bot_token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in backend/.env first.")
    me = _call("getMe")
    if not me.get("ok"):
        raise SystemExit("Telegram rejected the bot token.")
    print("Bot:", "@" + me["result"]["username"])
    cid = s.telegram_chat_id or find_chat_id()
    if not cid:
        raise SystemExit("No chat found. Open your bot in Telegram, press Start, send it a message, then run this again.")
    if not s.telegram_chat_id:
        save_chat_id(cid)
        print("Saved TELEGRAM_CHAT_ID to .env")
    print("Webhook registered:", register_webhook() if s.public_base_url else "skipped (PUBLIC_BASE_URL not set)")
