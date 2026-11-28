"""Scheduling requests: model, state machine and storage (Postgres, or in memory for dev and tests).

States: PENDING -> APPROVED | REJECTED | EXPIRED | CANCELLED. A transition only succeeds from the
expected state, so repeating a decision (replayed link, double tap) changes nothing.
"""

import threading
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Protocol

PENDING, APPROVED, REJECTED, EXPIRED, CANCELLED = "PENDING", "APPROVED", "REJECTED", "EXPIRED", "CANCELLED"
HOLDING = (PENDING, APPROVED)  # states that occupy the slot
BASE_COLUMNS = "id, code, session_id, organisation, role, email, start_utc, end_utc, visitor_tz, format, status, client_ip, created_at, expires_at, decided_at, decision_note"
COLUMNS = BASE_COLUMNS + ", calendar_event_id, emailed_at, actions_error"
ACTION_FIELDS = ("calendar_event_id", "emailed_at", "actions_error")
MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


@dataclass(frozen=True)
class ScheduleRequest:
    id: str
    code: str
    session_id: str
    organisation: str
    role: str
    email: str
    start_utc: datetime
    end_utc: datetime
    visitor_tz: str
    format: str
    status: str
    client_ip: str
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None = None
    decision_note: str = ""
    calendar_event_id: str = ""  # set once the Google Calendar event exists (Stage 6)
    emailed_at: datetime | None = None  # set once the confirmation or decline email was sent
    actions_error: str = ""  # last failure of the post-decision actions, empty when fine


class Store(Protocol):
    def create_if_free(self, r: ScheduleRequest) -> bool: ...
    def get(self, id: str) -> ScheduleRequest | None: ...
    def get_pending_by_code(self, code: str) -> ScheduleRequest | None: ...
    def transition(self, id: str, from_status: tuple[str, ...], to: str, note: str, now: datetime) -> ScheduleRequest | None: ...
    def expire_due(self, now: datetime) -> int: ...
    def holds(self, lo: datetime, hi: datetime, exclude_id: str = "") -> list[tuple[datetime, datetime]]: ...
    def count_pending(self, email: str = "", ip: str = "") -> int: ...
    def has_active(self, email: str, start_utc: datetime) -> bool: ...
    def record_action(self, id: str, **fields) -> None: ...
    def delete_older_than(self, cutoff: datetime) -> int: ...


def _overlaps(r: ScheduleRequest, lo: datetime, hi: datetime) -> bool:
    return r.start_utc < hi and r.end_utc > lo


class MemoryStore:
    def __init__(self):
        self._rows: dict[str, ScheduleRequest] = {}
        self._lock = threading.Lock()

    def create_if_free(self, r):
        with self._lock:
            if any(x.status in HOLDING and _overlaps(x, r.start_utc, r.end_utc) for x in self._rows.values()):
                return False
            self._rows[r.id] = r
            return True

    def get(self, id):
        return self._rows.get(id)

    def get_pending_by_code(self, code):
        return next((x for x in self._rows.values() if x.status == PENDING and x.code.upper() == code.upper()), None)

    def transition(self, id, from_status, to, note, now):
        with self._lock:
            r = self._rows.get(id)
            if not r or r.status not in from_status:
                return None
            self._rows[id] = replace(r, status=to, decided_at=now, decision_note=note)
            return self._rows[id]

    def expire_due(self, now):
        with self._lock:
            due = [x.id for x in self._rows.values() if x.status == PENDING and x.expires_at <= now]
            for i in due:
                self._rows[i] = replace(self._rows[i], status=EXPIRED, decided_at=now, decision_note="expired")
            return len(due)

    def holds(self, lo, hi, exclude_id=""):
        return [(x.start_utc, x.end_utc) for x in self._rows.values() if x.id != exclude_id and x.status in HOLDING and _overlaps(x, lo, hi)]

    def count_pending(self, email="", ip=""):
        return sum(1 for x in self._rows.values() if x.status == PENDING and ((email and x.email.lower() == email.lower()) or (ip and x.client_ip == ip)))

    def delete_older_than(self, cutoff):
        """Delete decided or expired requests created before `cutoff` (visitor emails are personal data)."""
        with self._lock:
            old = [i for i, x in self._rows.items() if x.status != PENDING and x.created_at < cutoff]
            for i in old:
                del self._rows[i]
            return len(old)

    def record_action(self, id, **fields):
        assert set(fields) <= set(ACTION_FIELDS)
        with self._lock:
            self._rows[id] = replace(self._rows[id], **fields)

    def has_active(self, email, start_utc):
        return any(x.status in HOLDING and x.email.lower() == email.lower() and x.start_utc == start_utc for x in self._rows.values())


class PgStore:
    """Postgres store. One short connection per call (low volume); writes that must not race take an advisory lock."""

    def __init__(self, url: str):
        self.url = url

    def _conn(self):
        import psycopg

        return psycopg.connect(self.url, connect_timeout=10)

    def init_schema(self) -> None:
        with self._conn() as c:
            c.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())")
            done = {row[0] for row in c.execute("SELECT name FROM schema_migrations")}
            for f in sorted(MIGRATIONS.glob("*.sql")):
                if f.name not in done:
                    c.execute(f.read_text(encoding="utf-8"))
                    c.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))

    @staticmethod
    def _row(row) -> ScheduleRequest:
        return ScheduleRequest(*row)

    def create_if_free(self, r):
        with self._conn() as c:
            c.execute("SELECT pg_advisory_xact_lock(5001)")
            clash = c.execute("SELECT 1 FROM scheduling_requests WHERE status IN ('PENDING','APPROVED') AND start_utc < %s AND end_utc > %s LIMIT 1", (r.end_utc, r.start_utc)).fetchone()
            if clash:
                return False
            c.execute(
                f"INSERT INTO scheduling_requests ({BASE_COLUMNS}) VALUES ({', '.join(['%s'] * 16)})",
                (r.id, r.code, r.session_id, r.organisation, r.role, r.email, r.start_utc, r.end_utc, r.visitor_tz, r.format, r.status, r.client_ip, r.created_at, r.expires_at, r.decided_at, r.decision_note),
            )
            return True

    def get(self, id):
        with self._conn() as c:
            row = c.execute(f"SELECT {COLUMNS} FROM scheduling_requests WHERE id = %s", (id,)).fetchone()
        return self._row(row) if row else None

    def get_pending_by_code(self, code):
        with self._conn() as c:
            row = c.execute(f"SELECT {COLUMNS} FROM scheduling_requests WHERE status = 'PENDING' AND upper(code) = upper(%s) ORDER BY created_at DESC LIMIT 1", (code,)).fetchone()
        return self._row(row) if row else None

    def transition(self, id, from_status, to, note, now):
        with self._conn() as c:
            row = c.execute(
                f"UPDATE scheduling_requests SET status = %s, decided_at = %s, decision_note = %s WHERE id = %s AND status = ANY(%s) RETURNING {COLUMNS}",
                (to, now, note, id, list(from_status)),
            ).fetchone()
        return self._row(row) if row else None

    def expire_due(self, now):
        with self._conn() as c:
            return c.execute("UPDATE scheduling_requests SET status = 'EXPIRED', decided_at = %s, decision_note = 'expired' WHERE status = 'PENDING' AND expires_at <= %s", (now, now)).rowcount

    def holds(self, lo, hi, exclude_id=""):
        with self._conn() as c:
            rows = c.execute("SELECT start_utc, end_utc FROM scheduling_requests WHERE status IN ('PENDING','APPROVED') AND id <> %s AND start_utc < %s AND end_utc > %s", (exclude_id, hi, lo)).fetchall()
        return [(a, b) for a, b in rows]

    def count_pending(self, email="", ip=""):
        with self._conn() as c:
            return c.execute(
                "SELECT count(*) FROM scheduling_requests WHERE status = 'PENDING' AND ((%s <> '' AND lower(email) = lower(%s)) OR (%s <> '' AND client_ip = %s))",
                (email, email, ip, ip),
            ).fetchone()[0]

    def has_active(self, email, start_utc):
        with self._conn() as c:
            return c.execute("SELECT 1 FROM scheduling_requests WHERE status IN ('PENDING','APPROVED') AND lower(email) = lower(%s) AND start_utc = %s LIMIT 1", (email, start_utc)).fetchone() is not None

    def record_action(self, id, **fields):
        assert set(fields) <= set(ACTION_FIELDS)
        sets = ", ".join(f"{k} = %s" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE scheduling_requests SET {sets} WHERE id = %s", (*fields.values(), id))

    def delete_older_than(self, cutoff):
        with self._conn() as c:
            return c.execute("DELETE FROM scheduling_requests WHERE status <> 'PENDING' AND created_at < %s", (cutoff,)).rowcount
