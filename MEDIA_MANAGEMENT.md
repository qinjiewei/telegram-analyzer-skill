# Telegram 媒体文件下载管理系统

## 功能概述

本系统提供完整的 Telegram 频道媒体文件（图片、视频、文件等）下载和追踪功能：

- **自动扫描**: 从频道消息中自动识别媒体文件
- **状态追踪**: 追踪每个文件的下载状态（待下载、下载中、已完成、失败）
- **批量下载**: 支持批量下载指定数量的文件
- **智能去重**: 避免重复下载已完成的文件
- **统计报告**: 提供详细的下载统计和状态报告

## 数据库结构

### media_files 表

```sql
CREATE TABLE media_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,           -- 频道 ID
    message_id INTEGER NOT NULL,            -- 消息 ID
    file_name TEXT NOT NULL,                -- 文件名
    file_type TEXT,                         -- 文件类型 (photo, video, audio, document)
    file_size INTEGER,                      -- 文件大小（字节）
    download_status TEXT DEFAULT 'pending', -- 下载状态
    local_path TEXT,                        -- 本地存储路径
    error_message TEXT,                     -- 错误信息
    download_date DATETIME,                 -- 下载完成时间
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(channel_id, message_id)          -- 唯一约束，防止重复
);
```

### 下载状态

- **pending**: 待下载
- **downloading**: 下载中
- **completed**: 已完成
- **failed**: 失败

### 文件类型

- **photo**: 图片 (jpg, png, gif, webp 等)
- **video**: 视频 (mp4, avi, mkv, mov 等)
- **audio**: 音频 (mp3, wav, flac 等)
- **document**: 文档 (pdf, zip, doc 等)
- **unknown**: 未知类型

## 使用方法

### 1. 扫描媒体文件

从数据库中扫描指定频道的媒体文件并添加到追踪列表：

```bash
python media_manager.py scan <channel_id>
```

**示例：**
```bash
python media_manager.py scan 2282581511
```

**输出：**
```
扫描频道 2282581511 的媒体文件...
扫描完成，发现 12862 个媒体文件

==========================================================================================
媒体文件统计
==========================================================================================

PHOTO:
  待下载             1520       个

VIDEO:
  待下载             11342      个
```

### 2. 查看统计信息

查看所有频道或指定频道的媒体文件统计：

```bash
# 查看所有频道
python media_manager.py stats

# 查看指定频道
python media_manager.py stats <channel_id>
```

**示例：**
```bash
python media_manager.py stats 2282581511
```

**输出：**
```
==========================================================================================
媒体文件统计
==========================================================================================

PHOTO:
  已完成             120        个
  待下载             1400       个

VIDEO:
  已完成             50         个
  失败              3          个
  待下载             11289      个
```

### 3. 查看待下载列表

查看待下载的文件列表：

```bash
# 查看所有频道
python media_manager.py pending

# 查看指定频道
python media_manager.py pending <channel_id> [limit]
```

**示例：**
```bash
python media_manager.py pending 2282581511 10
```

**输出：**
```
待下载文件列表 (显示前 10 个):
------------------------------------------------------------------------------------------
频道                   消息ID       文件类型       文件名
------------------------------------------------------------------------------------------
只录美女                 12969      video      #甜妹妹6#荷塘小瑶-0530录制.mp4
只录美女                 12968      video      #Selen-S-0528录制.mp4
只录美女                 12967      video      #mimi9420-0528录制.mp4
------------------------------------------------------------------------------------------
总计: 10 个待下载文件
```

### 4. 批量下载文件

下载指定数量的文件：

```bash
python media_manager.py download <channel_id> [limit]
```

**示例：**
```bash
# 下载 10 个文件
python media_manager.py download 2282581511 10

# 下载 5 个文件
python media_manager.py download 2282581511 5
```

**输出：**
```
准备下载 10 个文件...

[video] #mimi9420-0528录制.mp4
  消息 ID: 12967
  状态: 成功

[video] #QWQ4455-0526录制.mp4
  消息 ID: 12966
  状态: 成功

下载完成:
  成功: 2 个
  失败: 0 个
```

### 5. 查看下载的文件

下载的文件存储在 `media_downloads` 目录下：

```bash
ls -lh media_downloads/
```

**目录结构：**
```
media_downloads/
└── 只录美女_2282581511/
    ├── 2282581511_12967_#mimi9420-0528录制.mp4
    ├── 2282581511_12966_#QWQ4455-0526录制.mp4
    └── ...
```

## 数据库查询

### 查询所有频道的媒体文件统计

```sql
SELECT
    c.channel_title,
    m.file_type,
    m.download_status,
    COUNT(*) as count
FROM media_files m
LEFT JOIN channels c ON m.channel_id = c.channel_id
GROUP BY c.channel_title, m.file_type, m.download_status
ORDER BY c.channel_title, m.file_type, m.download_status;
```

### 查询失败的下载

```sql
SELECT
    c.channel_title,
    m.message_id,
    m.file_name,
    m.error_message
FROM media_files m
LEFT JOIN channels c ON m.channel_id = c.channel_id
WHERE m.download_status = 'failed'
ORDER BY m.updated_date DESC;
```

### 查询已下载的文件

```sql
SELECT
    c.channel_title,
    m.message_id,
    m.file_name,
    m.local_path,
    m.download_date
FROM media_files m
LEFT JOIN channels c ON m.channel_id = c.channel_id
WHERE m.download_status = 'completed'
ORDER BY m.download_date DESC;
```

## 注意事项

### 1. tdl 进程冲突

tdl 使用 BoltDB 存储会话信息，同一时间只能有一个进程访问。如果遇到以下错误：

```
Current database is used by another process, please terminate it first
```

需要先终止其他 tdl 进程：

```bash
# Windows
taskkill /F /IM tdl.exe

# 检查进程
tasklist | grep tdl
```

### 2. 下载限制

- 默认每次下载限制 10 个文件，避免过载
- 可通过参数调整：`python media_manager.py download <channel_id> <limit>`
- 建议分批下载，避免一次性下载过多文件

### 3. 代理设置

默认使用 SOCKS5 代理：`socks5://127.0.0.1:10808`

如需修改，编辑 `media_manager.py` 中的代理设置：

```python
manager = MediaManager(proxy="socks5://127.0.0.1:10808")
```

### 4. 文件大小

大文件（如视频）可能需要较长时间下载。默认超时时间为 300 秒（5分钟）。

如需调整，修改 `download_file` 方法中的 `timeout` 参数。

## 故障排除

### 问题：下载失败 - "Unknown error"

**原因：**
- tdl 进程冲突
- 网络连接问题
- 文件已被删除或不可访问

**解决方案：**
1. 检查并终止其他 tdl 进程
2. 检查代理连接
3. 尝试单独下载该文件

### 问题：没有媒体文件被发现

**原因：**
- 频道没有媒体文件
- JSON 导出时未包含媒体信息

**解决方案：**
1. 确认导出时使用了 `--with-content` 参数
2. 确认频道确实包含媒体文件
3. 重新导出频道数据

### 问题：数据库锁定

**原因：**
- 多个进程同时访问数据库
- 之前的进程未正常关闭

**解决方案：**
1. 关闭所有访问数据库的程序
2. 检查并终止 tdl 进程
3. 重启命令行/终端

## 性能优化

### 批量处理

对于大量文件，建议分批下载：

```bash
# 第一批：下载最新的 50 个文件
python media_manager.py download 2282581511 50

# 第二批：下载下一批 50 个文件
python media_manager.py download 2282581511 50
```

### 使用数据库查询

直接使用 SQL 查询可以更快地获取统计信息：

```bash
sqlite3 telegram_messages.db "
SELECT file_type, download_status, COUNT(*)
FROM media_files
WHERE channel_id = 2282581511
GROUP BY file_type, download_status;
"
```

## 集成到现有系统

### 与消息导入系统集成

在导入消息时自动扫描媒体文件：

```python
from telegram_importer import TelegramMessageImporter
from media_manager import MediaManager

# 导入消息
importer = TelegramMessageImporter()
importer.import_from_json('channel_data.json')

# 自动扫描媒体文件
manager = MediaManager()
manager.scan_from_messages(channel_id)
```

### 与总结系统集成

在总结中包含媒体统计：

```python
from smart_summarizer import SmartMessageSummarizer
from media_manager import MediaManager

# 生成总结
summarizer = SmartMessageSummarizer()
summary = summarizer.generate_channel_summary(channel_id)

# 添加媒体统计
manager = MediaManager()
media_stats = manager.get_media_stats(channel_id)
summary['media_statistics'] = media_stats
```

## 文件清单

- **media_manager.py**: 核心媒体管理工具
- **media_tracker.sql**: 数据库表结构定义
- **MEDIA_MANAGEMENT.md**: 本文档
- **telegram_messages.db**: 包含 media_files 表的数据库

## 总结

本系统提供了完整的 Telegram 媒体文件下载和追踪功能：

✅ 自动扫描和识别媒体文件
✅ 状态追踪和下载管理
✅ 批量下载支持
✅ 详细的统计报告
✅ 智能去重和错误处理
✅ 与现有系统无缝集成

使用本系统，你可以高效地管理和下载 Telegram 频道中的所有媒体文件！
