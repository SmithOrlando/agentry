-- Interface language per person, and inbox notes / "Needs you" reasons stored as translatable messages.

-- Each person picks their own language (Settings › General). Agents' replies to customers are unaffected.
ALTER TABLE users ADD COLUMN language TEXT NOT NULL DEFAULT 'en'
    CHECK (language IN ('en','fr','zh','ru','ro'));

-- {"key": "<English template>", "params": {...}} for system notes. `text` keeps the English rendering,
-- so older clients and exports still read fine.
ALTER TABLE messages ADD COLUMN i18n TEXT;
-- Same for why a chat needs a person (chats.handoff_reason keeps the English text).
ALTER TABLE chats ADD COLUMN handoff_i18n TEXT;
