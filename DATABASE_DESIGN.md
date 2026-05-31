# Telegram 数据库设计与增量更新机制详解

## 📊 数据库结构概览

### 核心表结构

```sql
-- 1. channels 表：存储频道元数据
CREATE TABLE channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,          -- 本地自增ID
    channel_id INTEGER UNIQUE NOT NULL,            -- Telegram频道ID (唯一)
    channel_username TEXT,                         -- 频道用户名 (@username)
    channel_title TEXT,                            -- 频道标题
    channel_type TEXT,                             -- 类型: channel/group/supergroup
    last_message_id INTEGER DEFAULT 0,             -- 最后一条消息ID (增量同步关键)
    last_sync_date DATETIME DEFAULT CURRENT_TIMESTAMP, -- 最后同步时间
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP  -- 首次创建时间
);

-- 2. messages 表：存储实际消息内容
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,          -- 本地消息ID
    message_id INTEGER NOT NULL,                   -- Telegram消息ID
    channel_id INTEGER NOT NULL,                    -- 所属频道ID
    sender_id INTEGER,                             -- 发送者ID
    sender_username TEXT,                          -- 发送者用户名
    sender_first_name TEXT,                        -- 发送者名字
    sender_last_name TEXT,                         -- 发送者姓氏
    message_text TEXT,                             -- 消息文本内容
    message_date DATETIME NOT NULL,                -- 消息发送时间
    edit_date DATETIME,                            -- 编辑时间 (如果有)
    media_type TEXT,                               -- 媒体类型: photo/video/document等
    reply_to_message_id INTEGER,                   -- 回复的消息ID
    forward_from_id INTEGER,                       -- 转发来源ID
    views_count INTEGER,                           -- 查看次数
    forwards_count INTEGER,                         -- 转发次数
    has_media BOOLEAN DEFAULT 0,                   -- 是否包含媒体
    is_service BOOLEAN DEFAULT 0,                  -- 是否为服务消息
    raw_json TEXT,                                 -- 原始JSON数据 (用于调试和恢复)
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP, -- 导入时间
    UNIQUE(message_id, channel_id)                 -- 唯一约束: 同一频道的消息ID唯一
);

-- 3. summaries 表：存储频道总结
CREATE TABLE summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    summary_date DATE NOT NULL,                    -- 总结日期
    message_count INTEGER NOT NULL,                 -- 消息总数
    summary_text TEXT NOT NULL,                     -- 总结文本
    key_topics TEXT,                               -- 关键话题 (JSON格式)
    sentiment TEXT,                                -- 情感分析
    created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(channel_id, summary_date)               -- 同一频道同一天只能有一条总结
);

-- 4. sync_log 表：同步日志
CREATE TABLE sync_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    sync_type TEXT NOT NULL,                        -- 同步类型: full/incremental
    messages_added INTEGER DEFAULT 0,               -- 新增消息数
    messages_updated INTEGER DEFAULT 0,            -- 更新消息数
    errors TEXT,                                   -- 错误信息 (JSON格式)
    sync_date DATETIME DEFAULT CURRENT_TIMESTAMP   -- 同步时间
);
```

## 🔑 关键设计要素

### 1. 唯一约束 (UNIQUE constraint)

```sql
UNIQUE(message_id, channel_id)
```

**这是增量更新的核心！**

- 同一频道内的 `message_id` 必须唯一
- 如果插入重复的 `(message_id, channel_id)` 组合，数据库会报错
- 我们的代码会捕获这个错误并转为更新操作

### 2. 索引优化

```sql
CREATE INDEX idx_messages_channel_id ON messages(channel_id);
CREATE INDEX idx_messages_message_id ON messages(message_id);
CREATE INDEX idx_messages_date ON messages(message_date);
CREATE INDEX idx_messages_sender ON messages(sender_id);
```

**索引策略：**
- `channel_id`: 最常查询的字段 (按频道查询消息)
- `message_id`: 用于快速查找特定消息
- `message_date`: 用于时间范围查询和总结
- `sender_id`: 用于用户活跃度分析

### 3. last_message_id 追踪

```sql
-- channels 表中的关键字段
last_message_id INTEGER DEFAULT 0
```

**作用：**
- 记录每个频道最后一次同步的最大消息ID
- 下次增量同步时，只获取大于这个ID的消息
- 避免重复导出和处理已有消息

## 🔄 增量更新机制详解

### 核心逻辑流程

```python
def import_from_json(json_file, channel_info):
    """
    增量导入的核心函数
    """
    # 1. 读取JSON文件中的所有消息
    messages = parse_json(json_file)

    # 2. 对每条消息进行处理
    for msg in messages:
        message_id = msg['id']
        channel_id = channel_info['id']

        # 3. 检查消息是否已存在
        cursor.execute('''
            SELECT id FROM messages
            WHERE message_id = ? AND channel_id = ?
        ''', (message_id, channel_id))

        exists = cursor.fetchone()

        if exists:
            # 4a. 消息已存在 -> 执行更新
            cursor.execute('''
                UPDATE messages SET
                    message_text = ?,
                    edit_date = ?,
                    raw_json = ?
                WHERE message_id = ? AND channel_id = ?
            ''', (msg['text'], msg['edit_date'],
                  json.dumps(msg), message_id, channel_id))
            stats['messages_updated'] += 1
        else:
            # 4b. 消息不存在 -> 执行插入
            cursor.execute('''
                INSERT INTO messages (
                    message_id, channel_id, sender_id,
                    message_text, message_date, raw_json
                ) VALUES (?, ?, ?, ?, ?, ?)
            ''', (message_id, channel_id, msg['from_id'],
                  msg['text'], msg['date'], json.dumps(msg)))
            stats['messages_added'] += 1

    # 5. 更新频道的 last_message_id
    cursor.execute('''
        UPDATE channels SET last_message_id =
        (SELECT MAX(message_id) FROM messages WHERE channel_id = ?)
        WHERE channel_id = ?
    ''', (channel_id, channel_id))

    return stats
```

### 增量更新的实际运作

#### 场景1：首次导入 (全量同步)

```
时间: 2024-01-01 10:00
频道: "只录美女" (ID: 2282581511)
导出消息ID范围: 1-10,000

数据库状态:
channels.last_message_id = 0
messages 表 = 空

操作: 插入全部10,000条消息
结果: messages_added = 10,000
      channels.last_message_id = 10,000
```

#### 场景2：增量更新 (新增消息)

```
时间: 2024-01-02 10:00 (24小时后)
频道: "只录美女" (ID: 2282581511)
新消息ID范围: 10,001-10,500

数据库状态:
channels.last_message_id = 10,000
messages 表 = 10,000条消息

操作: 插入500条新消息
结果: messages_added = 500
      messages_updated = 0  (没有重复消息)
      channels.last_message_id = 10,500
```

#### 场景3：处理重复消息 (更新操作)

```
时间: 2024-01-03 10:00
频道: "只录美女" (ID: 2282581511)
导出消息ID范围: 9,900-10,600 (包含一些旧消息)

数据库状态:
channels.last_message_id = 10,500
messages 表 = 10,500条消息

操作:
- 消息 9,900-10,000: 已存在 -> 更新 (100条)
- 消息 10,001-10,500: 已存在 -> 跳过 (500条)
- 消息 10,501-10,600: 新消息 -> 插入 (100条)

结果: messages_added = 100      (新增)
      messages_updated = 100    (更新旧消息)
      channels.last_message_id = 10,600
```

## 🛡️ 去重策略

### 1. 数据库层面 (UNIQUE约束)

```sql
-- 如果尝试插入重复数据，数据库会直接拒绝
INSERT INTO messages (message_id, channel_id, ...)
VALUES (12970, 2282581511, ...);
-- 第二次尝试相同ID会失败
```

### 2. 应用层面 (检查-更新逻辑)

```python
# 先检查是否存在
if exists:
    UPDATE messages SET ...
else:
    INSERT INTO messages ...
```

### 3. 数据完整性保证

- **原子性**: 每条消息要么全部插入，要么全部失败
- **一致性**: 通过事务保证数据一致性
- **隔离性**: 并发导入时不会产生冲突
- **持久性**: 一旦提交，数据永久保存

## 📈 性能优化

### 1. 批量插入

```python
# 不好的方式：逐条插入
for msg in messages:
    cursor.execute("INSERT INTO messages ...", msg)

# 好的方式：批量插入
cursor.executemany("INSERT INTO messages ...", messages)
```

### 2. 事务管理

```python
# 开始事务
conn.execute("BEGIN TRANSACTION")

try:
    # 批量操作
    for msg in messages:
        process_message(msg)

    # 提交事务
    conn.commit()
except Exception as e:
    # 回滚事务
    conn.rollback()
```

### 3. 索引优化

```sql
-- 只为常用查询字段创建索引
CREATE INDEX idx_messages_channel_id ON messages(channel_id);
CREATE INDEX idx_messages_date ON messages(message_date);

-- 不常用字段不创建索引，节省空间
```

## 🔍 实际运行示例

### 当前数据库状态

```
频道总数: 2
- "只录美女" (2282581511): 12,889条消息
- "萝莉反差学生" (2422212440): 2,395条消息

总消息数: 38,433条
```

### 增量更新测试

假设我们再次导出"只录美女"频道，新增了100条消息：

```bash
# 1. 导出新数据
tdl chat export -c 2282581511 -o new_export.json

# 2. 导入数据库
python telegram_importer.py import new_export.json 2282581511 "只录美女"

# 预期结果:
# messages_added: 100 (新消息)
# messages_updated: 0 (没有重复)
# channels.last_message_id: 更新为最新的消息ID
```

## 🎯 最佳实践

### 1. 定期同步策略

```python
# 每小时同步一次活跃频道
def sync_active_channels():
    active_channels = get_active_channels()  # 消息数 > 1000
    for channel in active_channels:
        export_and_import(channel.id)

# 每天同步一次不活跃频道
def sync_inactive_channels():
    inactive_channels = get_inactive_channels()  # 消息数 < 1000
    for channel in inactive_channels:
        export_and_import(channel.id)
```

### 2. 错误处理

```python
def safe_import_with_retry(channel_id, max_retries=3):
    for attempt in range(max_retries):
        try:
            return import_channel(channel_id)
        except TelegramRateLimit:
            wait_time = 60 * (attempt + 1)  # 递增等待时间
            time.sleep(wait_time)
        except Exception as e:
            log_error(channel_id, str(e))
            break
```

### 3. 数据验证

```python
def validate_import(channel_id, before_count, after_count):
    expected_new = after_count - before_count
    actual_new = get_message_count(channel_id) - before_count

    if expected_new != actual_new:
        log_warning(f"Count mismatch for channel {channel_id}")
```

## 📊 监控和报告

### 同步日志查询

```sql
-- 查看最近的同步记录
SELECT * FROM sync_log
ORDER BY sync_date DESC
LIMIT 10;

-- 查看某个频道的同步历史
SELECT * FROM sync_log
WHERE channel_id = 2282581511
ORDER BY sync_date DESC;
```

### 增量更新统计

```sql
-- 统计各频道的数据增长
SELECT
    c.channel_title,
    c.channel_id,
    COUNT(m.id) as total_messages,
    c.last_sync_date,
    c.last_message_id
FROM channels c
LEFT JOIN messages m ON c.channel_id = m.channel_id
GROUP BY c.channel_id
ORDER BY total_messages DESC;
```

## 🚀 总结

**增量更新的核心优势：**

1. **高效**: 只处理新增或变化的数据
2. **可靠**: 通过数据库约束保证数据完整性
3. **灵活**: 支持全量和增量同步
4. **可追踪**: 通过日志记录每次同步的详细信息
5. **容错**: 自动处理重复数据和更新操作

**关键设计点：**

1. `UNIQUE(message_id, channel_id)` 约束
2. `channels.last_message_id` 追踪字段
3. 先检查后插入/更新的逻辑
4. 事务保证数据一致性
5. 索引优化查询性能

这个设计确保了即使面对大量数据，也能高效、可靠地进行增量同步！