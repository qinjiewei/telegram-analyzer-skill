#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量媒体下载工具
使用消息链接方式下载 Telegram 媒体文件
"""

import sqlite3
import json
import os
import subprocess
import sys
import io
from datetime import datetime
from pathlib import Path

# 设置 UTF-8 编码
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

def scan_channel_media(db_path, channel_id):
    """扫描频道中的媒体文件"""

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # 查询该频道的所有带文件的消息
    cursor.execute("""
        SELECT
            message_id,
            sender_username,
            message_text,
            raw_json
        FROM messages
        WHERE channel_id = ? AND message_text IS NOT NULL
        ORDER BY message_id DESC
    """, (channel_id,))

    messages = cursor.fetchall()

    media_count = 0

    for msg in messages:
        message_id, sender, text, raw_json = msg

        # 从 raw_json 中提取文件信息
        if raw_json:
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
                        ext = os.path.splitext(file_name)[1].lower()

                        if ext in ['.mp4', '.avi', '.mkv', '.mov', '.wmv']:
                            file_type = 'video'
                        elif ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
                            file_type = 'photo'
                        elif ext in ['.mp3', '.wav', '.flac', '.m4a']:
                            file_type = 'audio'
                        else:
                            file_type = 'document'

                        cursor.execute("""
                            INSERT INTO media_files
                            (channel_id, message_id, file_name, file_type, download_status)
                            VALUES (?, ?, ?, ?, 'pending')
                        """, (channel_id, message_id, file_name, file_type))

                        media_count += 1

            except:
                pass

    conn.commit()
    conn.close()

    return media_count

def get_channel_info(db_path, channel_id):
    """获取频道信息"""

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("""
        SELECT channel_id, channel_username, channel_title
        FROM channels
        WHERE channel_id = ?
    """, (channel_id,))

    result = cursor.fetchone()
    conn.close()

    return dict(result) if result else None

def download_media_by_message(tdl_path, proxy, channel_id, message_id, output_dir):
    """使用消息链接下载媒体"""

    # 正确的链接格式: https://t.me/{channel_id}/{message_id}
    message_link = f"https://t.me/{channel_id}/{message_id}"

    try:
        tdl_abs = os.path.abspath(tdl_path)

        cmd = [
            tdl_abs,
            'download',
            '-u', message_link,
            '-d', os.path.abspath(output_dir),
            '--proxy', proxy,
            '--limit', '1'
        ]

        print(f"  下载: {message_link}")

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

def batch_download_media(db_path, tdl_path, proxy, channel_id, output_base, limit=10):
    """批量下载媒体文件"""

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # 获取待下载的文件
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

    print(f"准备下载 {len(pending)} 个文件...")

    # 创建下载目录
    channel_info = get_channel_info(db_path, channel_id)
    channel_name = channel_info['channel_title'] if channel_info else f"channel_{channel_id}"
    output_dir = os.path.join(output_base, f"{channel_name}_{channel_id}")

    os.makedirs(output_dir, exist_ok=True)

    success_count = 0
    failed_count = 0

    for media in pending:
        media_id, message_id, file_name, file_type = media

        print(f"\n[{file_type}] {file_name}")

        # 更新状态为下载中
        cursor.execute("""
            UPDATE media_files
            SET download_status = 'downloading', updated_date = ?
            WHERE id = ?
        """, (datetime.now(), media_id))

        conn.commit()

        # 下载
        success, message = download_media_by_message(tdl_path, proxy, channel_id, message_id, output_dir)

        if success:
            cursor.execute("""
                UPDATE media_files
                SET download_status = 'completed', download_date = ?, updated_date = ?
                WHERE id = ?
            """, (datetime.now(), datetime.now(), media_id))

            success_count += 1
            print(f"  成功")

        else:
            cursor.execute("""
                UPDATE media_files
                SET download_status = 'failed', error_message = ?, updated_date = ?
                WHERE id = ?
            """, (message[:500], datetime.now(), media_id))

            failed_count += 1
            print(f"  失败: {message[:100]}")

        conn.commit()

    conn.close()

    print(f"\n下载完成:")
    print(f"  成功: {success_count}")
    print(f"  失败: {failed_count}")

def print_media_summary(db_path, channel_id=None):
    """打印媒体文件摘要"""

    conn = sqlite3.connect(db_path)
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

        channel_info = get_channel_info(db_path, channel_id)
        print(f"\n频道: {channel_info['channel_title'] if channel_info else channel_id}")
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

    print("\n" + "=" * 80)
    print("媒体文件统计")
    print("=" * 80)

    if channel_id:
        print(f"{'文件类型':<12} {'状态':<15} {'数量':<10}")
        print("-" * 40)

        for row in cursor.fetchall():
            status_text = {
                'pending': '待下载',
                'downloading': '下载中',
                'completed': '已完成',
                'failed': '失败'
            }.get(row['download_status'], row['download_status'])

            print(f"{row['file_type']:<12} {status_text:<15} {row['count']:<10}")
    else:
        print(f"{'频道':<25} {'文件类型':<12} {'状态':<15} {'数量':<10}")
        print("-" * 65)

        for row in cursor.fetchall():
            status_text = {
                'pending': '待下载',
                'downloading': '下载中',
                'completed': '已完成',
                'failed': '失败'
            }.get(row['download_status'], row['download_status'])

            print(f"{row['channel_title'][:25]:<25} {row['file_type']:<12} {status_text:<15} {row['count']:<10}")

    print("=" * 80)

    conn.close()

def main():
    """主函数"""

    if len(sys.argv) < 2:
        print("用法:")
        print("  python batch_media_download.py scan <channel_id>")
        print("  python batch_media_download.py download <channel_id> [limit]")
        print("  python batch_media_download.py summary [channel_id]")
        print("\n示例:")
        print("  python batch_media_download.py scan 2282581511")
        print("  python batch_media_download.py download 2282581511 5")
        print("  python batch_media_download.py summary")
        return

    command = sys.argv[1]
    db_path = "telegram_messages.db"
    tdl_path = "./tdl.exe"
    proxy = "socks5://127.0.0.1:10808"
    output_base = "media_downloads"

    if command == 'scan':
        if len(sys.argv) < 3:
            print("请指定频道 ID")
            return

        channel_id = int(sys.argv[2])

        print(f"扫描频道 {channel_id} 的媒体文件...")
        count = scan_channel_media(db_path, channel_id)
        print(f"扫描完成，发现 {count} 个媒体文件")

        # 显示摘要
        print_media_summary(db_path, channel_id)

    elif command == 'download':
        if len(sys.argv) < 3:
            print("请指定频道 ID")
            return

        channel_id = int(sys.argv[2])
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 10

        print(f"开始下载频道 {channel_id} 的媒体文件（限制 {limit} 个）...")
        batch_download_media(db_path, tdl_path, proxy, channel_id, output_base, limit)

        # 显示摘要
        print_media_summary(db_path, channel_id)

    elif command == 'summary':
        channel_id = int(sys.argv[2]) if len(sys.argv) > 2 else None
        print_media_summary(db_path, channel_id)

    else:
        print(f"未知命令: {command}")

if __name__ == '__main__':
    main()
