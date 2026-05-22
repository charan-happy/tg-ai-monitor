"""
Telegram MTProto userbot listener.
Joins configured channels (read-only subscriber) and fans
every new message through the AI engine → notifiers pipeline.
"""

import asyncio
import logging
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError

from src.ai.engine import AIEngine
from src.notifiers.dispatcher import NotificationDispatcher
from src.utils.database import make_hash, is_duplicate, save_message, log_alert


class TelegramMonitor:
    def __init__(self, config: dict, logger: logging.Logger) -> None:
        self.config = config
        self.logger = logger
        self.ai = AIEngine(config, logger)
        self.dispatcher = NotificationDispatcher(config, logger)

        tg = config["telegram"]
        self.client = TelegramClient(
            tg["session_name"],
            int(tg["api_id"]),
            tg["api_hash"],
        )

        self._rate_semaphore = asyncio.Semaphore(
            config["settings"].get("rate_limit_per_second", 2)
        )

    async def run(self) -> None:
        await self.client.start(phone=self.config["telegram"]["phone"])
        self.logger.info("✅ Telegram session authenticated.")

        channels = self.config["channels"]
        self.logger.info(f"📡 Subscribing to: {channels}")

        @self.client.on(events.NewMessage(chats=channels))
        async def handle(event: events.NewMessage.Event) -> None:
            await self._process(event)

        self.logger.info("👂 Listening for new messages... (Ctrl+C to stop)")
        await self.client.run_until_disconnected()

    async def _process(self, event: events.NewMessage.Event) -> None:
        async with self._rate_semaphore:
            try:
                message_text = event.raw_text or ""
                if not message_text.strip():
                    return  # Skip media-only messages

                # Resolve channel name
                chat = await event.get_chat()
                channel = getattr(chat, "username", None) or str(chat.id)
                channel_title = getattr(chat, "title", channel)

                # Resolve sender name
                sender = await event.get_sender()
                sender_name = "Unknown"
                if sender:
                    fname = getattr(sender, "first_name", "") or ""
                    lname = getattr(sender, "last_name", "") or ""
                    uname = getattr(sender, "username", "") or ""
                    sender_name = f"{fname} {lname}".strip() or uname or str(sender.id)

                msg_hash = make_hash(channel, message_text)
                self.logger.debug(f"📨 [{channel_title}] {sender_name}: {message_text[:80]}...")

                # AI evaluation
                ai_result = await self.ai.evaluate(
                    channel=channel_title,
                    sender=sender_name,
                    message=message_text,
                )

                should_alert = (
                    ai_result.get("alert", False)
                    and self._meets_threshold(ai_result.get("priority", "low"))
                )

                # Deduplication check
                if should_alert and await is_duplicate(self.config, msg_hash):
                    self.logger.info(f"⏭  Duplicate suppressed [{channel_title}]")
                    should_alert = False

                # Persist to DB
                await save_message(
                    self.config, channel_title, sender_name,
                    message_text, msg_hash, should_alert, ai_result,
                )

                if should_alert:
                    self.logger.info(
                        f"🚨 ALERT [{ai_result['priority'].upper()}] "
                        f"[{channel_title}] {ai_result.get('summary', '')}"
                    )
                    notifiers_used = await self.dispatcher.send(
                        channel=channel_title,
                        sender=sender_name,
                        message=message_text,
                        ai_result=ai_result,
                    )
                    await log_alert(
                        self.config, msg_hash, channel_title,
                        notifiers_used,
                        ai_result.get("priority"),
                        ai_result.get("summary"),
                    )
                else:
                    self.logger.debug(
                        f"✅ No alert [{channel_title}] "
                        f"reason: {ai_result.get('reason', 'n/a')}"
                    )

            except FloodWaitError as e:
                self.logger.warning(f"⚠️  Telegram FloodWait: sleeping {e.seconds}s")
                await asyncio.sleep(e.seconds)
            except Exception as exc:
                self.logger.error(f"❌ Error processing message: {exc}", exc_info=True)

    def _meets_threshold(self, priority: str) -> bool:
        order = {"low": 0, "medium": 1, "high": 2}
        threshold = self.config["ai"].get("alert_threshold", "medium")
        return order.get(priority, 0) >= order.get(threshold, 1)
