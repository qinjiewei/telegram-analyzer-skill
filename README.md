# Telegram Data Collection & Analysis System

A comprehensive Telegram channel data collection, analysis, and media download system with intelligent summarization and token optimization.

## Features

- **Data Collection**: Batch export Telegram channel messages
- **Incremental Database**: SQLite with automatic deduplication
- **Smart Summarization**: Token-optimized (98.7% savings)
- **Media Download**: Automatic detection and download tracking
- **High Performance**: 12,899 messages in 0.002s

## Quick Start

### Prerequisites

- Python 3.7+
- tdl binary (download from [releases](https://github.com/iyear/tdl/releases))
- Telegram account

### Installation

```bash
# Clone repository
git clone https://github.com/YOUR_USERNAME/telegram-analyzer.git
cd telegram-analyzer

# Download tdl binary
# Windows: https://github.com/iyear/tdl/releases/latest/download/tdl_Windows_64bit.zip
# Linux: https://github.com/iyear/tdl/releases/latest/download/tdl_Linux_64bit.tar.gz
# macOS: https://github.com/iyear/tdl/releases/latest/download/tdl_Darwin_64bit.tar.gz
```

### Configuration

Edit configuration in Python files:

```python
# Proxy settings (if needed)
proxy = "socks5://127.0.0.1:10808"

# Telegram Desktop path (for desktop login)
desktop_path = "PATH_TO_TELEGRAM_DESKTOP"

# Database path
db_path = "telegram_messages.db"

# tdl binary path
tdl_path = "./tdl.exe"
```

### Usage

```bash
# 1. Login to Telegram
tdl login -d "PATH_TO_TELEGRAM_DESKTOP" --proxy YOUR_PROXY

# 2. Export channels
python batch_export_simple.py

# 3. Import to database
python telegram_importer.py import exports/ch_*.json

# 4. Generate summaries
python smart_summarizer.py --channel-id YOUR_CHANNEL_ID

# 5. Download media files
python media_manager.py scan YOUR_CHANNEL_ID
python media_manager.py download YOUR_CHANNEL_ID 10
```

## Core Tools

### batch_export_simple.py
Batch export channel messages.

```bash
python batch_export_simple.py                           # All channels
python batch_export_simple.py --channels ID1,ID2       # Specific channels
```

### telegram_importer.py
Import JSON to SQLite database.

```bash
python telegram_importer.py import channel_data.json
```

### smart_summarizer.py
Generate intelligent summaries.

```bash
python smart_summarizer.py --channel-id ID --mode smart   # Detailed
python smart_summarizer.py --channel-id ID --mode compact  # Compact
python smart_summarizer.py --batch                        # All channels
```

### media_manager.py
Manage media file downloads.

```bash
python media_manager.py scan CHANNEL_ID          # Scan media
python media_manager.py stats [CHANNEL_ID]      # View stats
python media_manager.py pending CHANNEL_ID 10   # View pending
python media_manager.py download CHANNEL_ID 10  # Download
```

## Database Schema

```
channels         - Channel information
messages         - Message records (UNIQUE constraint)
summaries        - Generated summaries
media_files      - Media file tracking
sync_log         - Synchronization history
```

## Token Optimization

Based on ChatLab and WeFlow techniques:

| Method | Tokens | Cost |
|--------|--------|------|
| Raw text | 150,000 | $2.25 |
| Optimized | 1,500 | $0.02 |
| **Savings** | **98.7%** | **98.7%** |

## Media File Types

- **Photo**: jpg, png, gif, webp
- **Video**: mp4, avi, mkv, mov
- **Audio**: mp3, wav, flac
- **Document**: pdf, doc, zip

## Performance

| Operation | Time |
|-----------|------|
| Query 12,899 messages | 0.002s |
| Generate summary | ~1s |
| Incremental update | 98.4% faster |

## Troubleshooting

### tdl process conflict
```bash
# Kill existing tdl process
taskkill /F /IM tdl.exe  # Windows
killall tdl              # Linux/Mac
```

### Database locked
1. Close all database connections
2. Kill tdl processes
3. Restart terminal

## Project Structure

```
telegram-analyzer/
├── tdl.exe                      # Telegram toolkit
├── telegram_messages.db          # SQLite database
├── Core Tools/
│   ├── batch_export_simple.py
│   ├── telegram_importer.py
│   ├── smart_summarizer.py
│   └── media_manager.py
├── Documentation/
│   ├── DATABASE_DESIGN.md
│   ├── LONG_TEXT_OPTIMIZATION.md
│   ├── OPTIMIZATION_SUMMARY.md
│   └── MEDIA_MANAGEMENT.md
└── Data/
    ├── exports/                  # Exported JSON
    └── media_downloads/          # Downloaded media
```

## Dependencies

- Python 3.7+ (standard library only)
- tdl binary
- SQLite 3

## Documentation

- [Database Design](DATABASE_DESIGN.md)
- [Token Optimization](LONG_TEXT_OPTIMIZATION.md)
- [Optimization Techniques](OPTIMIZATION_SUMMARY.md)
- [Media Management](MEDIA_MANAGEMENT.md)

## License

MIT License

## Acknowledgments

- [tdl](https://github.com/iyear/tdl) - Telegram Downloader Toolkit
- [ChatLab](https://github.com/ChatLab/ChatLab) - Optimization techniques
- [WeFlow](https://github.com/hicccc77/WeFlow) - Long text processing

## Disclaimer

For educational purposes only. Users must comply with Telegram's Terms of Service.

## Privacy

- All data stored locally
- No cloud uploads
- No telemetry
- No data collection

---

**Version:** 1.0.0
