ALTER TABLE scheduling_requests ADD COLUMN IF NOT EXISTS calendar_event_id TEXT NOT NULL DEFAULT '';
ALTER TABLE scheduling_requests ADD COLUMN IF NOT EXISTS emailed_at TIMESTAMPTZ;
ALTER TABLE scheduling_requests ADD COLUMN IF NOT EXISTS actions_error TEXT NOT NULL DEFAULT '';
