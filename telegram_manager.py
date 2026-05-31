#!/usr/bin/env python3
"""
Telegram Channel Manager - Main automation script
Handles login, channel listing, message export, and summarization
"""

import os
import sys
import json
import subprocess
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
import time

class TelegramManager:
    """Main manager class for Telegram operations"""

    def __init__(self, tdl_path="tdl.exe", db_path="telegram_messages.db", proxy="http://127.0.0.1:10809"):
        """Initialize the manager"""
        self.tdl_path = tdl_path
        self.db_path = db_path
        self.proxy = proxy
        self.ensure_database()

    def ensure_database(self):
        """Ensure database exists and has proper schema"""
        if not os.path.exists(self.db_path):
            print("Creating database...")
            with open('telegram_messages.sql', 'r') as f:
                schema = f.read()
            conn = sqlite3.connect(self.db_path)
            conn.executescript(schema)
            conn.commit()
            conn.close()
            print("✓ Database created")

    def run_tdl(self, command: str, timeout=300) -> dict:
        """Run tdl command and return result"""
        cmd = f"{self.tdl_path} {command} --proxy {self.proxy}"
        print(f"Running: {cmd}")

        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout
            )

            return {
                'success': result.returncode == 0,
                'stdout': result.stdout,
                'stderr': result.stderr,
                'returncode': result.returncode
            }
        except subprocess.TimeoutExpired:
            return {'success': False, 'error': 'Command timed out'}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def check_login(self) -> bool:
        """Check if already logged in"""
        result = self.run_tdl("me", timeout=30)
        return result['success']

    def export_channel_messages(self, channel_link: str, output_file: str = None) -> dict:
        """
        Export messages from a channel using tdl export

        Args:
            channel_link: Channel link or username (e.g., https://t.me/channelname or @channelname)
            output_file: Output JSON file path

        Returns:
            Result dictionary
        """
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"export_{timestamp}.json"

        # Clean channel link
        channel_id = channel_link
        if channel_link.startswith("https://t.me/"):
            channel_id = channel_link.replace("https://t.me/", "")
        elif channel_link.startswith("@"):
            channel_id = channel_id.replace("@", "")

        # Use tdl export command
        cmd = f"export -t '{channel_id}' -o '{output_file}' --format json"

        print(f"Exporting messages from {channel_id}...")
        result = self.run_tdl(cmd, timeout=600)

        if result['success']:
            print(f"✓ Export completed: {output_file}")
            return {
                'success': True,
                'output_file': output_file,
                'channel_id': channel_id
            }
        else:
            print(f"✗ Export failed: {result.get('stderr', result.get('error', 'Unknown error'))}")
            return {
                'success': False,
                'error': result.get('stderr', result.get('error', 'Unknown error'))
            }

    def list_dialogs(self, limit: int = 100) -> list:
        """List all dialogs/channels"""
        # Use tdl to get dialog list - this may require specific tdl commands
        # For now, we'll create a placeholder
        print("Listing dialogs...")
        # This functionality depends on tdl's specific commands
        # You may need to implement this based on tdl's CLI capabilities
        return []

    def import_export_to_database(self, json_file: str, channel_info: dict) -> dict:
        """Import exported JSON file into database"""
        print(f"Importing {json_file} into database...")

        # Use the importer we created earlier
        try:
            from telegram_importer import TelegramMessageImporter
            importer = TelegramMessageImporter(self.db_path)
            stats = importer.import_from_json(json_file, channel_info)
            print(f"✓ Import completed: {stats['messages_added']} added, {stats['messages_updated']} updated")
            return stats
        except Exception as e:
            print(f"✗ Import failed: {str(e)}")
            return {'success': False, 'error': str(e)}

    def generate_summary(self, channel_id: int, days: int = 7) -> dict:
        """Generate summary for channel"""
        print(f"Generating {days}-day summary for channel {channel_id}...")

        try:
            from telegram_importer import ChatSummarizer
            summarizer = ChatSummarizer(self.db_path)
            summary = summarizer.generate_channel_summary(channel_id, days)
            print(f"✓ Summary generated")
            return summary
        except Exception as e:
            print(f"✗ Summary generation failed: {str(e)}")
            return {'success': False, 'error': str(e)}


def interactive_mode():
    """Interactive mode for user operations"""
    print("=" * 60)
    print("Telegram Channel Manager")
    print("=" * 60)

    manager = TelegramManager()

    # Check login status
    print("\nChecking login status...")
    if manager.check_login():
        print("✓ Already logged in")
    else:
        print("⚠ Not logged in. Please login first:")
        print("  Option 1: Run 'tdl_login.bat' and scan QR code")
        print("  Option 2: Run manually: tdl.exe login --type qr --proxy http://127.0.0.1:10809")
        return

    while True:
        print("\n" + "=" * 60)
        print("Main Menu:")
        print("  1. Export channel messages")
        print("  2. Import export to database")
        print("  3. Generate summary")
        print("  4. View statistics")
        print("  5. Exit")
        print("=" * 60)

        choice = input("\nSelect option (1-5): ").strip()

        if choice == '1':
            # Export channel messages
            channel = input("Enter channel link/username (e.g., @channelname): ").strip()
            if not channel:
                print("❌ Channel cannot be empty")
                continue

            result = manager.export_channel_messages(channel)
            if result['success']:
                print(f"✓ Export saved to: {result['output_file']}")

                # Ask if user wants to import immediately
                import_now = input("Import to database now? (y/n): ").strip().lower()
                if import_now == 'y':
                    channel_info = {
                        'id': int(input("Enter channel ID: ")),
                        'title': input("Enter channel title: "),
                        'type': 'channel'
                    }
                    manager.import_export_to_database(result['output_file'], channel_info)

        elif choice == '2':
            # Import export to database
            json_file = input("Enter JSON file path: ").strip()
            if not os.path.exists(json_file):
                print(f"❌ File not found: {json_file}")
                continue

            channel_info = {
                'id': int(input("Enter channel ID: ")),
                'title': input("Enter channel title: "),
                'type': 'channel'
            }

            manager.import_export_to_database(json_file, channel_info)

        elif choice == '3':
            # Generate summary
            channel_id = input("Enter channel ID: ").strip()
            if not channel_id.isdigit():
                print("❌ Invalid channel ID")
                continue

            days = input("Enter number of days (default 7): ").strip()
            days = int(days) if days else 7

            manager.generate_summary(int(channel_id), days)

        elif choice == '4':
            # View statistics
            from telegram_importer import TelegramMessageImporter
            importer = TelegramMessageImporter()
            channels = importer.get_channels()

            print("\n📊 Database Statistics:")
            print(f"  Total channels: {len(channels)}")
            print(f"  Total messages: {importer.get_message_count()}")

            print("\nChannels:")
            for ch in channels:
                count = importer.get_message_count(ch['channel_id'])
                print(f"  • {ch['channel_title']}: {count} messages")

        elif choice == '5':
            print("Goodbye!")
            break

        else:
            print("❌ Invalid option")


def main():
    """Main entry point"""
    if len(sys.argv) > 1:
        # Command line mode
        command = sys.argv[1]

        manager = TelegramManager()

        if command == 'export':
            if len(sys.argv) < 3:
                print("Usage: python telegram_manager.py export <channel_link> [output_file]")
                return

            channel = sys.argv[2]
            output = sys.argv[3] if len(sys.argv) > 3 else None
            result = manager.export_channel_messages(channel, output)
            print(json.dumps(result, indent=2))

        elif command == 'import':
            if len(sys.argv) < 4:
                print("Usage: python telegram_manager.py import <json_file> <channel_id> <channel_title>")
                return

            json_file = sys.argv[2]
            channel_info = {
                'id': int(sys.argv[3]),
                'title': sys.argv[4],
                'type': 'channel'
            }
            result = manager.import_export_to_database(json_file, channel_info)
            print(json.dumps(result, indent=2))

        elif command == 'summary':
            if len(sys.argv) < 3:
                print("Usage: python telegram_manager.py summary <channel_id> [days]")
                return

            channel_id = int(sys.argv[2])
            days = int(sys.argv[3]) if len(sys.argv) > 3 else 7
            result = manager.generate_summary(channel_id, days)
            print(json.dumps(result, indent=2, ensure_ascii=False))

        else:
            print(f"Unknown command: {command}")
            print("Available commands: export, import, summary")

    else:
        # Interactive mode
        interactive_mode()


if __name__ == '__main__':
    main()
