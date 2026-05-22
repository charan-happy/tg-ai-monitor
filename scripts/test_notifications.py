#!/usr/bin/env python3
"""
Test script — sends a sample alert via all enabled notifiers.
Run this BEFORE starting the monitor to verify credentials.

Usage:
    python scripts/test_notifications.py --config config/config.yaml
"""

import asyncio
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config import load_config
from src.utils.logger import setup_logger
from src.notifiers.dispatcher import NotificationDispatcher


SAMPLE_AI_RESULT = {
    "alert": True,
    "priority": "high",
    "summary": "TEST — Senior DevOps Engineer role at a Bangalore startup (₹40L+)",
    "reason": "Matches DevOps + high salary + startup criteria",
    "tags": ["devops", "hiring", "bangalore", "aws"],
}


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/config.yaml")
    args = parser.parse_args()

    config = load_config(Path(args.config))
    logger = setup_logger(config)
    dispatcher = NotificationDispatcher(config, logger)

    print("\n📤 Sending test notification via all enabled channels...\n")
    delivered = await dispatcher.send(
        channel="@test_channel",
        sender="Test User",
        message="🚀 We're hiring a Senior DevOps Engineer! 5+ years experience with AWS/K8s. "
                "Remote-first, ₹40–60 LPA. DM @recruiter or apply at careers.example.com",
        ai_result=SAMPLE_AI_RESULT,
    )

    if delivered:
        print(f"\n✅ Successfully delivered via: {', '.join(delivered)}")
    else:
        print("\n❌ No notifications were delivered. Check your config and credentials.")


if __name__ == "__main__":
    asyncio.run(main())
