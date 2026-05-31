-- Create database and tables for storing Telegram messages incrementally

CREATE TABLE IF NOT EXISTS channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER UNIQUE NOT NULL,
    channel_username TEXT,
    channel_title TEXT,
    channel_type TEXT, -- 'channel', 'supergroup', etc.
    last_message_id INTEGER DEFAULT 0,
    last_sync_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    sender_id INTEGER,
    sender_username TEXT,
    sender_first_name TEXT,
    sender_last_name TEXT,
    message_text TEXT,
    message_date DATETIME NOT NULL,
    edit_date DATETIME,
    media_type TEXT, -- 'photo', 'video', 'document', etc.
    reply_to_message_id INTEGER,
    forward_from_id INTEGER,
    views_count INTEGER,
    forwards_count INTEGER,
    has_media BOOLEAN DEFAULT 0,
    is_service BOOLEAN DEFAULT 0,
    raw_json TEXT,
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(message_id, channel_id)
);

CREATE INDEX IF NOT EXISTS idx_messages_channel_id ON messages(channel_id);
CREATE INDEX IF NOT EXISTS idx_messages_message_id ON messages(message_id);
CREATE INDEX IF NOT EXISTS idx_messages_date ON messages(message_date);
CREATE INDEX IF NOT EXISTS idx_messages_sender ON messages(sender_id);

-- For summarization
CREATE TABLE IF NOT EXISTS summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    summary_date DATE NOT NULL,
    message_count INTEGER NOT NULL,
    summary_text TEXT NOT NULL,
    key_topics TEXT,
    sentiment TEXT,
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(channel_id, summary_date)
);

CREATE INDEX IF NOT EXISTS idx_summaries_channel_date ON summaries(channel_id, summary_date);

-- For incremental sync tracking
CREATE TABLE IF NOT EXISTS sync_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    sync_type TEXT NOT NULL, -- 'full', 'incremental'
    messages_added INTEGER DEFAULT 0,
    messages_updated INTEGER DEFAULT 0,
    errors TEXT,
    sync_date DATETIME DEFAULT CURRENT_TIMESTAMP
);
