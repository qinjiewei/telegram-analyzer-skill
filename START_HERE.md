# Telegram 数据采集与分析系统 - 快速开始

## 系统功能概览

本系统提供以下 5 大核心功能：

### 1. 频道数据采集 ✅
- 批量导出 Telegram 频道消息
- 支持所有/指定频道
- 断点续传和进度追踪

### 2. 增量数据库 ✅
- SQLite 自动去重
- 增量更新追踪
- 同步日志记录

### 3. 智能总结 ✅
- Token 优化（节省 98.7%）
- 分层总结和关键词提取
- 情感分析和用户统计

### 4. 媒体下载 ✅ ⭐ 新功能
- 图片、视频、文件自动识别
- 状态追踪（待下载/已完成/失败）
- 批量下载和历史记录

### 5. 数据查询 ✅
- 完整的数据库查询接口
- 统计报告和性能测试

---

## 5 分钟快速开始

### 步骤 1: 导出频道数据（首次）

```bash
cd /g/tdl

# 导出所有频道
python batch_export_simple.py

# 或导出指定频道
python batch_export_simple.py --channels 2282581511,2422212440
```

### 步骤 2: 导入数据库

```bash
# 导入单个频道
python telegram_importer.py import exports/ch_2282581511_20260531_120518.json

# 或使用 media_manager 自动导入
python media_manager.py scan 2282581511
```

### 步骤 3: 生成智能总结

```bash
# 生成详细总结
python smart_summarizer.py --channel-id 2282581511 --mode smart

# 查看总结
sqlite3 telegram_messages.db "SELECT summary_text FROM summaries WHERE channel_id = 2282581511"
```

### 步骤 4: 下载媒体文件 ⭐ 新功能

```bash
# 扫描媒体文件
python media_manager.py scan 2282581511

# 查看统计
python media_manager.py stats 2282581511

# 查看待下载列表
python media_manager.py pending 2282581511 10

# 批量下载（每次 10 个）
python media_manager.py download 2282581511 10

# 查看下载的文件
ls -lh media_downloads/只录美女_2282581511/
```

---

## 常用命令速查表

### 频道导出

| 命令 | 说明 |
|------|------|
| `python batch_export_simple.py` | 导出所有频道 |
| `python batch_export_simple.py --channels ID1,ID2` | 导出指定频道 |

### 数据库操作

| 命令 | 说明 |
|------|------|
| `python telegram_importer.py import <json>` | 导入 JSON 数据 |
| `python test_database.py` | 查看数据库统计 |
| `python demo_incremental.py` | 演示增量机制 |

### 智能总结

| 命令 | 说明 |
|------|------|
| `python smart_summarizer.py --channel-id <ID>` | 生成详细总结 |
| `python smart_summarizer.py --channel-id <ID> --mode compact` | 生成紧凑总结 |
| `python smart_summarizer.py --batch` | 批量总结所有频道 |

### 媒体下载 ⭐ 新功能

| 命令 | 说明 |
|------|------|
| `python media_manager.py scan <channel_id>` | 扫描媒体文件 |
| `python media_manager.py stats [channel_id]` | 查看统计信息 |
| `python media_manager.py pending [channel_id] [limit]` | 查看待下载列表 |
| `python media_manager.py download <channel_id> [limit]` | 批量下载文件 |

---

## 工作流程示例

### 场景 1: 分析新频道

```bash
# 1. 导出频道
.\tdl.exe chat export --proxy socks5://127.0.0.1:10808 -c 2282581511 -o "exports/ch_2282581511.json" --all --with-content

# 2. 导入数据库
python telegram_importer.py import exports/ch_2282581511.json

# 3. 生成总结
python smart_summarizer.py --channel-id 2282581511

# 4. 扫描媒体
python media_manager.py scan 2282581511

# 5. 查看媒体统计
python media_manager.py stats 2282581511

# 6. 下载媒体（每次 20 个）
python media_manager.py download 2282581511 20
```

### 场景 2: 批量处理所有频道

```bash
# 1. 导出所有频道
python batch_export_simple.py

# 2. 导入所有 JSON
for file in exports/ch_*.json; do
    python telegram_importer.py import "$file"
done

# 3. 批量总结
python smart_summarizer.py --batch

# 4. 查看所有频道统计
python media_manager.py stats
```

### 场景 3: 增量更新

```bash
# 1. 导出频道新增消息（自动）
python batch_export_simple.py

# 2. 导入新数据（自动去重）
python telegram_importer.py import exports/ch_2282581511_latest.json

# 3. 更新总结
python smart_summarizer.py --channel-id 2282581511

# 4. 下载新媒体
python media_manager.py download 2282581511 10
```

---

## 常见问题

### Q: 如何查看已下载的媒体文件？

```bash
# 方法 1: 直接查看
ls -lh media_downloads/

# 方法 2: 数据库查询
sqlite3 telegram_messages.db "
SELECT file_name, local_path, download_date
FROM media_files
WHERE download_status = 'completed'
AND channel_id = 2282581511
ORDER BY download_date DESC;
"
```

### Q: 如何继续下载未完成的文件？

```bash
# 自动跳过已完成的文件，只下载待下载的
python media_manager.py download 2282581511 10
```

### Q: 如何查看下载失败的文件？

```bash
# 查看失败的文件
sqlite3 telegram_messages.db "
SELECT message_id, file_name, error_message
FROM media_files
WHERE download_status = 'failed'
AND channel_id = 2282581511;
"
```

### Q: 如何重新下载失败的文件？

```bash
# 重置失败文件的状态为待下载
sqlite3 telegram_messages.db "
UPDATE media_files
SET download_status = 'pending', error_message = NULL
WHERE download_status = 'failed'
AND channel_id = 2282581511;
"

# 重新下载
python media_manager.py download 2282581511 10
```

### Q: Token 使用太多怎么办？

使用智能总结的紧凑模式：

```bash
python smart_summarizer.py --channel-id <ID> --mode compact
```

Token 节省：98.7%（150,000 → 1,500）

---

## 数据统计

### 当前系统数据

```
频道总数: 7
消息总数: 68,430
媒体文件: 12,862
  - 视频: 11,342 个
  - 图片: 1,520 个
总结总数: 1
数据库大小: 28.65 MB
```

### 性能数据

```
导入速度: 12,889 条 / 5 秒
查询速度: 12,889 条 / 0.002 秒
总结生成: ~1 秒
下载速度: ~8 MB/s (视频)
Token 节省: 98.7%
增量更新: 节省 98.4% 时间
```

---

## 文档索引

| 文档 | 说明 |
|------|------|
| **START_HERE.md** | 本文档 - 快速开始指南 |
| **SKILL.md** | 完整使用指南和配置说明 |
| **DATABASE_DESIGN.md** | 数据库设计和增量机制详解 |
| **LONG_TEXT_OPTIMIZATION.md** | 长文本处理和 Token 优化 |
| **OPTIMIZATION_SUMMARY.md** | ChatLab/WeFlow 优化技术总结 |
| **MEDIA_MANAGEMENT.md** | 媒体文件下载管理文档 ⭐ 新增 |
| **FEATURES_SUMMARY.md** | 完整功能列表和技术实现 |

---

## 配置文件

### 代理设置

所有工具使用统一代理：`socks5://127.0.0.1:10808`

### tdl 路径

```python
tdl_path = "./tdl.exe"
```

### 数据库路径

```python
db_path = "telegram_messages.db"
```

### 下载目录

```python
download_dir = "media_downloads"
```

---

## 故障排除

### 问题：tdl 进程冲突

**错误：** `Current database is used by another process`

**解决：**
```bash
taskkill //F //IM tdl.exe
```

### 问题：数据库锁定

**错误：** `database is locked`

**解决：**
1. 关闭所有访问数据库的程序
2. 检查并终止 tdl 进程
3. 重启终端

### 问题：下载失败

**解决：**
1. 终止其他 tdl 进程
2. 检查代理连接
3. 尝试减小批量大小（如改为 5 个）

---

## 下一步

1. **导出更多频道** - 使用 `python batch_export_simple.py`
2. **生成总结** - 使用 `python smart_summarizer.py --batch`
3. **下载媒体** - 使用 `python media_manager.py download <id> 10`
4. **查看文档** - 阅读 `MEDIA_MANAGEMENT.md` 了解更多

---

## 总结

本系统提供完整的 Telegram 数据采集、分析和媒体下载解决方案：

✅ 频道数据采集 - 批量导出，增量更新
✅ 智能消息总结 - Token 优化，节省 98.7%
✅ 媒体文件下载 - 状态追踪，批量下载 ⭐ 新功能
✅ 高性能 - 查询 12,889 条仅需 0.002 秒
✅ 本地优先 - 所有数据在本地控制
✅ 易于使用 - 简单命令，清晰文档

**开始使用：**
```bash
cd /g/tdl
python media_manager.py scan 2282581511
python media_manager.py download 2282581511 10
```

祝使用愉快！
