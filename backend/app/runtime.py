"""Process-wide handles used by the agent tools and the schedule API (set at startup, replaced in tests)."""

from app.notify import LogNotifier, Notifier
from app.requests_store import MemoryStore, Store

store: Store = MemoryStore()
notifier: Notifier = LogNotifier()


def configure(store_: Store | None = None, notifier_: Notifier | None = None) -> None:
    global store, notifier
    if store_ is not None:
        store = store_
    if notifier_ is not None:
        notifier = notifier_
