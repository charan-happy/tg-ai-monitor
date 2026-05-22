#!/usr/bin/env python3
"""
Helper: prints all Telegram dialogs (groups/channels) with their chat IDs.
Run this once to find the numeric IDs for private groups/channels.

Usage:
    python scripts/get_chat_ids.py --config config/config.yaml
"""

import asyncio
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from telethon import TelegramClient
from src.utils.config import load_config


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/config.yaml")
    args = parser.parse_args()

    config = load_config(Path(args.config))
    tg = config["telegram"]

    client = TelegramClient(tg["session_name"], int(tg["api_id"]), tg["api_hash"])
    await client.start(phone=tg["phone"])

    print(f"\n{'='*60}")
    print(f"{'TYPE':<12} {'ID':<20} {'USERNAME':<25} TITLE")
    print(f"{'='*60}")

    async for dialog in client.iter_dialogs():
        entity = dialog.entity
        entity_type = type(entity).__name__
        username = getattr(entity, "username", None) or "—"
        chat_id = entity.id
        title = dialog.name or "—"
        print(f"{entity_type:<12} {chat_id:<20} {('@'+username if username != '—' else username):<25} {title}")

    await client.disconnect()
    print(f"\n✅ Use the ID or @username in your config.yaml channels list.")


if __name__ == "__main__":
    asyncio.run(main())
