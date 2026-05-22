"""
WhatsApp notifier.
Supports three providers:
  - callmebot  : free personal use, sends to yourself only
  - twilio     : Twilio WhatsApp Sandbox / production
  - meta       : WhatsApp Business Cloud API (Meta direct)
"""

import logging
import urllib.parse
import aiohttp


PRIORITY_EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟢"}


class WhatsAppNotifier:
    name = "whatsapp"

    def __init__(self, config: dict, logger: logging.Logger) -> None:
        self.cfg = config["notifications"]["whatsapp"]
        self.logger = logger
        self.provider = self.cfg.get("provider", "callmebot").lower()

    async def send(self, channel: str, sender: str, message: str, ai_result: dict) -> None:
        text = self._format_message(channel, sender, ai_result)
        if self.provider == "callmebot":
            await self._send_callmebot(text)
        elif self.provider == "twilio":
            await self._send_twilio(text)
        elif self.provider == "meta":
            await self._send_meta(text)
        else:
            raise ValueError(f"Unknown WhatsApp provider: {self.provider}")

    # ------------------------------------------------------------------ #

    def _format_message(self, channel: str, sender: str, ai_result: dict) -> str:
        priority = ai_result.get("priority", "low")
        emoji = PRIORITY_EMOJI.get(priority, "⚪")
        summary = ai_result.get("summary", "No summary available")
        tags = " ".join(f"#{t}" for t in ai_result.get("tags", []))
        return (
            f"{emoji} *TG Alert [{priority.upper()}]*\n"
            f"📢 Channel: {channel}\n"
            f"👤 Sender: {sender}\n"
            f"💡 {summary}\n"
            f"{tags}"
        ).strip()

    # ------------------------------------------------------------------ #
    #  CallMeBot
    # ------------------------------------------------------------------ #
    async def _send_callmebot(self, text: str) -> None:
        phone = self.cfg["phone"]
        api_key = self.cfg["api_key"]
        encoded = urllib.parse.quote(text)
        url = f"https://api.callmebot.com/whatsapp.php?phone={phone}&text={encoded}&apikey={api_key}"

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                body = await resp.text()
                if resp.status != 200 or "Message queued" not in body:
                    raise RuntimeError(f"CallMeBot error {resp.status}: {body[:200]}")

        self.logger.info(f"📱 WhatsApp (CallMeBot) sent → {phone}")

    # ------------------------------------------------------------------ #
    #  Twilio
    # ------------------------------------------------------------------ #
    async def _send_twilio(self, text: str) -> None:
        import base64
        account_sid = self.cfg["account_sid"]
        auth_token = self.cfg["auth_token"]
        credentials = base64.b64encode(f"{account_sid}:{auth_token}".encode()).decode()

        url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
        payload = {
            "From": self.cfg["from_number"],
            "To": self.cfg["to_number"],
            "Body": text,
        }
        headers = {"Authorization": f"Basic {credentials}"}

        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=payload, headers=headers) as resp:
                data = await resp.json()
                if resp.status not in (200, 201):
                    raise RuntimeError(f"Twilio error {resp.status}: {data}")

        self.logger.info(f"📱 WhatsApp (Twilio) sent → {self.cfg['to_number']}")

    # ------------------------------------------------------------------ #
    #  Meta WhatsApp Cloud API
    # ------------------------------------------------------------------ #
    async def _send_meta(self, text: str) -> None:
        phone_number_id = self.cfg["phone_number_id"]
        access_token = self.cfg["access_token"]
        recipient = self.cfg["recipient_number"]

        url = f"https://graph.facebook.com/v19.0/{phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {"body": text},
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=payload, headers=headers) as resp:
                data = await resp.json()
                if resp.status != 200:
                    raise RuntimeError(f"Meta WA error {resp.status}: {data}")

        self.logger.info(f"📱 WhatsApp (Meta Cloud API) sent → {recipient}")
