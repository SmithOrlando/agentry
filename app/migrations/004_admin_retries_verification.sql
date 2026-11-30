-- Platform admin, email verification, LLM retry queue, and why a chat needs a person.

ALTER TABLE users ADD COLUMN is_platform_admin INTEGER NOT NULL DEFAULT 0;
ALTER TABLE users ADD COLUMN email_verified_at TEXT;
ALTER TABLE users ADD COLUMN verification_sent_at TEXT;
-- Everyone who already has an account counts as verified.
UPDATE users SET email_verified_at = created_at WHERE email_verified_at IS NULL;
-- On an existing install, the oldest owner becomes the platform admin.
UPDATE users SET is_platform_admin = 1
 WHERE id = (SELECT id FROM users WHERE role = 'owner' ORDER BY id LIMIT 1);

-- Platform-wide settings set by the admin. Secrets inside `value` are encrypted by the app.
CREATE TABLE platform_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL DEFAULT '{}',
    updated_at TEXT NOT NULL
);

-- Replies waiting to be retried after the AI model could not be reached.
CREATE TABLE reply_jobs (
    id              INTEGER PRIMARY KEY,
    chat_id         INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    message_id      INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    attempts        INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','running','done','failed','cancelled')),
    last_error      TEXT,
    created_at      TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);
CREATE INDEX idx_reply_jobs_due ON reply_jobs(status, next_attempt_at);
CREATE UNIQUE INDEX idx_reply_jobs_message ON reply_jobs(message_id);

ALTER TABLE chats ADD COLUMN handoff_reason TEXT;

-- The Sales template used to tell customers a teammate would send a quote; now it hands off silently.
UPDATE agents SET instructions = 'You answer product and pricing questions for {business}. Quote only prices found in the sources; if a price is not there, hand the chat to a teammate.'
 WHERE instructions = 'You answer product and pricing questions for {business}. Quote only prices found in the sources; otherwise offer to have a teammate send a quote.';
