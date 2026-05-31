#!/usr/bin/env python3
"""
Telegram 智能消息总结系统
解决长文本token爆炸问题，实现高效的频道消息总结
"""

import sqlite3
import json
import re
import os
from datetime import datetime, timedelta
from typing import List, Dict, Any, Tuple
from collections import defaultdict

class SmartMessageSummarizer:
    """智能消息总结器 - 专门解决长文本token问题"""

    def __init__(self, db_path="telegram_messages.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row

    def __del__(self):
        if hasattr(self, 'conn'):
            self.conn.close()

    def clean_message_content(self, text: str) -> str:
        """清洗消息内容，去除噪音和格式"""
        if not text:
            return ""

        # 去除重复的空白字符
        text = re.sub(r'\s+', ' ', text)

        # 去除URL (长链接占用大量token)
        text = re.sub(r'https?://\S+', '[URL]', text)

        # 去除过长的数字串 (可能是ID、时间戳等)
        text = re.sub(r'\b\d{10,}\b', '[ID]', text)

        # 去除重复的字符/表情符号
        text = re.sub(r'(.)\1{4,}', r'\1\1\1', text)

        # 去除HTML/XML标签
        text = re.sub(r'<[^>]+>', '', text)

        # 截断过长的单行 (可能是垃圾信息)
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            if len(line) > 200:  # 超过200字符的行截断
                line = line[:200] + '...'
            cleaned_lines.append(line)

        return '\n'.join(cleaned_lines)

    def extract_key_information(self, messages: List[Dict]) -> Dict[str, Any]:
        """提取关键信息，大幅减少token使用"""

        # 按发送者统计
        sender_stats = defaultdict(lambda: {'count': 0, 'media_count': 0})
        for msg in messages:
            if msg.get('sender_username'):
                sender_stats[msg['sender_username']]['count'] += 1
            if msg.get('has_media'):
                sender = msg.get('sender_username') or 'anonymous'
                sender_stats[sender]['media_count'] += 1

        # 提取关键词和话题
        keywords = self.extract_keywords(messages)

        # 提取提及和链接
        mentions = self.extract_mentions(messages)

        # 时间分布
        time_distribution = self.get_time_distribution(messages)

        # 消息类型统计
        message_types = self.get_message_type_stats(messages)

        return {
            'total_messages': len(messages),
            'active_users': dict(sender_stats),
            'keywords': keywords,
            'mentions': mentions,
            'time_distribution': time_distribution,
            'message_types': message_types
        }

    def extract_keywords(self, messages: List[Dict]) -> List[str]:
        """提取关键词"""
        # 常见中文关键词
        common_keywords = set([
            '公告', '通知', '重要', '紧急', '更新', '发布', '活动',
            '规则', '禁令', '福利', '资源', '分享', '讨论', '投票',
            '群组', '频道', '机器人', '管理员', '封禁', '解封',
            '游戏', '软件', '工具', '教程', '指南', '帮助', '支持'
        ])

        # 统计词频
        word_count = defaultdict(int)
        for msg in messages:
            text = msg.get('message_text', '')
            if text:
                words = re.findall(r'[\u4e00-\u9fa5]+', text)  # 提取中文词汇
                for word in words:
                    if len(word) >= 2:  # 至少2个字符
                        word_count[word] += 1

        # 获取top关键词
        top_words = sorted(word_count.items(), key=lambda x: x[1], reverse=True)[:20]

        # 过滤常见词但保留高频词
        keywords = [word for word, count in top_words if count > 2 or word not in common_keywords]

        return keywords[:10]

    def extract_mentions(self, messages: List[Dict]) -> List[str]:
        """提取@提及"""
        mentions = set()
        for msg in messages:
            text = msg.get('message_text', '')
            if text:
                found = re.findall(r'@(\w+)', text)
                mentions.update(found)
        return list(mentions)[:5]

    def get_time_distribution(self, messages: List[Dict]) -> Dict[str, int]:
        """获取时间分布"""
        hour_dist = defaultdict(int)
        for msg in messages:
            try:
                dt = datetime.fromisoformat(msg['message_date'])
                hour_dist[dt.hour] += 1
            except:
                continue
        return dict(sorted(hour_dist.items()))

    def get_message_type_stats(self, messages: List[Dict]) -> Dict[str, int]:
        """获取消息类型统计"""
        type_stats = defaultdict(int)
        for msg in messages:
            if msg.get('has_media'):
                type_stats['media'] += 1
            elif msg.get('is_service'):
                type_stats['service'] += 1
            elif msg.get('message_text'):
                type_stats['text'] += 1
            else:
                type_stats['other'] += 1
        return dict(type_stats)

    def chunk_messages_by_time(self, messages: List[Dict], chunk_size_hours: int = 6) -> List[List[Dict]]:
        """按时间分块，避免一次性处理太多消息"""
        if not messages:
            return []

        # 按时间排序
        sorted_messages = sorted(messages, key=lambda x: x['message_date'])

        # 按时间段分组
        chunks = []
        current_chunk = []
        current_time_window = None

        for msg in sorted_messages:
            try:
                msg_time = datetime.fromisoformat(msg['message_date'])
            except:
                current_chunk.append(msg)
                continue

            if current_time_window is None:
                current_time_window = msg_time
                current_chunk = [msg]
            elif (msg_time - current_time_window).total_seconds() <= chunk_size_hours * 3600:
                current_chunk.append(msg)
            else:
                # 新的时间块
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = [msg]
                current_time_window = msg_time

        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    def chunk_messages_by_content(self, messages: List[Dict], max_messages: int = 100) -> List[List[Dict]]:
        """按内容相似度和数量分块"""
        chunks = []
        current_chunk = []

        for i, msg in enumerate(messages):
            current_chunk.append(msg)

            # 达到最大数量或遇到重要消息时分块
            if len(current_chunk) >= max_messages:
                chunks.append(current_chunk)
                current_chunk = []

            # 遇到特殊消息（如公告）也分块
            if msg.get('message_text') and any(keyword in msg['message_text'] for keyword in ['公告', '通知', '重要', '紧急']):
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = []

        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    def generate_chunk_summary(self, chunk: List[Dict], chunk_id: int) -> str:
        """生成单个块的摘要"""
        if not chunk:
            return ""

        # 提取关键信息，而不是原始文本
        key_info = self.extract_key_information(chunk)

        # 获取时间范围
        time_range = ""
        if len(chunk) >= 2:
            try:
                start_time = datetime.fromisoformat(chunk[0]['message_date'])
                end_time = datetime.fromisoformat(chunk[-1]['message_date'])
                time_range = f"{start_time.strftime('%H:%M')} - {end_time.strftime('%H:%M')}"
            except:
                pass

        # 生成紧凑摘要
        summary_lines = [
            f"[块 {chunk_id}] {time_range} - {len(chunk)}条消息"
        ]

        # 活跃用户 (top 5)
        top_users = sorted(key_info['active_users'].items(),
                          key=lambda x: x[1]['count'], reverse=True)[:5]
        if top_users:
            users_str = ", ".join([f"{u}({c['count']})" for u, c in top_users])
            summary_lines.append(f"活跃用户: {users_str}")

        # 关键词
        if key_info['keywords']:
            summary_lines.append(f"关键词: {', '.join(key_info['keywords'][:5])}")

        # 消息类型
        types_str = ", ".join([f"{t}({c})" for t, c in key_info['message_types'].items()])
        summary_lines.append(f"类型分布: {types_str}")

        # 重要内容摘要 (只取前3条有意义的消息)
        important_msgs = self.extract_important_messages(chunk, max_count=3)
        if important_msgs:
            summary_lines.append("重要内容:")
            for msg in important_msgs:
                cleaned_text = self.clean_message_content(msg['message_text'])
                summary_lines.append(f"  - {cleaned_text[:80]}...")

        return "\n".join(summary_lines)

    def extract_important_messages(self, messages: List[Dict], max_count: int = 3) -> List[Dict]:
        """提取重要消息"""
        important = []
        importance_keywords = ['公告', '通知', '重要', '紧急', '更新', '规则', '公告']

        for msg in messages:
            text = msg.get('message_text', '')
            if text and any(keyword in text for keyword in importance_keywords):
                # 去重
                if not any(text == m['message_text'] for m in important):
                    important.append(msg)
                    if len(important) >= max_count:
                        break

        # 如果没有找到重要消息，取最长的几条
        if not important:
            sorted_by_length = sorted(messages, key=lambda x: len(x.get('message_text', '')), reverse=True)
            for msg in sorted_by_length[:max_count]:
                if len(msg.get('message_text', '')) > 20:  # 至少20个字符
                    important.append(msg)

        return important

    def generate_channel_summary(self, channel_id: int, date: datetime = None) -> Dict[str, Any]:
        """生成频道总结 - 主函数"""

        if date is None:
            date = datetime.now().date()

        cursor = self.conn.cursor()

        # 获取指定日期的消息
        cursor.execute("""
            SELECT * FROM messages
            WHERE channel_id = ? AND DATE(message_date) = ?
            ORDER BY message_date ASC
        """, (channel_id, date))

        messages = [dict(row) for row in cursor.fetchall()]

        if not messages:
            return {
                'channel_id': channel_id,
                'date': date.isoformat(),
                'total_messages': 0,
                'summary': '该日无消息',
                'key_insights': []
            }

        # ===== 核心优化策略 =====

        # 1. 智能分块 - 避免处理过多消息
        chunks = self.chunk_messages_by_content(messages, max_messages=50)

        # 2. 对每个块生成摘要
        chunk_summaries = []
        for i, chunk in enumerate(chunks, 1):
            chunk_summary = self.generate_chunk_summary(chunk, i)
            chunk_summaries.append(chunk_summary)

        # 3. 汇总所有块的信息
        overall_stats = self.extract_key_information(messages)

        # 4. 生成最终总结 (结构化数据，不是原始文本)
        final_summary = {
            'channel_id': channel_id,
            'date': date.isoformat(),
            'total_messages': len(messages),
            'time_range': self.get_message_time_range(messages),
            'chunk_count': len(chunks),
            'chunk_summaries': chunk_summaries,
            'overall_stats': overall_stats,
            'key_insights': self.generate_key_insights(messages, overall_stats),
            'sentiment_analysis': self.analyze_sentiment(messages)
        }

        return final_summary

    def get_message_time_range(self, messages: List[Dict]) -> str:
        """获取消息时间范围"""
        if len(messages) < 2:
            return "N/A"

        try:
            start = datetime.fromisoformat(messages[0]['message_date'])
            end = datetime.fromisoformat(messages[-1]['message_date'])
            return f"{start.strftime('%H:%M')} - {end.strftime('%H:%M')}"
        except:
            return "N/A"

    def generate_key_insights(self, messages: List[Dict], stats: Dict) -> List[str]:
        """生成关键洞察"""
        insights = []

        # 活跃时间段
        if stats['time_distribution']:
            peak_hour = max(stats['time_distribution'].items(), key=lambda x: x[1])
            insights.append(f"活跃时段: {peak_hour[0]}:00 (消息数: {peak_hour[1]})")

        # 主要话题
        if stats['keywords']:
            insights.append(f"主要话题: {', '.join(stats['keywords'][:5])}")

        # 用户参与度
        if stats['active_users']:
            top_user = max(stats['active_users'].items(), key=lambda x: x[1]['count'])
            insights.append(f"最活跃用户: {top_user[0]} ({top_user[1]['count']}条消息)")

        # 媒体内容
        media_count = stats['message_types'].get('media', 0)
        if media_count > 0:
            insights.append(f"媒体内容: {media_count}条")

        return insights

    def analyze_sentiment(self, messages: List[Dict]) -> str:
        """简单的情感分析"""
        positive_words = ['好', '棒', '优秀', '感谢', '赞', '👍', '🎉']
        negative_words = ['坏', '差', '问题', '错误', '😞', '❌']

        positive_count = 0
        negative_count = 0

        for msg in messages:
            text = msg.get('message_text', '')
            if text:
                positive_count += sum(1 for word in positive_words if word in text)
                negative_count += sum(1 for word in negative_words if word in text)

        if positive_count > negative_count * 2:
            return "积极"
        elif negative_count > positive_count * 2:
            return "消极"
        else:
            return "中性"

    def save_summary_to_database(self, summary: Dict[str, Any]):
        """保存总结到数据库"""
        cursor = self.conn.cursor()

        # 将结构化总结存储为JSON
        summary_text = self.format_summary_for_display(summary)

        cursor.execute("""
            INSERT OR REPLACE INTO summaries
            (channel_id, summary_date, message_count, summary_text, key_topics, sentiment)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            summary['channel_id'],
            summary['date'],
            summary['total_messages'],
            summary_text,
            json.dumps(summary['key_insights'], ensure_ascii=False),
            summary['sentiment_analysis']
        ))

        self.conn.commit()

    def format_summary_for_display(self, summary: Dict[str, Any]) -> str:
        """格式化总结用于显示"""
        lines = [
            f"频道 {summary['channel_id']} - {summary['date']} 总结",
            f"=" * 50,
            f"消息总数: {summary['total_messages']}",
            f"时间范围: {summary['time_range']}",
            f"处理块数: {summary['chunk_count']}",
            "",
            "关键洞察:",
        ]

        for insight in summary['key_insights']:
            lines.append(f"  - {insight}")

        lines.append("")
        lines.append("各时段摘要:")
        lines.append("-" * 40)

        for chunk_summary in summary['chunk_summaries']:
            lines.append(chunk_summary)

        lines.append("")
        lines.append(f"情感倾向: {summary['sentiment_analysis']}")

        return "\n".join(lines)


class TokenOptimizedSummarizer:
    """Token优化版本 - 专门解决token爆炸问题"""

    def __init__(self, db_path="telegram_messages.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row

    def generate_ultra_compact_summary(self, channel_id: int, date: datetime = None) -> Dict[str, Any]:
        """生成超紧凑总结，token使用最少"""

        if date is None:
            date = datetime.now().date()

        cursor = self.conn.cursor()

        # 使用SQL聚合函数，在数据库层面进行统计
        cursor.execute("""
            SELECT
                COUNT(*) as total_messages,
                COUNT(DISTINCT sender_id) as unique_users,
                SUM(CASE WHEN has_media = 1 THEN 1 ELSE 0 END) as media_count,
                MIN(message_date) as first_message,
                MAX(message_date) as last_message
            FROM messages
            WHERE channel_id = ? AND DATE(message_date) = ?
        """, (channel_id, date))

        row = cursor.fetchone()

        if not row or row['total_messages'] == 0:
            return {'error': 'No messages found'}

        # 只获取最重要的几条消息
        cursor.execute("""
            SELECT message_text, sender_username
            FROM messages
            WHERE channel_id = ? AND DATE(message_date) = ?
            AND LENGTH(message_text) > 50
            ORDER BY LENGTH(message_text) DESC
            LIMIT 3
        """, (channel_id, date))

        important_msgs = cursor.fetchall()

        return {
            'channel_id': channel_id,
            'date': date.isoformat(),
            'total_messages': row['total_messages'],
            'unique_users': row['unique_users'],
            'media_count': row['media_count'],
            'time_span': f"{row['first_message']} to {row['last_message']}",
            'key_messages': [
                {'sender': msg['sender_username'], 'text': msg['message_text'][:100]}
                for msg in important_msgs
            ]
        }

    def batch_summarize_channels(self, channel_ids: List[int], days: int = 7) -> Dict[int, List[Dict]]:
        """批量总结多个频道"""

        results = {}
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)

        for channel_id in channel_ids:
            daily_summaries = []
            current_date = start_date

            while current_date <= end_date:
                summary = self.generate_ultra_compact_summary(channel_id, current_date)
                daily_summaries.append(summary)
                current_date += timedelta(days=1)

            results[channel_id] = daily_summaries

        return results


def main():
    """主函数 - 演示智能总结"""
    import argparse

    parser = argparse.ArgumentParser(description='Telegram 智能消息总结')
    parser.add_argument('--channel-id', type=int, help='频道ID')
    parser.add_argument('--date', help='日期 (YYYY-MM-DD)')
    parser.add_argument('--mode', choices=['smart', 'compact'], default='smart',
                       help='总结模式')
    parser.add_argument('--batch', action='store_true', help='批量处理所有频道')

    args = parser.parse_args()

    if args.mode == 'smart':
        summarizer = SmartMessageSummarizer()
    else:
        summarizer = TokenOptimizedSummarizer()

    if args.batch:
        # 批量处理所有频道
        cursor = sqlite3.connect('telegram_messages.db').cursor()
        cursor.execute("SELECT channel_id FROM channels")
        channel_ids = [row[0] for row in cursor.fetchall()]

        print(f"批量处理 {len(channel_ids)} 个频道...")

        for channel_id in channel_ids:
            if args.mode == 'smart':
                summary = summarizer.generate_channel_summary(channel_id)
            else:
                summary = summarizer.generate_ultra_compact_summary(channel_id)

            print(f"\n频道 {channel_id}:")
            print(f"  消息数: {summary.get('total_messages', 0)}")
            print(f"  关键洞察: {summary.get('key_insights', [])}")

    elif args.channel_id:
        # 单个频道处理
        date = datetime.strptime(args.date) if args.date else None

        if args.mode == 'smart':
            summary = summarizer.generate_channel_summary(args.channel_id, date)
        else:
            summary = summarizer.generate_ultra_compact_summary(args.channel_id, date)

        print(json.dumps(summary, indent=2, ensure_ascii=False))

    else:
        print("请指定 --channel-id 或使用 --batch")


if __name__ == '__main__':
    main()
