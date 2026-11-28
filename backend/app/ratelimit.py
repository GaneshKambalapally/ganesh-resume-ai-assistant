"""Stage 7.1/7.3: per-IP rate limits and the shared secret between the website's proxy and this API.

The browser only talks to the Next.js site; the site forwards to this API with an `x-proxy-secret` header and the
visitor's address in `x-forwarded-for`. With PROXY_SECRET set, the API trusts that address only when the secret
matches, and refuses /chat and /schedule calls that do not carry it (so nobody can use the API directly).
Counters are in memory: they reset when the server restarts, which is fine for a single instance.
"""

import hmac
import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse

from app.config import get_settings


class RateLimiter:
    def __init__(self):
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_s: int, now: float | None = None) -> int:
        """Count a hit. Returns 0 if allowed, else the seconds to wait (nothing is counted when refused)."""
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= now - window_s:
                q.popleft()
            if len(q) >= limit:
                return max(1, int(q[0] + window_s - now) + 1)
            q.append(now)
            if len(self._hits) > 20000:  # keep memory bounded under a flood of distinct keys
                for k in [k for k, v in self._hits.items() if not v][:5000]:
                    self._hits.pop(k, None)
            return 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def from_trusted_proxy(request: Request) -> bool:
    secret = get_settings().proxy_secret
    return bool(secret) and hmac.compare_digest(request.headers.get("x-proxy-secret", ""), secret)


def client_ip(request: Request) -> str:
    secret = get_settings().proxy_secret
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd and (from_trusted_proxy(request) or not secret):  # without a configured secret (dev) the header is trusted
        return fwd.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "")[:64]


def guard(request: Request, bucket: str, rules: list[tuple[int, int]]) -> JSONResponse | None:
    """Reject calls that skipped the proxy, then apply the (limit, window seconds) rules for this client address."""
    if get_settings().proxy_secret and not from_trusted_proxy(request):
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    ip = client_ip(request)
    for i, (limit, window) in enumerate(rules):
        wait = limiter.check(f"{bucket}:{i}:{ip}", limit, window)
        if wait:
            return JSONResponse(
                {"error": "You are sending requests too quickly. Please wait a moment and try again.", "alternatives": []},
                status_code=429, headers={"Retry-After": str(wait)},
            )
    return None
