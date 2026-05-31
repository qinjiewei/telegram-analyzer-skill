#!/usr/bin/env python3
"""
Telegram Message Importer and Summarizer
Based on ChatLab/ChatLab approach for reading and summarizing chat content
"""

import sqlite3
import json
import os
import re
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import hashlib

class TelegramMessageImporter:
    def __init__(self, db_path: str = "telegram_messages.db"):
        """Initialize the importer with database connection"""
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row

    def __del__(self):
        """Close database connection"""
        if hasattr(self, 'conn'):
            self.conn.close()

    def import_from_json(self, json_file: str, channel_info: Dict[str, Any]) -> Dict[str, int]:
        """
        Import messages from tdl export JSON file

        Args:
            json_file: Path to JSON file exported by tdl
            channel_info: Dictionary with channel metadata

        Returns:
            Dictionary with import statistics
        """
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        stats = {
            'messages_added': 0,
            'messages_updated': 0,
            'messages_skipped': 0,
            'errors': []
        }

        try:
            # Insert or update channel info
            cursor = self.conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO channels
                (channel_id, channel_username, channel_title, channel_type, last_message_id, last_sync_date)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ''', (
                channel_info.get('id') or channel_info.get('channel_id'),
                channel_info.get('username'),
                channel_info.get('title'),
                channel_info.get('type', 'unknown'),
                0  # Will be updated later
            ))

            channel_id = channel_info.get('id') or channel_info.get('channel_id')

            # Import messages
            messages = data if isinstance(data, list) else data.get('messages', [])

            for msg in messages:
                try:
                    self._import_message(msg, channel_id, stats)
                except Exception as e:
                    stats['errors'].append(f"Message {msg.get('id')}: {str(e)}")

            # Update last_message_id
            if messages:
                cursor.execute('''
                    UPDATE channels SET last_message_id =
                    (SELECT MAX(message_id) FROM messages WHERE channel_id = ?)
                    WHERE channel_id = ?
                ''', (channel_id, channel_id))

            # Log sync
            cursor.execute('''
                INSERT INTO sync_log (channel_id, sync_type, messages_added, messages_updated, errors)
                VALUES (?, 'incremental', ?, ?, ?)
            ''', (channel_id, stats['messages_added'], stats['messages_updated'],
                  json.dumps(stats['errors'][:10])))  # Store first 10 errors

            self.conn.commit()

        except Exception as e:
            stats['errors'].append(f"Import failed: {str(e)}")
            self.conn.rollback()

        return stats

    def _import_message(self, msg: Dict[str, Any], channel_id: int, stats: Dict[str, int]):
        """Import a single message"""
        cursor = self.conn.cursor()

        message_id = msg.get('id')
        if not message_id:
            stats['messages_skipped'] += 1
            return

        # Extract sender information
        sender_id = None
        sender_username = None
        sender_first_name = None
        sender_last_name = None

        if 'from' in msg and msg['from']:
            sender_id = msg['from'].get('id')
            sender_username = msg['from'].get('username')
            sender_first_name = msg['from'].get('first_name')
            sender_last_name = msg['from'].get('last_name')
        elif 'from_id' in msg:
            sender_id = msg['from_id']

        # Extract message content
        message_text = msg.get('text', '')
        if isinstance(message_text, dict):  # Handle formatted text
            message_text = message_text.get('text', str(message_text))
        elif isinstance(message_text, list):  # Handle text entities
            message_text = ''.join([t.get('text', '') if isinstance(t, dict) else str(t)
                                   for t in message_text])

        # Check for media
        media_type = None
        has_media = 0
        if 'media' in msg and msg['media']:
            has_media = 1
            media_type = msg['media'].get('type',
                         msg['media'].get('_', 'unknown'))

        # Parse dates
        message_date = msg.get('date')
        if message_date:
            try:
                message_date = datetime.fromisoformat(message_date.replace('Z', '+00:00'))
            except:
                message_date = datetime.now()

        edit_date = msg.get('edit_date')
        if edit_date:
            try:
                edit_date = datetime.fromisoformat(edit_date.replace('Z', '+00:00'))
            except:
                edit_date = None

        # Check if message exists
        cursor.execute('''
            SELECT id FROM messages WHERE message_id = ? AND channel_id = ?
        ''', (message_id, channel_id))

        exists = cursor.fetchone()

        if exists:
            # Update existing message
            cursor.execute('''
                UPDATE messages SET
                    sender_id = ?, sender_username = ?, sender_first_name = ?, sender_last_name = ?,
                    message_text = ?, message_date = ?, edit_date = ?, media_type = ?,
                    reply_to_message_id = ?, forward_from_id = ?, views_count = ?, forwards_count = ?,
                    has_media = ?, is_service = ?, raw_json = ?
                WHERE message_id = ? AND channel_id = ?
            ''', (
                sender_id, sender_username, sender_first_name, sender_last_name,
                message_text, message_date, edit_date, media_type,
                msg.get('reply_to_msg_id'), msg.get('forward_from'),
                msg.get('views'), msg.get('forwards'),
                has_media, int(msg.get('type', '') == 'service'),
                json.dumps(msg, ensure_ascii=False),
                message_id, channel_id
            ))
            stats['messages_updated'] += 1
        else:
            # Insert new message
            cursor.execute('''
                INSERT INTO messages (
                    message_id, channel_id, sender_id, sender_username, sender_first_name, sender_last_name,
                    message_text, message_date, edit_date, media_type,
                    reply_to_message_id, forward_from_id, views_count, forwards_count,
                    has_media, is_service, raw_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                message_id, channel_id, sender_id, sender_username, sender_first_name, sender_last_name,
                message_text, message_date, edit_date, media_type,
                msg.get('reply_to_msg_id'), msg.get('forward_from'),
                msg.get('views'), msg.get('forwards'),
                has_media, int(msg.get('type', '') == 'service'),
                json.dumps(msg, ensure_ascii=False)
            ))
            stats['messages_added'] += 1

    def get_channels(self) -> List[Dict[str, Any]]:
        """Get all channels from database"""
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM channels ORDER BY channel_title')
        return [dict(row) for row in cursor.fetchall()]

    def get_message_count(self, channel_id: Optional[int] = None) -> int:
        """Get message count, optionally filtered by channel"""
        cursor = self.conn.cursor()
        if channel_id:
            cursor.execute('SELECT COUNT(*) FROM messages WHERE channel_id = ?', (channel_id,))
        else:
            cursor.execute('SELECT COUNT(*) FROM messages')
        return cursor.fetchone()[0]

    def get_recent_messages(self, channel_id: Optional[int] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent messages, optionally filtered by channel"""
        cursor = self.conn.cursor()
        if channel_id:
            cursor.execute('''
                SELECT * FROM messages
                WHERE channel_id = ?
                ORDER BY message_date DESC
                LIMIT ?
            ''', (channel_id, limit))
        else:
            cursor.execute('''
                SELECT * FROM messages
                ORDER BY message_date DESC
                LIMIT ?
            ''', (limit,))
        return [dict(row) for row in cursor.fetchall()]


class ChatSummarizer:
    """
    Chat summarizer following ChatLab/ChatLab approach
    Focuses on extracting key topics, sentiments, and actionable insights
    """

    def __init__(self, db_path: str = "telegram_messages.db"):
        """Initialize summarizer with database connection"""
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row

    def __del__(self):
        """Close database connection"""
        if hasattr(self, 'conn'):
            self.conn.close()

    def generate_daily_summary(self, channel_id: int, date: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Generate daily summary for a channel

        Args:
            channel_id: Channel to summarize
            date: Date to summarize (default: yesterday)

        Returns:
            Dictionary with summary statistics and insights
        """
        if date is None:
            date = datetime.now().date() - timedelta(days=1)

        cursor = self.conn.cursor()

        # Get messages for the day
        cursor.execute('''
            SELECT * FROM messages
            WHERE channel_id = ?
            AND DATE(message_date) = ?
            ORDER BY message_date ASC
        ''', (channel_id, date))

        messages = [dict(row) for row in cursor.fetchall()]

        if not messages:
            return {
                'date': date.isoformat(),
                'channel_id': channel_id,
                'message_count': 0,
                'summary': 'No messages found for this date',
                'key_topics': [],
                'active_users': []
            }

        # Analyze messages
        summary = self._analyze_messages(messages, date, channel_id)

        # Store summary in database
        cursor.execute('''
            INSERT OR REPLACE INTO summaries
            (channel_id, summary_date, message_count, summary_text, key_topics, sentiment)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            channel_id, date, len(messages),
            summary['summary_text'],
            json.dumps(summary['key_topics'], ensure_ascii=False),
            summary.get('sentiment', 'neutral')
        ))

        self.conn.commit()

        return summary

    def _analyze_messages(self, messages: List[Dict[str, Any]], date: datetime, channel_id: int) -> Dict[str, Any]:
        """Analyze messages and generate summary"""

        # Count statistics
        total_messages = len(messages)
        unique_users = len(set(m['sender_id'] for m in messages if m['sender_id']))
        messages_with_media = sum(1 for m in messages if m['has_media'])

        # Extract active users
        user_message_counts = {}
        for msg in messages:
            if msg['sender_id']:
                user_message_counts[msg['sender_id']] = user_message_counts.get(msg['sender_id'], 0) + 1

        active_users = sorted(user_message_counts.items(), key=lambda x: x[1], reverse=True)[:10]

        # Extract key topics from message text
        all_text = ' '.join(m['message_text'] or '' for m in messages)
        key_topics = self._extract_topics(all_text, messages)

        # Generate summary text
        summary_lines = [
            f"📊 Daily Summary for {date.strftime('%Y-%m-%d')}",
            f"",
            f"📈 Statistics:",
            f"  • Total messages: {total_messages}",
            f"  • Active users: {unique_users}",
            f"  • Messages with media: {messages_with_media}",
            f"",
            f"👤 Most Active Users:",
        ]

        for user_id, count in active_users[:5]:
            user_info = next((m for m in messages if m['sender_id'] == user_id), None)
            username = user_info['sender_username'] if user_info else f"User {user_id}"
            summary_lines.append(f"  • {username}: {count} messages")

        summary_lines.append(f"")
        summary_lines.append(f"🔑 Key Topics:")
        for topic in key_topics[:5]:
            summary_lines.append(f"  • {topic}")

        summary_text = '\n'.join(summary_lines)

        return {
            'date': date.isoformat(),
            'channel_id': channel_id,
            'message_count': total_messages,
            'unique_users': unique_users,
            'messages_with_media': messages_with_media,
            'active_users': [{'id': uid, 'count': count} for uid, count in active_users],
            'key_topics': key_topics,
            'summary_text': summary_text,
            'sentiment': 'neutral'  # Could be enhanced with sentiment analysis
        }

    def _extract_topics(self, text: str, messages: List[Dict[str, Any]]) -> List[str]:
        """Extract key topics from messages"""
        topics = set()

        # Simple keyword extraction (could be enhanced with NLP)
        keywords = [
            'announcement', 'update', 'important', 'news', 'event',
            'meeting', 'deadline', 'release', 'bug', 'feature',
            'discussion', 'question', 'answer', 'help', 'info',
            'announcement', '通知', '更新', '重要', '新闻', '活动',
            '会议', '截止', '发布', '问题', '功能', '讨论', '问题', '帮助', '信息'
        ]

        text_lower = text.lower()
        for keyword in keywords:
            if keyword in text_lower:
                topics.add(keyword)

        # Extract hashtags
        for msg in messages:
            if msg['message_text']:
                hashtags = re.findall(r'#(\w+)', msg['message_text'])
                topics.update(hashtags)

        # Extract mentions
        for msg in messages:
            if msg['message_text']:
                mentions = re.findall(r'@(\w+)', msg['message_text'])
                if mentions:
                    topics.add(f"mentions: {', '.join(mentions[:3])}")

        return list(topics)[:10]

    def generate_channel_summary(self, channel_id: int, days: int = 7) -> Dict[str, Any]:
        """Generate summary for last N days"""
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)

        cursor = self.conn.cursor()
        cursor.execute('''
            SELECT DATE(message_date) as day, COUNT(*) as count
            FROM messages
            WHERE channel_id = ?
            AND DATE(message_date) >= ?
            GROUP BY DATE(message_date)
            ORDER BY day DESC
        ''', (channel_id, start_date))

        daily_stats = [dict(row) for row in cursor.fetchall()]

        # Get overall stats
        cursor.execute('''
            SELECT
                COUNT(*) as total_messages,
                COUNT(DISTINCT sender_id) as unique_users,
                SUM(CASE WHEN has_media = 1 THEN 1 ELSE 0 END) as media_count
            FROM messages
            WHERE channel_id = ?
            AND DATE(message_date) >= ?
        ''', (channel_id, start_date))

        overall_stats = dict(cursor.fetchone())

        return {
            'channel_id': channel_id,
            'period': f"{start_date} to {end_date}",
            'daily_stats': daily_stats,
            'overall_stats': overall_stats
        }


def main():
    """Main entry point for the importer"""
    import argparse

    parser = argparse.ArgumentParser(description='Telegram Message Importer and Summarizer')
    parser.add_argument('action', choices=['import', 'summarize', 'list-channels', 'stats'],
                       help='Action to perform')
    parser.add_argument('--json', help='JSON file to import')
    parser.add_argument('--channel-id', type=int, help='Channel ID')
    parser.add_argument('--channel-title', help='Channel title')
    parser.add_argument('--db', default='telegram_messages.db', help='Database path')
    parser.add_argument('--days', type=int, default=7, help='Number of days for summary')

    args = parser.parse_args()

    if args.action == 'import':
        if not args.json:
            print("Error: --json required for import action")
            return

        importer = TelegramMessageImporter(args.db)
        channel_info = {
            'id': args.channel_id,
            'title': args.channel_title,
            'type': 'channel'
        }
        stats = importer.import_from_json(args.json, channel_info)
        print(f"Import completed: {stats}")

    elif args.action == 'summarize':
        if not args.channel_id:
            print("Error: --channel-id required for summarize action")
            return

        summarizer = ChatSummarizer(args.db)
        summary = summarizer.generate_channel_summary(args.channel_id, args.days)
        print(json.dumps(summary, indent=2, ensure_ascii=False))

    elif args.action == 'list-channels':
        importer = TelegramMessageImporter(args.db)
        channels = importer.get_channels()
        print("Channels:")
        for ch in channels:
            print(f"  {ch['channel_id']}: {ch['channel_title']} ({ch['channel_username']})")

    elif args.action == 'stats':
        importer = TelegramMessageImporter(args.db)
        count = importer.get_message_count(args.channel_id)
        print(f"Total messages: {count}")


if __name__ == '__main__':
    main()
