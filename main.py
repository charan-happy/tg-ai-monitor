#!/usr/bin/env python3
"""
TG-AI-Monitor — entry point
Usage: python main.py [--config path/to/config.yaml]
"""

import asyncio
import argparse
import sys
from pathlib import Path

from src.utils.config import load_config
from src.utils.logger import setup_logger
from src.utils.database import init_db
from src.listener.telegram_client import TelegramMonitor


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="TG-AI-Monitor")
    parser.add_argument(
        "--config",
        default="config/config.yaml",
        help="Path to config.yaml (default: config/config.yaml)",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    config_path = Path(args.config)

    if not config_path.exists():
        print(
            f"[ERROR] Config file not found: {config_path}\n"
            f"  Copy config/config.example.yaml → config/config.yaml and fill in your values."
        )
        sys.exit(1)

    config = load_config(config_path)
    logger = setup_logger(config)
    await init_db(config)

    logger.info("🚀 TG-AI-Monitor starting...")
    logger.info(f"   Monitoring {len(config['channels'])} channel(s)")
    logger.info(f"   AI provider : {config['ai']['provider']} / {config['ai']['model']}")
    logger.info(f"   Gmail       : {'✅' if config['notifications']['gmail']['enabled'] else '❌'}")
    logger.info(f"   WhatsApp    : {'✅' if config['notifications']['whatsapp']['enabled'] else '❌'}")

    monitor = TelegramMonitor(config, logger)
    await monitor.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[INFO] Stopped by user.")
