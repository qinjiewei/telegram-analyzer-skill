#!/usr/bin/env python3
"""
Telegram Channel Exporter - Interactive tool
Select and export messages from your Telegram channels
"""

import subprocess
import json
import sqlite3
import os
import sys
from datetime import datetime
from pathlib import Path

class TelegramChannelExporter:
    def __init__(self, tdl_path="tdl.exe", proxy="socks5://127.0.0.1:10808"):
        self.tdl_path = tdl_path
        self.proxy = proxy
        self.channels = []

    def list_channels(self):
        """List all channels using tdl"""
        print("📡 Fetching your Telegram channels...")
        cmd = f'{self.tdl_path} chat ls --proxy {self.proxy}'
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)

        if result.returncode != 0:
            print(f"❌ Error: {result.stderr}")
            return []

        # Parse the output
        lines = result.stdout.strip().split('\n')
        self.channels = []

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
                except (ValueError, IndexError):
                    continue

        return self.channels

    def display_channels(self, filter_type=None):
        """Display channels in a formatted way"""
        if not self.channels:
            print("❌ No channels found")
            return

        print(f"\n📊 Found {len(self.channels)} channels/chats:\n")

        # Group by type
        by_type = {'channel': [], 'group': [], 'private': []}
        for ch in self.channels:
            if ch['type'] in by_type:
                by_type[ch['type']].append(ch)

        for type_name, channels in by_type.items():
            if channels and (filter_type is None or filter_type == type_name):
                print(f"=== {type_name.upper()}S ({len(channels)}) ===")
                for i, ch in enumerate(channels[:20], 1):  # Show first 20 of each type
                    username_display = f"@{ch['username']}" if ch['username'] else "no username"
                    print(f"  {i:3d}. {ch['name'][:40]:<40} | {username_display:<20} | ID: {ch['id']}")
                if len(channels) > 20:
                    print(f"  ... and {len(channels) - 20} more {type_name}s")
                print()

    def export_channel(self, channel_id, output_file=None, limit=None):
        """Export messages from a channel"""
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"export_{channel_id}_{timestamp}.json"

        print(f"📥 Exporting messages from channel {channel_id}...")

        cmd = f'{self.tdl_path} chat export --proxy {self.proxy} -t {channel_id} -o {output_file} --format json'

        if limit:
            cmd += f" -l {limit}"

        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=300)

        if result.returncode == 0:
            print(f"✅ Export successful: {output_file}")
            return {'success': True, 'file': output_file}
        else:
            print(f"❌ Export failed: {result.stderr}")
            return {'success': False, 'error': result.stderr}

    def batch_export_channels(self, channel_ids, limit_per_channel=None):
        """Export multiple channels"""
        results = []

        print(f"📦 Starting batch export of {len(channel_ids)} channels...")

        for i, channel_id in enumerate(channel_ids, 1):
            print(f"\n[{i}/{len(channel_ids)}] Exporting channel {channel_id}...")
            result = self.export_channel(channel_id, limit=limit_per_channel)
            results.append({
                'channel_id': channel_id,
                'result': result
            })

        # Summary
        successful = sum(1 for r in results if r['result']['success'])
        print(f"\n📊 Batch export completed: {successful}/{len(channel_ids)} successful")

        return results


def interactive_mode():
    """Interactive mode for channel selection and export"""
    print("=" * 60)
    print("📱 Telegram Channel Exporter")
    print("=" * 60)

    exporter = TelegramChannelExporter()

    # List channels
    channels = exporter.list_channels()

    if not channels:
        print("❌ No channels found. Please check your login.")
        return

    while True:
        print("\n" + "=" * 60)
        print("Main Menu:")
        print("  1. List all channels")
        print("  2. List channels only")
        print("  3. List groups only")
        print("  4. Export single channel")
        print("  5. Export multiple channels (batch)")
        print("  6. Search channels by name")
        print("  7. Exit")
        print("=" * 60)

        choice = input("\nSelect option (1-7): ").strip()

        if choice == '1':
            exporter.display_channels()

        elif choice == '2':
            exporter.display_channels(filter_type='channel')

        elif choice == '3':
            exporter.display_channels(filter_type='group')

        elif choice == '4':
            # Export single channel
            try:
                channel_index = int(input("Enter channel number from list: ")) - 1
                if 0 <= channel_index < len(exporter.channels):
                    channel = exporter.channels[channel_index]
                    print(f"\nSelected: {channel['name']} (ID: {channel['id']})")

                    limit = input("Enter message limit (press Enter for all): ").strip()
                    limit = int(limit) if limit else None

                    result = exporter.export_channel(channel['id'], limit=limit)
                    if result['success']:
                        # Ask if user wants to import to database
                        import_now = input("Import to database now? (y/n): ").strip().lower()
                        if import_now == 'y':
                            import_to_database(result['file'], channel)
                else:
                    print("❌ Invalid channel number")
            except ValueError:
                print("❌ Please enter a valid number")

        elif choice == '5':
            # Batch export
            print("\nEnter channel IDs (separated by spaces, or 'all' for all channels):")
            selection = input("> ").strip()

            if selection.lower() == 'all':
                selected_ids = [ch['id'] for ch in exporter.channels]
            else:
                try:
                    selected_ids = [int(id.strip()) for id in selection.split()]
                except ValueError:
                    print("❌ Invalid channel IDs")
                    continue

            limit = input("Enter message limit per channel (press Enter for all): ").strip()
            limit = int(limit) if limit else None

            confirm = input(f"Export {len(selected_ids)} channels? (y/n): ").strip().lower()
            if confirm == 'y':
                results = exporter.batch_export_channels(selected_ids, limit_per_channel=limit)

                # Ask about importing all
                import_all = input("Import all successful exports to database? (y/n): ").strip().lower()
                if import_all == 'y':
                    for r in results:
                        if r['result']['success']:
                            channel = next((ch for ch in exporter.channels if ch['id'] == r['channel_id']), None)
                            if channel:
                                import_to_database(r['result']['file'], channel)

        elif choice == '6':
            # Search channels
            keyword = input("Enter search keyword: ").strip().lower()
            matching = [ch for ch in exporter.channels if keyword in ch['name'].lower()]

            if matching:
                print(f"\n🔍 Found {len(matching)} matching channels:")
                for i, ch in enumerate(matching, 1):
                    print(f"  {i}. {ch['name']:<40} | @{ch['username'] if ch['username'] else 'no username':<20} | ID: {ch['id']}")

                action = input("\nExport matching channels? (y/n): ").strip().lower()
                if action == 'y':
                    results = exporter.batch_export_channels([ch['id'] for ch in matching])
            else:
                print("❌ No matching channels found")

        elif choice == '7':
            print("👋 Goodbye!")
            break

        else:
            print("❌ Invalid option")


def import_to_database(json_file, channel_info):
    """Import exported JSON to database"""
    try:
        from telegram_importer import TelegramMessageImporter

        print(f"\n📊 Importing {json_file} to database...")
        importer = TelegramMessageImporter()

        channel_data = {
            'id': channel_info['id'],
            'title': channel_info['name'],
            'username': channel_info['username'],
            'type': channel_info['type']
        }

        stats = importer.import_from_json(json_file, channel_data)
        print(f"✅ Import completed:")
        print(f"   - Added: {stats['messages_added']} messages")
        print(f"   - Updated: {stats['messages_updated']} messages")
        if stats['errors']:
            print(f"   - Errors: {len(stats['errors'])}")

        return stats
    except Exception as e:
        print(f"❌ Import failed: {str(e)}")
        return None


def main():
    """Main entry point"""
    if len(sys.argv) > 1:
        # Command line mode
        command = sys.argv[1]
        exporter = TelegramChannelExporter()

        if command == 'list':
            channels = exporter.list_channels()
            exporter.display_channels()

        elif command == 'export':
            if len(sys.argv) < 3:
                print("Usage: python export_channels.py export <channel_id> [output_file]")
                return

            channel_id = int(sys.argv[2])
            output_file = sys.argv[3] if len(sys.argv) > 3 else None
            result = exporter.export_channel(channel_id, output_file)
            print(json.dumps(result, indent=2))

        else:
            print(f"Unknown command: {command}")
            print("Available commands: list, export")
    else:
        # Interactive mode
        interactive_mode()


if __name__ == '__main__':
    main()
