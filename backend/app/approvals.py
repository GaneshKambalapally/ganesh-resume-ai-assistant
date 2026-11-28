"""Signed, expiring approval tokens. A token proves the link came from us; it is not itself single use.
Single use comes from the state machine: once a request is decided, the same token changes nothing."""

import hashlib
import hmac
import time


class InvalidToken(ValueError):
    pass


def _sig(secret: str, payload: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]


def make_token(secret: str, request_id: str, action: str, expires_ts: int) -> str:
    if not secret:
        raise RuntimeError("APPROVAL_SIGNING_SECRET is not set")
    payload = f"{request_id}.{action}.{expires_ts}"
    return f"{payload}.{_sig(secret, payload)}"


def verify_token(secret: str, token: str, now_ts: float | None = None) -> tuple[str, str]:
    """Return (request_id, action) or raise InvalidToken."""
    try:
        request_id, action, exp, sig = token.split(".")
        payload = f"{request_id}.{action}.{exp}"
        ok = bool(secret) and hmac.compare_digest(sig, _sig(secret, payload))
        expired = int(exp) < (now_ts if now_ts is not None else time.time())
    except (ValueError, AttributeError):
        raise InvalidToken("malformed token") from None
    if not ok:
        raise InvalidToken("bad signature")
    if expired:
        raise InvalidToken("expired")
    if action not in ("approve", "reject"):
        raise InvalidToken("bad action")
    return request_id, action
