"""
Gmail notifier — sends alert emails via SMTP with App Password.
"""

import logging
import smtplib
import asyncio
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime


PRIORITY_EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟢"}


class GmailNotifier:
    name = "gmail"

    def __init__(self, config: dict, logger: logging.Logger) -> None:
        self.cfg = config["notifications"]["gmail"]
        self.logger = logger

    async def send(self, channel: str, sender: str, message: str, ai_result: dict) -> None:
        # Run blocking SMTP in executor so we don't block the event loop
        await asyncio.get_event_loop().run_in_executor(
            None, self._send_sync, channel, sender, message, ai_result
        )

    def _send_sync(self, channel: str, sender: str, message: str, ai_result: dict) -> None:
        priority = ai_result.get("priority", "low")
        emoji = PRIORITY_EMOJI.get(priority, "⚪")
        summary = ai_result.get("summary", "No summary")
        tags = ", ".join(ai_result.get("tags", []))
        reason = ai_result.get("reason", "")
        now = datetime.now().strftime("%d %b %Y %H:%M:%S")

        subject = f"{emoji} [{priority.upper()}] Telegram Alert — {channel}"

        html = f"""
<html><body style="font-family: sans-serif; max-width: 600px; margin: auto;">
  <div style="background:#1a1a2e;padding:16px;border-radius:8px 8px 0 0;">
    <h2 style="color:#e94560;margin:0;">🤖 TG-AI-Monitor Alert</h2>
    <p style="color:#aaa;margin:4px 0 0;">{now}</p>
  </div>
  <div style="border:1px solid #ddd;border-top:none;padding:16px;border-radius:0 0 8px 8px;">
    <table style="width:100%;border-collapse:collapse;">
      <tr><td style="padding:6px;color:#666;width:120px;">Channel</td>
          <td style="padding:6px;font-weight:bold;">{channel}</td></tr>
      <tr><td style="padding:6px;color:#666;">Sender</td>
          <td style="padding:6px;">{sender}</td></tr>
      <tr><td style="padding:6px;color:#666;">Priority</td>
          <td style="padding:6px;">{emoji} {priority.upper()}</td></tr>
      <tr><td style="padding:6px;color:#666;">Summary</td>
          <td style="padding:6px;font-style:italic;">{summary}</td></tr>
      <tr><td style="padding:6px;color:#666;">Tags</td>
          <td style="padding:6px;">{tags or "—"}</td></tr>
      <tr><td style="padding:6px;color:#666;">Reason</td>
          <td style="padding:6px;">{reason}</td></tr>
    </table>
    <hr style="border:none;border-top:1px solid #eee;margin:16px 0;">
    <p style="color:#333;font-size:14px;margin:0 0 4px;font-weight:bold;">Original Message:</p>
    <div style="background:#f5f5f5;padding:12px;border-radius:6px;font-size:13px;
                white-space:pre-wrap;word-break:break-word;">{message[:2000]}</div>
  </div>
</body></html>
"""

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self.cfg["sender_email"]
        msg["To"] = self.cfg["recipient_email"]
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP(self.cfg["smtp_host"], self.cfg["smtp_port"]) as server:
            server.ehlo()
            server.starttls()
            server.login(self.cfg["sender_email"], self.cfg["app_password"])
            server.sendmail(
                self.cfg["sender_email"],
                self.cfg["recipient_email"],
                msg.as_string(),
            )

        self.logger.info(f"📧 Gmail alert sent → {self.cfg['recipient_email']}")
