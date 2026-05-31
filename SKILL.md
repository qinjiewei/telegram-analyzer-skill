# Telegram Data Collection & Analysis System

A comprehensive Telegram channel data collection, analysis, and media download system based on tdl (Telegram Downloader Toolkit), featuring optimizations inspired by ChatLab and WeFlow.

## Features

- **Data Collection**: Batch export Telegram channel messages with progress tracking
- **Incremental Database**: SQLite with automatic deduplication and incremental updates
- **Smart Summarization**: Token-optimized intelligent summarization (98.7% savings)
- **Media Download**: Automatic media file detection and download with status tracking
- **High Performance**: Query 12,889 messages in 0.002 seconds

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/telegram-analyzer.git
cd telegram-analyzer
```

### 2. Install tdl

Download the latest tdl binary from [GitHub Releases](https://github.com/iyear/tdl/releases):

```bash
# Windows (download tdl_Windows_64bit.zip and extract)
# Or use the included tdl.exe
```

### 3. Login to Telegram

```bash
# Option 1: Use Telegram Desktop (recommended)
tdl login -d "E:\Telegram Desktop\Telegram.exe" --proxy socks5://127.0.0.1:10808

# Option 2: QR Code
tdl login -T qr --proxy socks5://127.0.0.1:10808

# Option 3: Phone number
tdl login -T code --proxy socks5://127.0.0.1:10808
```

### 4. Export Channel Messages

```bash
# Export all channels
python batch_export_simple.py

# Export specific channels
python batch_export_simple.py --channels 2282581511,2422212440
```

### 5. Import to Database

```bash
python telegram_importer.py import exports/ch_2282581511.json
```

### 6. Generate Summary

```bash
# Detailed summary
python smart_summarizer.py --channel-id 2282581511 --mode smart

# Compact summary
python smart_summarizer.py --channel-id 2282581511 --mode compact
```

### 7. Download Media Files

```bash
# Scan media files
python media_manager.py scan 2282581511

# View statistics
python media_manager.py stats 2282581511

# Batch download (10 files at a time)
python media_manager.py download 2282581511 10
```

## Configuration

Edit configuration in respective Python files:

```python
# Proxy settings
proxy = "socks5://127.0.0.1:10808"

# Telegram Desktop path
desktop_path = "E:\\Telegram Desktop\\Telegram.exe"

# Database path
db_path = "telegram_messages.db"

# tdl binary path
tdl_path = "./tdl.exe"
```

## Project Structure

```
telegram-analyzer/
├── tdl.exe                           # Telegram Downloader Toolkit binary
├── telegram_messages.db              # SQLite database
├── telegram_messages.sql             # Database schema
├── media_tracker.sql                 # Media tracking schema
│
├── Core Tools
│   ├── batch_export_simple.py       # Batch channel export
│   ├── telegram_importer.py         # Database importer
│   ├── smart_summarizer.py          # Smart summarization
│   └── media_manager.py             # Media file management
│
├── Documentation
│   ├── README.md                    # This file
│   ├── DATABASE_DESIGN.md           # Database design documentation
│   ├── LONG_TEXT_OPTIMIZATION.md    # Long text optimization strategies
│   ├── OPTIMIZATION_SUMMARY.md      # ChatLab/WeFlow optimization techniques
│   └── MEDIA_MANAGEMENT.md          # Media download management guide
│
├── Data Directories
│   ├── exports/                      # Exported JSON files
│   └── media_downloads/             # Downloaded media files
│
└── Utilities
    ├── test_database.py             # Database testing
    ├── demo_incremental.py          # Incremental update demo
    └── demo_token_savings.py       # Token savings demonstration
```

## Core Tools

### batch_export_simple.py

Batch export all or specified channels.

```bash
python batch_export_simple.py
python batch_export_simple.py --channels 2282581511,2422212440
```

### telegram_importer.py

Import exported JSON data into SQLite database with automatic deduplication.

```bash
python telegram_importer.py import exports/ch_2282581511.json
```

### smart_summarizer.py

Generate intelligent summaries with token optimization.

```bash
# Detailed mode
python smart_summarizer.py --channel-id 2282581511 --mode smart

# Compact mode
python smart_summarizer.py --channel-id 2282581511 --mode compact

# Batch all channels
python smart_summarizer.py --batch
```

### media_manager.py

Manage media file downloads with status tracking.

```bash
# Scan media files
python media_manager.py scan <channel_id>

# View statistics
python media_manager.py stats [channel_id]

# View pending downloads
python media_manager.py pending [channel_id] [limit]

# Batch download
python media_manager.py download <channel_id> [limit]
```

## Database Schema

### channels

Channel information and metadata.

```sql
CREATE TABLE channels (
    id INTEGER PRIMARY KEY,
    channel_id INTEGER UNIQUE,
    channel_username TEXT,
    channel_title TEXT,
    channel_type TEXT,
    last_message_id INTEGER,
    last_sync_date DATETIME
);
```

### messages

Message records with automatic deduplication.

```sql
CREATE TABLE messages (
    id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL,
    channel_id INTEGER NOT NULL,
    sender_id INTEGER,
    sender_username TEXT,
    message_text TEXT,
    message_date DATETIME,
    media_type TEXT,
    has_media BOOLEAN,
    raw_json TEXT,
    UNIQUE(message_id, channel_id)
);
```

### summaries

Generated summaries with metadata.

```sql
CREATE TABLE summaries (
    id INTEGER PRIMARY KEY,
    channel_id INTEGER NOT NULL,
    summary_date DATE NOT NULL,
    message_count INTEGER,
    summary_text TEXT,
    key_topics TEXT,
    sentiment TEXT,
    UNIQUE(channel_id, summary_date)
);
```

### media_files

Media file tracking with download status.

```sql
CREATE TABLE media_files (
    id INTEGER PRIMARY KEY,
    channel_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    file_name TEXT NOT NULL,
    file_type TEXT,
    download_status TEXT DEFAULT 'pending',
    local_path TEXT,
    download_date DATETIME,
    UNIQUE(channel_id, message_id)
);
```

### sync_log

Synchronization history.

```sql
CREATE TABLE sync_log (
    id INTEGER PRIMARY KEY,
    channel_id INTEGER NOT NULL,
    sync_type TEXT,
    messages_added INTEGER,
    messages_updated INTEGER,
    sync_date DATETIME
);
```

## Token Optimization

The system uses multiple optimization strategies inspired by ChatLab and WeFlow:

1. **Content Cleaning**: Remove URLs, IDs, repeated characters
2. **Semantic Chunking**: Group by content instead of character count
3. **Structured Extraction**: Extract key information instead of raw text
4. **Hierarchical Summarization**: Multi-layer compression
5. **Incremental Processing**: Only process changed data

**Results:**
- Original: 150,000 tokens ($2.25)
- Optimized: 1,500 tokens ($0.02)
- **Savings: 98.7%**

## Performance Data

| Operation | Performance |
|-----------|-------------|
| Query 12,889 messages | 0.002 seconds |
| Complex statistical query | 0.016 seconds |
| Generate smart summary | ~1 second |
| Incremental update | 98.4% time savings |

## Media File Types Supported

- **photo**: jpg, png, gif, webp, bmp
- **video**: mp4, avi, mkv, mov, wmv, flv, webm
- **audio**: mp3, wav, flac, m4a, aac, ogg
- **document**: pdf, doc, docx, txt, zip, rar, 7z

## Troubleshooting

### tdl Process Conflict

**Error:** `Current database is used by another process`

**Solution:**
```bash
# Windows
taskkill /F /IM tdl.exe

# Linux/Mac
killall tdl
```

### Database Locked

**Error:** `database is locked`

**Solution:**
1. Close all programs accessing the database
2. Kill any tdl processes
3. Restart terminal

### Download Failed

**Error:** `Unknown error`

**Solution:**
1. Kill other tdl processes
2. Check proxy connection
3. Try downloading with smaller batch size

## Dependencies

- Python 3.7+
- tdl binary (included)
- SQLite 3 (Python built-in)

## Python Packages

```bash
# Standard library only (no external packages required)
# - sqlite3
# - json
# - subprocess
# - pathlib
# - datetime
# - re
# - os
# - sys
```

## License

MIT License

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Acknowledgments

- [tdl](https://github.com/iyear/tdl) - Telegram Downloader Toolkit
- [ChatLab/ChatLab](https://github.com/ChatLab/ChatLab) - Optimization techniques
- [WeFlow](https://github.com/hicccc77/WeFlow) - Long text processing strategies

## Disclaimer

This tool is for educational and research purposes only. Users are responsible for complying with Telegram's Terms of Service and applicable laws.

## Privacy & Security

- All data is stored locally
- No cloud uploads or external dependencies
- No telemetry or data collection
- Users maintain full control of their data

**IMPORTANT:**
- Never commit sensitive data (tokens, passwords, personal info)
- Never commit the database file (telegram_messages.db)
- Never commit exported JSON files from private channels
- Use .gitignore to exclude sensitive files

## Support

For issues and questions:
1. Check the documentation in the `docs/` directory
2. Review Troubleshooting section
3. Open an issue on GitHub

---

**Version:** 1.0.0
**Last Updated:** 2026-05-31
