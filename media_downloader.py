#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram 媒体文件下载管理器
追踪和下载 Telegram 频道中的图片、视频、文件等媒体内容
"""

import sqlite3
import json
import os
import subprocess
import re
import shutil
from datetime import datetime, date
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
from urllib.parse import quote

class MediaDownloader:
    """媒体文件下载管理器"""

    def __init__(self, db_path="telegram_messages.db", tdl_path="./tdl.exe",
                 proxy="socks5://127.0.0.1:10808", download_dir="downloads"):
        self.db_path = db_path
        self.tdl_path = tdl_path
        self.proxy = proxy
        self.download_dir = download_dir

        # 初始化数据库
        self.init_database()

    def init_database(self):
        """初始化媒体追踪表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # 读取 SQL 文件并执行
        sql_file = os.path.join(os.path.dirname(__file__), "media_tracker.sql")
        if os.path.exists(sql_file):
            with open(sql_file, 'r', encoding='utf-8') as f:
                sql = f.read()
                cursor.executescript(sql)

        conn.commit()
        conn.close()

    def scan_media_from_json(self, json_file: str, channel_id: int) -> int:
        """从 JSON 文件扫描媒体文件信息"""

        print(f"扫描媒体文件: {json_file}")

        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        messages = data.get('messages', [])
        media_count = 0

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for msg in messages:
            # 检查是否有文件
            file_name = msg.get('file')
            if not file_name:
                continue

            # 检查是否已有此文件记录
            cursor.execute("""
                SELECT id FROM media_files
                WHERE channel_id = ? AND message_id = ? AND file_name = ?
            """, (channel_id, msg['id'], file_name))

            if cursor.fetchone():
                continue  # 已存在，跳过

            # 确定文件类型
            file_type = self.detect_file_type(file_name)

            # 插入记录
            cursor.execute("""
                INSERT INTO media_files
                (channel_id, message_id, file_name, file_type, download_status)
                VALUES (?, ?, ?, ?, 'pending')
            """, (channel_id, msg['id'], file_name, file_type))

            media_count += 1

        conn.commit()
        conn.close()

        print(f"发现 {media_count} 个新媒体文件")
        return media_count

    def detect_file_type(self, file_name: str) -> str:
        """检测文件类型"""

        ext = os.path.splitext(file_name)[1].lower()

        type_map = {
            # 图片
            '.jpg': 'photo', '.jpeg': 'photo', '.png': 'photo',
            '.gif': 'photo', '.bmp': 'photo', '.webp': 'photo',

            # 视频
            '.mp4': 'video', '.avi': 'video', '.mkv': 'video',
            '.mov': 'video', '.wmv': 'video', '.flv': 'video',
            '.webm': 'video', '.m4v': 'video',

            # 音频
            '.mp3': 'audio', '.wav': 'audio', '.flac': 'audio',
            '.m4a': 'audio', '.aac': 'audio', '.ogg': 'audio',

            # 文档
            '.pdf': 'document', '.doc': 'document', '.docx': 'document',
            '.txt': 'document', '.zip': 'document', '.rar': 'document',
            '.7z': 'document', '.apk': 'document'
        }

        return type_map.get(ext, 'unknown')

    def get_pending_downloads(self, channel_id: Optional[int] = None,
                              file_type: Optional[str] = None,
                              limit: int = 100) -> List[Dict]:
        """获取待下载的媒体文件列表"""

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        query = """
            SELECT * FROM media_files
            WHERE download_status = 'pending'
        """
        params = []

        if channel_id:
            query += " AND channel_id = ?"
            params.append(channel_id)

        if file_type:
            query += " AND file_type = ?"
            params.append(file_type)

        query += " ORDER BY message_id DESC LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        results = [dict(row) for row in cursor.fetchall()]

        conn.close()
        return results

    def download_file_tdl(self, channel_id: int, message_id: int,
                         file_name: str, output_dir: str) -> Tuple[bool, str]:
        """使用 tdl 下载单个文件"""

        # 构建 Telegram 消息链接
        # 格式: https://t.me/c/{channel_id}/{message_id}
        # 注意: 频道链接格式可能是 https://t.me/{channel_username}/{message_id}

        # 使用 tdl download 命令
        # 首先需要获取频道的 username 或直接使用 channel_id

        # 方法1: 使用消息链接
        # tdl download -u "https://t.me/{channel_id}/{message_id}" -d {output_dir}

        # 方法2: 使用 JSON 文件（推荐，因为已有完整信息）
        # 但需要重新导出或使用已有 JSON

        # 让我们使用 URL 方式
        # 对于频道，链接格式为: https://t.me/{channel_id}/{message_id}
        # 但如果频道有 username，应该用 username

        # 先查询频道信息
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT channel_username FROM channels WHERE channel_id = ?", (channel_id,))
        channel_info = cursor.fetchone()
        conn.close()

        if channel_info and channel_info['channel_username']:
            # 使用 username
            message_link = f"https://t.me/{channel_info['channel_username']}/{message_id}"
        else:
            # 使用 channel_id (频道可能需要加上 -100 前缀)
            adjusted_id = channel_id if channel_id < 0 else -1000000000 + channel_id
            message_link = f"https://t.me/c/{abs(adjusted_id)}/{message_id}"

        try:
            # 构建 tdl 命令
            tdl_abs = os.path.abspath(self.tdl_path)

            cmd = [
                tdl_abs,
                'download',
                '-u', message_link,
                '-d', os.path.abspath(output_dir),
                '--proxy', self.proxy,
                '--limit', '1'
            ]

            # 执行下载
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                timeout=300  # 5分钟超时
            )

            if result.returncode == 0:
                # 检查文件是否下载成功
                downloaded_files = list(Path(output_dir).rglob('*'))
                if downloaded_files:
                    return True, str(downloaded_files[0])
                else:
                    return False, "No files found after download"
            else:
                return False, result.stderr or "Download failed"

        except subprocess.TimeoutExpired:
            return False, "Download timeout"
        except Exception as e:
            return False, str(e)

    def download_by_json(self, json_file: str, channel_id: int,
                        output_dir: str = None, file_types: List[str] = None) -> Dict[str, int]:
        """使用 JSON 文件批量下载媒体"""

        if output_dir is None:
            output_dir = os.path.join(self.download_dir, f"channel_{channel_id}")

        os.makedirs(output_dir, exist_ok=True)

        # 首先扫描媒体文件
        self.scan_media_from_json(json_file, channel_id)

        # 获取待下载文件
        pending_files = self.get_pending_downloads(channel_id, file_type=file_types[0] if file_types else None)

        stats = {
            'total': len(pending_files),
            'success': 0,
            'failed': 0,
            'skipped': 0
        }

        if not pending_files:
            print("没有待下载的文件")
            return stats

        print(f"准备下载 {stats['total']} 个文件...")

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        for media in pending_files:
            print(f"下载: {media['file_name']}")

            # 更新状态为下载中
            cursor.execute("""
                UPDATE media_files
                SET download_status = 'downloading', updated_date = ?
                WHERE id = ?
            """, (datetime.now(), media['id']))

            conn.commit()

            # 使用 tdl 下载
            # 注意: tdl download -f 可以直接使用 JSON 文件
            try:
                tdl_abs = os.path.abspath(self.tdl_path)

                cmd = [
                    tdl_abs,
                    'download',
                    '-f', os.path.abspath(json_file),
                    '-d', os.path.abspath(output_dir),
                    '--proxy', self.proxy,
                    '--skip-same'  # 跳过同名同大小文件
                ]

                # 如果指定了文件类型，添加过滤
                if file_types:
                    ext_str = ','.join(file_types)
                    cmd.extend(['-i', ext_str])

                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='ignore',
                    timeout=600  # 10分钟超时
                )

                if result.returncode == 0:
                    # 下载成功，更新状态
                    # 查找下载的文件
                    downloaded_path = self.find_downloaded_file(output_dir, media['file_name'])

                    cursor.execute("""
                        UPDATE media_files
                        SET download_status = 'completed',
                            local_path = ?,
                            download_date = ?,
                            updated_date = ?
                        WHERE id = ?
                    """, (downloaded_path, datetime.now(), datetime.now(), media['id']))

                    stats['success'] += 1
                    print(f"  成功: {media['file_name']}")

                else:
                    # 下载失败
                    error_msg = result.stderr[:500] if result.stderr else "Unknown error"
                    cursor.execute("""
                        UPDATE media_files
                        SET download_status = 'failed',
                            error_message = ?,
                            updated_date = ?
                        WHERE id = ?
                    """, (error_msg, datetime.now(), media['id']))

                    stats['failed'] += 1
                    print(f"  失败: {media['file_name']} - {error_msg[:100]}")

                conn.commit()

            except Exception as e:
                error_msg = str(e)
                cursor.execute("""
                    UPDATE media_files
                    SET download_status = 'failed',
                        error_message = ?,
                        updated_date = ?
                    WHERE id = ?
                """, (error_msg, datetime.now(), media['id']))

                conn.commit()
                stats['failed'] += 1
                print(f"  错误: {media['file_name']} - {error_msg}")

        conn.close()

        # 更新统计
        self.update_download_stats(channel_id)

        return stats

    def find_downloaded_file(self, download_dir: str, file_name: str) -> Optional[str]:
        """在下载目录中查找文件"""

        # tdl 默认使用模板命名: {channel_id}_{message_id}_{filename}
        # 所以我们搜索包含 message_id 的文件

        download_path = Path(download_dir)

        # 搜索所有文件
        for file in download_path.rglob('*'):
            if file.is_file():
                # 检查文件名是否匹配
                if file.name in file_name or file_name in file.name:
                    return str(file)

        return None

    def update_download_stats(self, channel_id: int):
        """更新下载统计"""

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        today = date.today()

        # 统计各状态文件数量
        cursor.execute("""
            SELECT
                file_type,
                download_status,
                COUNT(*) as count,
                SUM(file_size) as total_size
            FROM media_files
            WHERE channel_id = ?
            GROUP BY file_type, download_status
        """, (channel_id,))

        stats = cursor.fetchall()

        # 更新或插入统计记录
        for stat in stats:
            file_type, status, count, total_size = stat

            if status == 'completed':
                cursor.execute("""
                    INSERT OR REPLACE INTO download_stats
                    (channel_id, stat_date, downloaded_files, downloaded_size)
                    VALUES (?, ?, ?, COALESCE((SELECT downloaded_files FROM download_stats WHERE channel_id = ? AND stat_date = ?), 0) + ?)
                """, (channel_id, today, count, channel_id, today, count))
            elif status == 'failed':
                cursor.execute("""
                    INSERT OR REPLACE INTO download_stats
                    (channel_id, stat_date, failed_files)
                    VALUES (?, ?, COALESCE((SELECT failed_files FROM download_stats WHERE channel_id = ? AND stat_date = ?), 0) + ?)
                """, (channel_id, today, channel_id, today, count))
            elif status == 'pending':
                cursor.execute("""
                    INSERT OR REPLACE INTO download_stats
                    (channel_id, stat_date, pending_files)
                    VALUES (?, ?, COALESCE((SELECT pending_files FROM download_stats WHERE channel_id = ? AND stat_date = ?), 0) + ?)
                """, (channel_id, today, channel_id, today, count))

        conn.commit()
        conn.close()

    def get_download_summary(self, channel_id: Optional[int] = None) -> List[Dict]:
        """获取下载摘要"""

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        query = """
            SELECT
                c.channel_title,
                m.channel_id,
                m.file_type,
                m.download_status,
                COUNT(*) as count,
                COALESCE(SUM(m.file_size), 0) as total_size
            FROM media_files m
            LEFT JOIN channels c ON m.channel_id = c.channel_id
            WHERE 1=1
        """

        params = []
        if channel_id:
            query += " AND m.channel_id = ?"
            params.append(channel_id)

        query += " GROUP BY m.channel_id, m.file_type, m.download_status"
        query += " ORDER BY m.channel_id, m.file_type, m.download_status"

        cursor.execute(query, params)
        results = [dict(row) for row in cursor.fetchall()]

        conn.close()
        return results

    def print_download_summary(self, channel_id: Optional[int] = None):
        """打印下载摘要"""

        summaries = self.get_download_summary(channel_id)

        if not summaries:
            print("没有媒体文件记录")
            return

        print("=" * 100)
        print("媒体文件下载摘要")
        print("=" * 100)

        current_channel = None

        for summary in summaries:
            if current_channel != summary['channel_id']:
                current_channel = summary['channel_id']
                print(f"\n频道: {summary['channel_title']} (ID: {summary['channel_id']})")
                print("-" * 80)

            status_text = {
                'pending': '[待下载]',
                'downloading': '[下载中]',
                'completed': '[已完成]',
                'failed': '[失败]'
            }.get(summary['download_status'], summary['download_status'])

            size_mb = summary['total_size'] / (1024 * 1024) if summary['total_size'] else 0

            print(f"  {summary['file_type']:12} {status_text:15} {summary['count']:6} 个文件  {size_mb:8.2f} MB")

        print("\n" + "=" * 100)


def main():
    """主函数 - 演示媒体下载功能"""

    import sys

    if len(sys.argv) < 2:
        print("用法:")
        print("  扫描媒体: python media_downloader.py scan <json_file> <channel_id>")
        print("  下载媒体: python media_downloader.py download <json_file> <channel_id> [file_types]")
        print("  查看摘要: python media_downloader.py summary [channel_id]")
        print("\n示例:")
        print("  python media_downloader.py scan exports/ch_2282581511.json 2282581511")
        print("  python media_downloader.py download exports/ch_2282581511.json 2282581511 mp4,mp3")
        print("  python media_downloader.py summary")
        return

    command = sys.argv[1]
    downloader = MediaDownloader()

    if command == 'scan':
        if len(sys.argv) < 4:
            print("请指定 JSON 文件和频道 ID")
            return

        json_file = sys.argv[2]
        channel_id = int(sys.argv[3])

        count = downloader.scan_media_from_json(json_file, channel_id)
        print(f"扫描完成，发现 {count} 个媒体文件")

    elif command == 'download':
        if len(sys.argv) < 4:
            print("请指定 JSON 文件和频道 ID")
            return

        json_file = sys.argv[2]
        channel_id = int(sys.argv[3])
        file_types = sys.argv[4].split(',') if len(sys.argv) > 4 else None

        stats = downloader.download_by_json(json_file, channel_id, file_types=file_types)

        print("\n下载统计:")
        print(f"  总计: {stats['total']} 个文件")
        print(f"  成功: {stats['success']} 个")
        print(f"  失败: {stats['failed']} 个")
        print(f"  跳过: {stats['skipped']} 个")

    elif command == 'summary':
        channel_id = int(sys.argv[2]) if len(sys.argv) > 2 else None
        downloader.print_download_summary(channel_id)

    else:
        print(f"未知命令: {command}")


if __name__ == '__main__':
    main()
