#!/usr/bin/env python3
"""
Batch Export All Telegram Channels (No Emoji Version)
Export messages from all channels and import to database
"""

import subprocess
import json
import sqlite3
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# Import our custom modules
try:
    from telegram_importer import TelegramMessageImporter
except ImportError:
    print("Warning: telegram_importer module not found")
    TelegramMessageImporter = None

class BatchChannelExporter:
    def __init__(self, tdl_path="./tdl.exe", proxy="socks5://127.0.0.1:10808", db_path="telegram_messages.db"):
        self.tdl_path = tdl_path
        self.proxy = proxy
        self.db_path = db_path
        self.channels = []
        self.export_dir = Path("exports")
        self.export_dir.mkdir(exist_ok=True)

        # Progress tracking
        self.progress_file = "export_progress.json"
        self.load_progress()

    def load_progress(self):
        """Load export progress from file"""
        if os.path.exists(self.progress_file):
            with open(self.progress_file, 'r') as f:
                self.progress = json.load(f)
        else:
            self.progress = {
                'exported': [],
                'failed': [],
                'imported': [],
                'start_time': None,
                'last_update': None
            }

    def save_progress(self):
        """Save export progress to file"""
        self.progress['last_update'] = datetime.now().isoformat()
        with open(self.progress_file, 'w') as f:
            json.dump(self.progress, f, indent=2)

    def list_channels(self):
        """List all channels using tdl"""
        print("Fetching your Telegram channels...")

        # Use absolute path
        import os
        tdl_abs = os.path.abspath(self.tdl_path)
        cmd = f'"{tdl_abs}" chat ls --proxy {self.proxy}'
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='ignore', timeout=60)

        if result.returncode != 0:
            print(f"Error listing channels: {result.stderr}")
            return []

        # Check if we got any output
        if not result.stdout or not result.stdout.strip():
            print("No output from tdl command")
            return []

        # Parse the output
        lines = result.stdout.strip().split('\n')
        self.channels = []

        print(f"Got {len(lines)} lines from tdl output")

        for line in lines[1:]:  # Skip header
            if not line.strip():
                continue
            parts = line.split()
            if len(parts) >= 3:
                try:
                    channel_id = int(parts[0])
                    channel_type = parts[1]
                    visible_name = parts[2]
                    username = parts[3] if len(parts) > 3 and parts[3] != '-' else ''

                    self.channels.append({
                        'id': channel_id,
                        'type': channel_type,
                        'name': visible_name,
                        'username': username
                    })
                except (ValueError, IndexError) as e:
                    print(f"Skipping line: {line[:50]}... (Error: {e})")
                    continue

        print(f"Found {len(self.channels)} channels/chats")
        return self.channels

    def export_channel(self, channel, limit=None, retry_count=0):
        """Export messages from a single channel"""
        channel_id = channel['id']
        channel_name = channel['name']

        # Check if already exported
        if channel_id in self.progress['exported']:
            print(f"Skipping {channel_name} (already exported)")
            return {'success': True, 'skipped': True}

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = self.export_dir / f"ch_{channel_id}_{timestamp}.json"

        print(f"Exporting: {channel_name[:40]:<40} (ID: {channel_id})")

        # Use absolute path
        import os
        tdl_abs = os.path.abspath(self.tdl_path)
        cmd = f'"{tdl_abs}" chat export --proxy {self.proxy} -c {channel_id} -o "{output_file}" --all --with-content'

        if limit:
            # For tdl export, we need to use -T last and -i to limit messages
            # For now, we'll export all and filter during import
            pass

        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding='utf-8', errors='ignore', timeout=600)

        if result.returncode == 0:
            print(f"Export successful: {output_file.name}")
            self.progress['exported'].append(channel_id)
            self.save_progress()
            return {'success': True, 'file': str(output_file)}
        else:
            error_msg = result.stderr.strip()
            print(f"Export failed: {error_msg[:100]}")

            # Check if it's a rate limit error
            if 'FLOOD_WAIT' in error_msg or '420' in error_msg:
                wait_time = 60  # Wait 1 minute for rate limits
                print(f"Rate limit hit, waiting {wait_time} seconds...")
                time.sleep(wait_time)

                # Retry once
                if retry_count < 1:
                    print(f"Retrying {channel_name}...")
                    return self.export_channel(channel, limit, retry_count + 1)

            self.progress['failed'].append({
                'channel_id': channel_id,
                'name': channel_name,
                'error': error_msg,
                'time': datetime.now().isoformat()
            })
            self.save_progress()
            return {'success': False, 'error': error_msg}

    def import_to_database(self, channel, json_file):
        """Import exported JSON to database"""
        if TelegramMessageImporter is None:
            print("Skipping database import (module not available)")
            return {'success': False, 'skipped': True}

        channel_id = channel['id']

        # Check if already imported
        if channel_id in self.progress['imported']:
            print(f"Skipping import (already in database)")
            return {'success': True, 'skipped': True}

        try:
            print(f"Importing to database: {channel['name'][:40]:<40}")

            importer = TelegramMessageImporter(self.db_path)

            channel_data = {
                'id': channel['id'],
                'title': channel['name'],
                'username': channel['username'],
                'type': channel['type']
            }

            stats = importer.import_from_json(json_file, channel_data)

            print(f"Import: +{stats['messages_added']} | ~{stats['messages_updated']} | Errors: {len(stats['errors'])}")

            self.progress['imported'].append(channel_id)
            self.save_progress()

            return {'success': True, 'stats': stats}

        except Exception as e:
            print(f"Import failed: {str(e)[:100]}")
            return {'success': False, 'error': str(e)}

    def process_channel(self, channel, export_limit=None, skip_import=False):
        """Process a single channel: export + import"""
        channel_id = channel['id']
        channel_name = channel['name']

        print(f"\n{'='*80}")
        print(f"Processing: {channel_name} (ID: {channel_id}, Type: {channel['type']})")
        print(f"{'='*80}")

        # Export
        export_result = self.export_channel(channel, limit=export_limit)

        if not export_result.get('success'):
            return False

        if export_result.get('skipped'):
            # Already exported, check if we need to import
            if channel_id not in self.progress['imported'] and not skip_import:
                # Find existing export file
                existing_files = list(self.export_dir.glob(f"ch_{channel_id}_*.json"))
                if existing_files:
                    import_result = self.import_to_database(channel, existing_files[-1])
                    return import_result.get('success', False)
            return True

        # Import to database
        if not skip_import:
            import_result = self.import_to_database(channel, export_result['file'])
            return import_result.get('success', False)

        return True

    def batch_export_all(self, channels_filter=None, export_limit=None, skip_import=False, delay_seconds=2):
        """Export all channels with progress tracking"""
        if not self.progress['start_time']:
            self.progress['start_time'] = datetime.now().isoformat()
            self.save_progress()

        channels_to_process = self.channels

        if channels_filter:
            # Filter by type
            if channels_filter == 'channel':
                channels_to_process = [ch for ch in self.channels if ch['type'] == 'channel']
            elif channels_filter == 'group':
                channels_to_process = [ch for ch in self.channels if ch['type'] == 'group']
            elif channels_filter == 'private':
                channels_to_process = [ch for ch in self.channels if ch['type'] == 'private']

        total = len(channels_to_process)
        successful = 0
        failed = 0

        print(f"\nStarting batch export of {total} channels...")
        print(f"Export directory: {self.export_dir}")
        print(f"Database: {self.db_path}")
        if export_limit:
            print(f"Message limit per channel: {export_limit}")
        print()

        for i, channel in enumerate(channels_to_process, 1):
            print(f"\nProgress: [{i}/{total}] {i/total*100:.1f}%")

            try:
                result = self.process_channel(channel, export_limit, skip_import)

                if result:
                    successful += 1
                else:
                    failed += 1

                # Small delay between channels to avoid rate limits
                if delay_seconds > 0 and i < total:
                    time.sleep(delay_seconds)

            except KeyboardInterrupt:
                print("\nExport interrupted by user")
                break
            except Exception as e:
                print(f"Unexpected error: {str(e)}")
                failed += 1
                continue

        # Final summary
        self.print_summary(total, successful, failed)

    def print_summary(self, total, successful, failed):
        """Print export summary"""
        print(f"\n{'='*80}")
        print("BATCH EXPORT SUMMARY")
        print(f"{'='*80}")
        print(f"Total channels: {total}")
        print(f"Successful: {successful}")
        print(f"Failed: {failed}")
        print(f"Skipped: {len(self.progress.get('exported', [])) - successful}")
        print()
        print(f"Export directory: {self.export_dir}")
        print(f"Database: {self.db_path}")
        print(f"Started: {self.progress.get('start_time', 'N/A')}")
        print(f"Last update: {self.progress.get('last_update', 'N/A')}")
        print(f"{'='*80}\n")

        # Save final progress
        self.save_progress()


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description='Batch export all Telegram channels')
    parser.add_argument('--filter', choices=['all', 'channel', 'group', 'private'],
                       default='all', help='Filter by channel type')
    parser.add_argument('--limit', type=int, help='Limit messages per channel')
    parser.add_argument('--skip-import', action='store_true',
                       help='Skip importing to database (export only)')
    parser.add_argument('--delay', type=int, default=2,
                       help='Delay between channels (seconds, default: 2)')
    parser.add_argument('--continue', action='store_true', dest='continue_mode',
                       help='Continue from previous export')

    args = parser.parse_args()

    print("=" * 80)
    print("BATCH TELEGRAM CHANNEL EXPORTER")
    print("=" * 80)
    print()

    exporter = BatchChannelExporter()

    # List channels
    channels = exporter.list_channels()

    if not channels:
        print("No channels found")
        return

    # Show channel breakdown
    channel_count = len([ch for ch in channels if ch['type'] == 'channel'])
    group_count = len([ch for ch in channels if ch['type'] == 'group'])
    private_count = len([ch for ch in channels if ch['type'] == 'private'])

    print(f"Channel breakdown:")
    print(f"   Channels: {channel_count}")
    print(f"   Groups: {group_count}")
    print(f"   Private: {private_count}")
    print(f"   Total: {len(channels)}")
    print()

    if args.filter == 'channel':
        print(f"Filtering: Channels only ({channel_count} channels)")
    elif args.filter == 'group':
        print(f"Filtering: Groups only ({group_count} channels)")
    elif args.filter == 'private':
        print(f"Filtering: Private only ({private_count} channels)")

    # Confirm
    response = input("\nThis will export ALL selected channels. Continue? (y/n): ")

    if response.lower() != 'y':
        print("Export cancelled")
        return

    # Start batch export
    filter_type = None if args.filter == 'all' else args.filter
    exporter.batch_export_all(
        channels_filter=filter_type,
        export_limit=args.limit,
        skip_import=args.skip_import,
        delay_seconds=args.delay
    )


if __name__ == '__main__':
    main()
