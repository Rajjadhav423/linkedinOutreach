CREATE TABLE IF NOT EXISTS outreach_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    linkedin_url TEXT NOT NULL UNIQUE,
    first_name TEXT,
    last_name TEXT,
    company TEXT,
    role TEXT,
    profile_name TEXT,
    headline TEXT,
    current_role TEXT,
    recent_activity TEXT,
    mutual_connections TEXT,
    final_note TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    sheet_row INTEGER,
    sent_timestamp TEXT,
    accepted_timestamp TEXT,
    withdrawn_timestamp TEXT,
    last_checked_timestamp TEXT,
    error TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_outreach_actions_status
ON outreach_actions(status);

CREATE INDEX IF NOT EXISTS idx_outreach_actions_sent_timestamp
ON outreach_actions(sent_timestamp);
