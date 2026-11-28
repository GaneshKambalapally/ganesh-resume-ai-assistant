"""Stage 7.5: data retention. Decided or expired interview requests (which hold visitor emails) are deleted
after RETENTION_DAYS. Chat history is only kept in memory and disappears on restart."""

import asyncio
import logging
from datetime import timedelta

from app import runtime, scheduling
from app.config import get_settings

log = logging.getLogger("retention")
INTERVAL_S = 24 * 3600


async def purge_once() -> int:
    s = get_settings()
    if s.retention_days <= 0:
        return 0
    cutoff = scheduling._now() - timedelta(days=s.retention_days)
    n = await asyncio.to_thread(runtime.store.delete_older_than, cutoff)
    if n:
        log.info("retention: deleted %d old requests", n)
    return n


async def run_forever() -> None:
    while True:
        try:
            await purge_once()
        except Exception as exc:  # never let the job die
            log.warning("retention job failed: %s", type(exc).__name__)
        await asyncio.sleep(INTERVAL_S)
