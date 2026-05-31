#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram 媒体文件管理工具
提供媒体文件扫描、下载、状态追踪等功能
"""

import sqlite3
import os
import subprocess
import sys
import io
from datetime import datetime
from pathlib import Path

# 设置 UTF-8 编码
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

class MediaManager:
    """媒体文件管理器"""

    def __init__(self, db_path="telegram_messages.db",
                 tdl_path="./tdl.exe",
                 proxy="socks5://127.0.0.1:10808"):
        self.db_path = db_path
        self.tdl_path = tdl_path
        self.proxy = proxy

        # 确保媒体表存在
        self.init_tables()

    def init_tables(self):
        """初始化媒体追踪表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 创建媒体文件表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS media_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id INTEGER NOT NULL,
                message_id INTEGER NOT NULL,
                file_name TEXT NOT NULL,
                file_type TEXT,
                file_size INTEGER,
                download_status TEXT DEFAULT 'pending',
                local_path TEXT,
                error_message TEXT,
                download_date DATETIME,
                created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(channel_id, message_id)
            )
        """)

        # 创建索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_media_channel ON media_files(channel_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_media_status ON media_files(download_status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_media_type ON media_files(file_type)")

        conn.commit()
        conn.close()

    def scan_from_messages(self, channel_id):
        """从数据库消息中扫描媒体文件"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 查询包含文件信息的消息
        cursor.execute("""
            SELECT message_id, message_text, raw_json
            FROM messages
            WHERE channel_id = ? AND raw_json IS NOT NULL
            ORDER BY message_id DESC
        """, (channel_id,))

        messages = cursor.fetchall()
        count = 0

        for msg in messages:
            message_id, text, raw_json = msg

            if raw_json:
                import json
                try:
                    data = json.loads(raw_json)
                    file_name = data.get('file')

                    if file_name:
                        # 检查是否已存在
                        cursor.execute("""
                            SELECT id FROM media_files
                            WHERE channel_id = ? AND message_id = ?
                        """, (channel_id, message_id))

                        if not cursor.fetchone():
                            # 检测文件类型
                            file_type = self.detect_file_type(file_name)

                            cursor.execute("""
                                INSERT INTO media_files
                                (channel_id, message_id, file_name, file_type)
                                VALUES (?, ?, ?, ?)
                            """, (channel_id, message_id, file_name, file_type))

                            count += 1

                except:
                    pass

        conn.commit()
        conn.close()

        return count

    def detect_file_type(self, file_name):
        """检测文件类型"""
        ext = os.path.splitext(file_name)[1].lower()

        type_map = {
            # 图片
            '.jpg': 'photo', '.jpeg': 'photo', '.png': 'photo',
            '.gif': 'photo', '.bmp': 'photo', '.webp': 'photo',
            # 视频
            '.mp4': 'video', '.avi': 'video', '.mkv': 'video',
            '.mov': 'video', '.wmv': 'video', '.flv': 'video',
            '.webm': 'video', '.m4v': 'video', '.mpeg': 'video',
            # 音频
            '.mp3': 'audio', '.wav': 'audio', '.flac': 'audio',
            '.m4a': 'audio', '.aac': 'audio', '.ogg': 'audio',
            # 文档
            '.pdf': 'document', '.doc': 'document', '.docx': 'document',
            '.txt': 'document', '.zip': 'document', '.rar': 'document',
            '.7z': 'document', '.apk': 'document'
        }

        return type_map.get(ext, 'unknown')

    def get_media_stats(self, channel_id=None):
        """获取媒体文件统计"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        if channel_id:
            cursor.execute("""
                SELECT
                    file_type,
                    download_status,
                    COUNT(*) as count
                FROM media_files
                WHERE channel_id = ?
                GROUP BY file_type, download_status
                ORDER BY file_type, download_status
            """, (channel_id,))
        else:
            cursor.execute("""
                SELECT
                    m.channel_id,
                    c.channel_title,
                    m.file_type,
                    m.download_status,
                    COUNT(*) as count
                FROM media_files m
                LEFT JOIN channels c ON m.channel_id = c.channel_id
                GROUP BY m.channel_id, c.channel_title, m.file_type, m.download_status
                ORDER BY m.channel_id, m.file_type, m.download_status
            """)

        results = [dict(row) for row in cursor.fetchall()]
        conn.close()

        return results

    def print_media_stats(self, channel_id=None):
        """打印媒体文件统计"""
        stats = self.get_media_stats(channel_id)

        if not stats:
            print("没有媒体文件记录")
            return

        print("\n" + "=" * 90)
        print("媒体文件统计")
        print("=" * 90)

        if channel_id:
            print(f"{'文件类型':<12} {'状态':<15} {'数量':<10}")
            print("-" * 40)

            current_type = None
            for stat in stats:
                if stat['file_type'] != current_type:
                    current_type = stat['file_type']
                    print(f"\n{current_type.upper()}:")

                status_text = {
                    'pending': '待下载',
                    'downloading': '下载中',
                    'completed': '已完成',
                    'failed': '失败'
                }.get(stat['download_status'], stat['download_status'])

                print(f"  {status_text:<15} {stat['count']:<10} 个")
        else:
            current_channel = None

            for stat in stats:
                if current_channel != stat['channel_id']:
                    current_channel = stat['channel_id']
                    print(f"\n频道: {stat['channel_title']} (ID: {stat['channel_id']})")
                    print("-" * 70)

                status_text = {
                    'pending': '待下载',
                    'downloading': '下载中',
                    'completed': '已完成',
                    'failed': '失败'
                }.get(stat['download_status'], stat['download_status'])

                print(f"  {stat['file_type']:<12} {status_text:<15} {stat['count']:<10} 个")

        print("\n" + "=" * 90)

    def get_pending_list(self, channel_id=None, limit=20):
        """获取待下载文件列表"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        query = """
            SELECT
                m.id,
                c.channel_title,
                m.channel_id,
                m.message_id,
                m.file_name,
                m.file_type
            FROM media_files m
            LEFT JOIN channels c ON m.channel_id = c.channel_id
            WHERE m.download_status = 'pending'
        """

        params = []
        if channel_id:
            query += " AND m.channel_id = ?"
            params.append(channel_id)

        query += " ORDER BY m.message_id DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        results = [dict(row) for row in cursor.fetchall()]
        conn.close()

        return results

    def print_pending_list(self, channel_id=None, limit=20):
        """打印待下载文件列表"""
        pending = self.get_pending_list(channel_id, limit)

        if not pending:
            print("没有待下载的文件")
            return

        print(f"\n待下载文件列表 (显示前 {len(pending)} 个):")
        print("-" * 90)
        print(f"{'频道':<20} {'消息ID':<10} {'文件类型':<10} {'文件名'}")
        print("-" * 90)

        for item in pending:
            print(f"{item['channel_title']:<20} {item['message_id']:<10} "
                  f"{item['file_type']:<10} {item['file_name'][:50]}")

        print("-" * 90)
        print(f"总计: {len(pending)} 个待下载文件")

    def download_file(self, channel_id, message_id, output_dir):
        """下载单个文件"""
        # 构建 Telegram 链接
        message_link = f"https://t.me/{channel_id}/{message_id}"

        tdl_abs = os.path.abspath(self.tdl_path)

        cmd = [
            tdl_abs,
            'download',
            '-u', message_link,
            '-d', os.path.abspath(output_dir),
            '--proxy', self.proxy,
            '--limit', '1'
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                timeout=300
            )

            if result.returncode == 0:
                return True, "Success"
            else:
                error = result.stderr[:200] if result.stderr else "Unknown error"
                return False, error

        except subprocess.TimeoutExpired:
            return False, "Timeout"
        except Exception as e:
            return False, str(e)

    def batch_download(self, channel_id, output_base="media_downloads", limit=10):
        """批量下载文件"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 获取待下载文件
        cursor.execute("""
            SELECT id, message_id, file_name, file_type
            FROM media_files
            WHERE channel_id = ? AND download_status = 'pending'
            ORDER BY message_id DESC
            LIMIT ?
        """, (channel_id, limit))

        pending = cursor.fetchall()

        if not pending:
            print("没有待下载的文件")
            return

        print(f"\n准备下载 {len(pending)} 个文件...")

        # 获取频道信息
        cursor.execute("SELECT channel_title FROM channels WHERE channel_id = ?", (channel_id,))
        channel_info = cursor.fetchone()
        channel_name = channel_info[0] if channel_info else f"channel_{channel_id}"

        # 创建下载目录
        output_dir = os.path.join(output_base, f"{channel_name}_{channel_id}")
        os.makedirs(output_dir, exist_ok=True)

        success_count = 0
        failed_count = 0

        for media in pending:
            media_id, message_id, file_name, file_type = media

            print(f"\n[{file_type}] {file_name}")
            print(f"  消息 ID: {message_id}")

            # 更新状态为下载中
            cursor.execute("""
                UPDATE media_files
                SET download_status = 'downloading', updated_date = ?
                WHERE id = ?
            """, (datetime.now(), media_id))

            conn.commit()

            # 下载
            success, message = self.download_file(channel_id, message_id, output_dir)

            if success:
                cursor.execute("""
                    UPDATE media_files
                    SET download_status = 'completed', download_date = ?, updated_date = ?
                    WHERE id = ?
                """, (datetime.now(), datetime.now(), media_id))

                success_count += 1
                print(f"  状态: 成功")

            else:
                cursor.execute("""
                    UPDATE media_files
                    SET download_status = 'failed', error_message = ?, updated_date = ?
                    WHERE id = ?
                """, (message[:500], datetime.now(), media_id))

                failed_count += 1
                print(f"  状态: 失败 - {message[:80]}")

            conn.commit()

        conn.close()

        print(f"\n下载完成:")
        print(f"  成功: {success_count} 个")
        print(f"  失败: {failed_count} 个")


def main():
    """主函数"""

    if len(sys.argv) < 2:
        print("Telegram 媒体文件管理工具")
        print("\n用法:")
        print("  扫描媒体: python media_manager.py scan <channel_id>")
        print("  查看统计: python media_manager.py stats [channel_id]")
        print("  查看待下载: python media_manager.py pending [channel_id] [limit]")
        print("  批量下载: python media_manager.py download <channel_id> [limit]")
        print("\n示例:")
        print("  python media_manager.py scan 2282581511")
        print("  python media_manager.py stats 2282581511")
        print("  python media_manager.py pending 2282581511 10")
        print("  python media_manager.py download 2282581511 5")
        return

    manager = MediaManager()
    command = sys.argv[1]

    if command == 'scan':
        if len(sys.argv) < 3:
            print("请指定频道 ID")
            return

        channel_id = int(sys.argv[2])

        print(f"扫描频道 {channel_id} 的媒体文件...")
        count = manager.scan_from_messages(channel_id)
        print(f"扫描完成，发现 {count} 个媒体文件")

        manager.print_media_stats(channel_id)

    elif command == 'stats':
        channel_id = int(sys.argv[2]) if len(sys.argv) > 2 else None
        manager.print_media_stats(channel_id)

    elif command == 'pending':
        channel_id = int(sys.argv[2]) if len(sys.argv) > 2 else None
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 20
        manager.print_pending_list(channel_id, limit)

    elif command == 'download':
        if len(sys.argv) < 3:
            print("请指定频道 ID")
            return

        channel_id = int(sys.argv[2])
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 10

        manager.batch_download(channel_id, limit=limit)

        manager.print_media_stats(channel_id)

    else:
        print(f"未知命令: {command}")


if __name__ == '__main__':
    main()
