# 🤖 TG-AI-Monitor

**Real-time Telegram channel/group monitor with AI analysis → WhatsApp + Gmail alerts**

```
Telegram Channels/Groups
        │
        ▼
 Telethon Listener (MTProto userbot)
        │
        ▼
 AI Engine (Gemini Flash / GPT-4o-mini / Ollama)
   └── Custom prompt evaluation per message
        │
     ┌──┴──┐
     ▼     ▼
  Gmail  WhatsApp
 (SMTP)  (CallMeBot / WA Cloud API)
        │
        ▼
   SQLite audit log
```

## Features
- ✅ Monitor multiple Telegram channels/groups simultaneously (read-only)
- ✅ Custom AI prompts — describe what you want in plain English
- ✅ Real-time WhatsApp + Gmail notifications
- ✅ SQLite audit trail with full message history
- ✅ YAML-based config — no code changes needed to add channels or change prompts
- ✅ Systemd service for 24/7 uptime on Oracle Free Tier
- ✅ Graceful reconnect on network drops
- ✅ Alert deduplication (no duplicate pings)

## Cost
| Component | Cost |
|---|---|
| Oracle Cloud Free Tier VM | ₹0 |
| Gemini 1.5 Flash (1M tokens/day free) | ₹0 |
| CallMeBot WhatsApp | ₹0 |
| Gmail SMTP | ₹0 |
| **Total** | **₹0/month** |

## Quick Start
See [INSTRUCTIONS.md](INSTRUCTIONS.md) for the complete step-by-step guide.
