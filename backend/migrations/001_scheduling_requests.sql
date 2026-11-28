CREATE TABLE IF NOT EXISTS scheduling_requests (
    id            TEXT PRIMARY KEY,
    code          TEXT NOT NULL,
    session_id    TEXT NOT NULL,
    organisation  TEXT NOT NULL,
    role          TEXT NOT NULL,
    email         TEXT NOT NULL,
    start_utc     TIMESTAMPTZ NOT NULL,
    end_utc       TIMESTAMPTZ NOT NULL,
    visitor_tz    TEXT NOT NULL,
    format        TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'PENDING',
    client_ip     TEXT NOT NULL DEFAULT '',
    created_at    TIMESTAMPTZ NOT NULL,
    expires_at    TIMESTAMPTZ NOT NULL,
    decided_at    TIMESTAMPTZ,
    decision_note TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS scheduling_requests_status_idx ON scheduling_requests (status, start_utc);
CREATE INDEX IF NOT EXISTS scheduling_requests_code_idx ON scheduling_requests (code);
