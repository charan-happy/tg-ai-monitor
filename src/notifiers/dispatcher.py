"""
Notification dispatcher — fans alerts to all enabled notifiers.
Returns a list of notifier names that successfully delivered.
"""

import logging
from src.notifiers.gmail import GmailNotifier
from src.notifiers.whatsapp import WhatsAppNotifier


class NotificationDispatcher:
    def __init__(self, config: dict, logger: logging.Logger) -> None:
        self.notifiers = []

        if config["notifications"]["gmail"]["enabled"]:
            self.notifiers.append(GmailNotifier(config, logger))

        if config["notifications"]["whatsapp"]["enabled"]:
            self.notifiers.append(WhatsAppNotifier(config, logger))

        if not self.notifiers:
            logger.warning("⚠️  No notification channels are enabled in config.")

    async def send(self, channel: str, sender: str, message: str, ai_result: dict) -> list:
        delivered = []
        for notifier in self.notifiers:
            try:
                await notifier.send(channel=channel, sender=sender,
                                    message=message, ai_result=ai_result)
                delivered.append(notifier.name)
            except Exception as exc:
                import logging as _log
                _log.getLogger("tg_monitor").error(
                    f"Notifier {notifier.name} failed: {exc}", exc_info=True
                )
        return delivered
