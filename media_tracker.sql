-- Media files tracking table for download status

CREATE TABLE IF NOT EXISTS media_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    file_name TEXT NOT NULL,
    file_type TEXT, -- 'photo', 'video', 'audio', 'document', etc.
    file_size INTEGER, -- 文件大小（字节）
    mime_type TEXT,
    download_status TEXT DEFAULT 'pending', -- 'pending', 'downloading', 'completed', 'failed'
    local_path TEXT, -- 本地存储路径
    download_url TEXT, -- Telegram 下载链接
    error_message TEXT,
    download_date DATETIME,
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(channel_id, message_id, file_name)
);

CREATE INDEX IF NOT EXISTS idx_media_channel ON media_files(channel_id);
CREATE INDEX IF NOT EXISTS idx_media_message ON media_files(message_id);
CREATE INDEX IF NOT EXISTS idx_media_status ON media_files(download_status);
CREATE INDEX IF NOT EXISTS idx_media_type ON media_files(file_type);

-- Download statistics
CREATE TABLE IF NOT EXISTS download_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    stat_date DATE NOT NULL,
    total_files INTEGER DEFAULT 0,
    downloaded_files INTEGER DEFAULT 0,
    failed_files INTEGER DEFAULT 0,
    pending_files INTEGER DEFAULT 0,
    total_size INTEGER DEFAULT 0, -- 总大小（字节）
    downloaded_size INTEGER DEFAULT 0, -- 已下载大小
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(channel_id, stat_date)
);
