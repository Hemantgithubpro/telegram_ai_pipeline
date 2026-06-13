-- messages table
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_channel_id INTEGER NOT NULL,
    telegram_message_id INTEGER NOT NULL,
    message_text TEXT NOT NULL,
    received_at TEXT NOT NULL,  -- ISO8601 UTC, e.g. '2026-06-13T15:23:44+00:00'
    processed INTEGER NOT NULL DEFAULT 0,
    -- processed: 0 = new, 1 = done (or in‑progress), -1 = permanent failure
    UNIQUE(telegram_channel_id, telegram_message_id)
);

-- analysis table
CREATE TABLE IF NOT EXISTS analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL,
    ai_output_json TEXT NOT NULL,
    sent_to_telegram INTEGER NOT NULL DEFAULT 0,
    -- sent_to_telegram: 0 = not sent, 1 = sent, -1 = failed (no more retries)
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY(message_id) REFERENCES messages(id)
);
