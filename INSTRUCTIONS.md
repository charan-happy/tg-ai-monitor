# TG-AI-Monitor — Complete Setup Instructions

> Follow these steps **in order**. Total time: ~45 minutes.
> Zero cost using Oracle Free Tier + Gemini Flash + CallMeBot.

---

## System Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│  Oracle Cloud Free Tier VM (Ubuntu 22.04, Always Free)             │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  systemd service: tg-ai-monitor                              │  │
│  │                                                              │  │
│  │  main.py                                                     │  │
│  │    │                                                         │  │
│  │    ▼                                                         │  │
│  │  TelegramMonitor (Telethon MTProto userbot)                  │  │
│  │    │  events.NewMessage(chats=[N channels])                  │  │
│  │    │  Read-only: no send/post permissions used               │  │
│  │    │                                                         │  │
│  │    ▼                                                         │  │
│  │  AIEngine                                                    │  │
│  │    ├── Gemini 1.5 Flash (free 1M tokens/day)  ← default      │  │
│  │    ├── OpenAI GPT-4o-mini                                    │  │
│  │    └── Ollama (local, free)                                  │  │
│  │    │  custom system_prompt from config.yaml                  │  │
│  │    │  returns structured JSON: alert / priority / summary    │  │
│  │    │                                                         │  │
│  │    ▼                                                         │  │
│  │  NotificationDispatcher                                      │  │
│  │    ├── GmailNotifier  (SMTP + App Password)                  │  │
│  │    └── WhatsAppNotifier                                      │  │
│  │         ├── CallMeBot (free, personal)    ← default          │  │
│  │         ├── Twilio Sandbox                                   │  │
│  │         └── Meta WhatsApp Cloud API                          │  │
│  │    │                                                         │  │
│  │    ▼                                                         │  │
│  │  SQLite (data/messages.db)                                   │  │
│  │    ├── messages table  — full audit log                      │  │
│  │    └── alert_log table — dedup + delivery record             │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
```

---

## Prerequisites

- Oracle Cloud account (free tier) — already have this ✅
- A phone number for the Telegram session (your own or a ₹20 SIM)
- Gmail account with 2FA enabled
- WhatsApp on your phone

---

## PART 1 — Create Oracle Cloud VM

### Step 1.1 — Launch a Free Tier Compute Instance

1. Log in to **console.oracle.com**
2. Go to **Compute → Instances → Create Instance**
3. Set these values:
   - **Name**: `tg-ai-monitor`
   - **Image**: Ubuntu 22.04 (Minimal) — click "Change Image" to select
   - **Shape**: `VM.Standard.A1.Flex` (ARM, Always Free)
     - OCPUs: **1** | Memory: **1 GB** (both free)
   - **Networking**: leave defaults (new VCN will be created)
   - **SSH Keys**: Upload your public key OR have Oracle generate one (download the `.key` file)
4. Click **Create**. Wait ~2 minutes for the instance to reach RUNNING state.
5. Note the **Public IP address** from the instance details page.

### Step 1.2 — Open Firewall Port (optional, for future use)

Oracle Cloud has two firewalls — the **Security List** (VCN level) and the **OS-level iptables**.
For this project we only need outbound internet (already open by default). No inbound ports needed.

### Step 1.3 — SSH into the VM

```bash
# From your local machine:
ssh -i /path/to/your.key ubuntu@<PUBLIC_IP>
```

If you get "Permission denied", check the key file permissions:
```bash
chmod 400 /path/to/your.key
```

---

## PART 2 — Setup VM Environment

Run all commands below **on the Oracle VM** via SSH.

### Step 2.1 — Update system and install Python

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.11 python3.11-venv python3-pip git sqlite3 curl
```

Verify:
```bash
python3.11 --version   # Should show Python 3.11.x
```

### Step 2.2 — Clone the repository

```bash
cd ~
git clone https://github.com/YOUR_USERNAME/tg-ai-monitor.git
cd tg-ai-monitor
```

> **Note**: Replace `YOUR_USERNAME` with your actual GitHub username after you push the repo.
> OR if you haven't pushed yet: `mkdir ~/tg-ai-monitor && cd ~/tg-ai-monitor` and copy files manually.

### Step 2.3 — Create Python virtual environment and install dependencies

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

---

## PART 3 — Get API Credentials

### Step 3.1 — Telegram API Credentials

1. Go to **https://my.telegram.org** in a browser
2. Log in with your phone number (the one you'll use for monitoring)
3. Click **API development tools**
4. Fill in the form:
   - App title: `tg-monitor` (anything)
   - Short name: `tgmonitor`
   - Platform: `Other`
5. Click **Create application**
6. You'll see your **`api_id`** (a number) and **`api_hash`** (a 32-char hex string)
7. Save both — you'll put them in config.yaml

> ⚠️ IMPORTANT: Don't share these. Don't commit them. They're in .gitignore.

### Step 3.2 — Google Gemini API Key (Free)

1. Go to **https://aistudio.google.com/**
2. Click **Get API Key → Create API Key**
3. Select **Create API key in new project**
4. Copy the key (starts with `AIza...`)
5. Free tier: **1 million tokens/day** — more than enough for monitoring

### Step 3.3 — Gmail App Password

> Your Gmail must have **2-Step Verification enabled** first.

1. Go to **https://myaccount.google.com/security**
2. Scroll to **2-Step Verification** → click it → enable if not already
3. Search for **"App passwords"** in the Google Account search bar
4. Select app: **Mail** | Select device: **Other** → type `tg-monitor`
5. Click **Generate**
6. Copy the **16-character password** (format: `xxxx xxxx xxxx xxxx`)

### Step 3.4 — CallMeBot WhatsApp API Key (Free)

1. **Add the CallMeBot number to your WhatsApp contacts**:
   - Number: `+34 644 44 72 98` (save as "CallMeBot")
2. **Send this exact message** to CallMeBot on WhatsApp:
   ```
   I allow callmebot to send me messages
   ```
3. Within 2 minutes you'll receive a reply with your **API key** (a number like `1234567`)
4. Save this key

> ✅ That's it. Your WhatsApp is now activated for alerts.

---

## PART 4 — Configure the Application

### Step 4.1 — Create config.yaml

```bash
# On the VM, inside the tg-ai-monitor directory:
cp config/config.example.yaml config/config.yaml
nano config/config.yaml
```

Fill in the values marked `YOUR_*`:

```yaml
telegram:
  api_id: "12345678"              # From Step 3.1
  api_hash: "abcdef1234..."       # From Step 3.1
  phone: "+91XXXXXXXXXX"          # Your phone number with country code

channels:
  - "@some_public_channel"        # Replace with real channels (see Step 4.2)

ai:
  provider: "gemini"
  model: "gemini-1.5-flash"
  api_key: "AIzaXXXXX..."         # From Step 3.2
  system_prompt: |
    # ← Customize this! See examples below.
    ...
  alert_threshold: "medium"

notifications:
  gmail:
    enabled: true
    sender_email: "you@gmail.com"
    app_password: "xxxx xxxx xxxx xxxx"    # From Step 3.3
    recipient_email: "you@gmail.com"
  whatsapp:
    enabled: true
    provider: "callmebot"
    phone: "+91XXXXXXXXXX"
    api_key: "1234567"                     # From Step 3.4
```

Save with `Ctrl+O`, `Enter`, `Ctrl+X`.

### Step 4.2 — Find Channel IDs (for private groups)

For **public channels**, use `@username` directly in the channels list.
For **private groups** where you're a member, run:

```bash
source .venv/bin/activate
python scripts/get_chat_ids.py --config config/config.yaml
```

The first time you run any Telethon script, it will:
1. Ask for your phone number (already in config, but may prompt to confirm)
2. Send a Telegram verification code to your phone
3. Ask you to enter that code
4. Save a `.session` file locally (keeps you logged in)

The script prints a table like:
```
TYPE         ID                   USERNAME                  TITLE
Channel      -1001234567890       @my_channel               My Channel
Chat         -987654321           —                         Private Group Name
User         123456789            @someone                  John Doe
```

Copy the numeric IDs for private groups into your `config.yaml`:
```yaml
channels:
  - "@public_channel"
  - -1001234567890     # private group
```

### Step 4.3 — Customize Your AI Prompt

The `system_prompt` in config.yaml is the most important setting.
Describe exactly what you want to monitor. Examples:

**Job hunting (DevOps roles):**
```yaml
system_prompt: |
  Analyze this Telegram message from "{channel}" by "{sender}".
  Alert me if it's a job posting for DevOps, SRE, Platform Engineer,
  Cloud Engineer, or Infrastructure roles. Prefer roles that mention
  AWS, Kubernetes, Terraform, Python, or Go. Prefer remote or Bangalore.
  Ignore spam, ads, and off-topic content.

  Return ONLY this JSON:
  {{"alert": true/false, "priority": "high"/"medium"/"low",
    "summary": "one-line summary", "reason": "why flagged",
    "tags": ["tag1"]}}

  Message: {message}
```

**Crypto/market signals:**
```yaml
system_prompt: |
  Analyze this message from Telegram channel "{channel}".
  Alert me if it mentions: price targets, buy/sell signals,
  whale movements, exchange listings, or protocol exploits.
  Ignore FUD, jokes, and generic news.

  Return ONLY JSON:
  {{"alert": true/false, "priority": "high"/"medium"/"low",
    "summary": "what happened", "reason": "why relevant",
    "tags": ["btc","eth","defi"]}}

  Message: {message}
```

---

## PART 5 — Test Before Going Live

### Step 5.1 — Test notifications

```bash
source .venv/bin/activate
python scripts/test_notifications.py --config config/config.yaml
```

Expected output:
```
📤 Sending test notification via all enabled channels...
📧 Gmail alert sent → you@gmail.com
📱 WhatsApp (CallMeBot) sent → +91XXXXXXXXXX
✅ Successfully delivered via: gmail, whatsapp
```

Check your Gmail inbox and WhatsApp — you should receive the test alert.

### Step 5.2 — Run the monitor manually (foreground test)

```bash
source .venv/bin/activate
python main.py --config config/config.yaml
```

Expected output:
```
2024-01-15 10:30:00 [INFO] tg_monitor: 🚀 TG-AI-Monitor starting...
2024-01-15 10:30:00 [INFO] tg_monitor:    Monitoring 2 channel(s)
2024-01-15 10:30:00 [INFO] tg_monitor:    AI provider : gemini / gemini-1.5-flash
2024-01-15 10:30:00 [INFO] tg_monitor:    Gmail       : ✅
2024-01-15 10:30:00 [INFO] tg_monitor:    WhatsApp    : ✅
2024-01-15 10:30:05 [INFO] tg_monitor: ✅ Telegram session authenticated.
2024-01-15 10:30:05 [INFO] tg_monitor: 📡 Subscribing to: ['@channel1', '@channel2']
2024-01-15 10:30:05 [INFO] tg_monitor: 👂 Listening for new messages... (Ctrl+C to stop)
```

Send a test message in one of the monitored groups (if you have send access) or wait for an organic message.

Press `Ctrl+C` to stop once you've verified it works.

---

## PART 6 — Run as a systemd Service (24/7)

### Step 6.1 — Install the service

```bash
sudo cp scripts/tg-ai-monitor.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable tg-ai-monitor
sudo systemctl start tg-ai-monitor
```

### Step 6.2 — Verify it's running

```bash
sudo systemctl status tg-ai-monitor
```

Should show `● tg-ai-monitor.service - ... Active: active (running)`.

### Step 6.3 — View live logs

```bash
# Follow live logs:
sudo journalctl -u tg-ai-monitor -f

# Last 50 lines:
sudo journalctl -u tg-ai-monitor -n 50

# Logs from today:
sudo journalctl -u tg-ai-monitor --since today
```

### Step 6.4 — Service management commands

```bash
sudo systemctl stop tg-ai-monitor      # Stop
sudo systemctl restart tg-ai-monitor   # Restart (after config changes)
sudo systemctl disable tg-ai-monitor   # Don't start on boot
```

---

## PART 7 — View the SQLite Audit Log

All messages and alerts are stored in `data/messages.db`.

```bash
# Open the database:
sqlite3 data/messages.db

# View recent messages:
SELECT received_at, channel, sender, alerted, priority, summary
FROM messages ORDER BY id DESC LIMIT 20;

# View alert history:
SELECT sent_at, channel, priority, summary
FROM alert_log ORDER BY id DESC LIMIT 20;

# Count messages per channel:
SELECT channel, COUNT(*) as total, SUM(alerted) as alerted
FROM messages GROUP BY channel;

# Exit:
.quit
```

---

## Troubleshooting

### "Session expired" or "AUTH_KEY_UNREGISTERED"
```bash
# Delete the session file and re-authenticate:
rm tg_monitor.session
python main.py --config config/config.yaml
# Enter your phone number and OTP when prompted
```

### "FLOOD_WAIT_X" error
The app already handles this automatically. If you see it frequently, increase `rate_limit_per_second` in config (lower value = slower = fewer floods).

### Gmail "Authentication failed"
- Ensure 2FA is ON in your Google account
- App Password must be for "Mail", not your real password
- Try generating a new App Password

### WhatsApp "CallMeBot" not delivering
- The activation message must be sent from the WhatsApp number you're using
- Try re-sending `I allow callmebot to send me messages` to CallMeBot
- CallMeBot sometimes has brief outages (5–10 min) — check their status page

### "No module named 'telethon'"
```bash
source .venv/bin/activate    # Make sure venv is active
pip install -r requirements.txt
```

### Gemini "RESOURCE_EXHAUSTED"
You've hit the 1M tokens/day free tier limit. Options:
- Wait until midnight (Pacific time) for reset
- Switch to `gpt-4o-mini` with a small OpenAI credit
- Switch `provider: "ollama"` and run a local model

---

## Adding More Channels

1. Edit `config/config.yaml`
2. Add channels to the `channels:` list
3. Restart the service:
   ```bash
   sudo systemctl restart tg-ai-monitor
   ```

No code changes needed.

---

## Upgrading the AI Prompt

1. Edit `config/config.yaml` → `ai.system_prompt`
2. Restart the service

The new prompt is applied to all messages from the next restart.

---

## Monthly Cost Summary

| Component | Plan | Cost |
|---|---|---|
| Oracle VM (A1.Flex 1 OCPU / 1GB) | Always Free | ₹0 |
| Gemini 1.5 Flash | Free tier (1M tokens/day) | ₹0 |
| CallMeBot WhatsApp | Free (personal use) | ₹0 |
| Gmail SMTP | Free | ₹0 |
| **Total** | | **₹0/month** |

---

## Security Best Practices

1. **Never commit `config/config.yaml`** — it's in `.gitignore`
2. **Never commit `.session` files** — they're full Telegram credentials
3. Set file permissions on the VM:
   ```bash
   chmod 600 config/config.yaml
   chmod 600 *.session
   ```
4. The monitor is **read-only by design** — the code never calls any Telegram send/post API
5. Rotate your Gemini API key and Gmail App Password every few months
6. Oracle VM: disable password SSH login (use keys only — already default)

---

## Repository Structure

```
tg-ai-monitor/
├── main.py                          ← Entry point
├── requirements.txt
├── README.md
├── INSTRUCTIONS.md                  ← This file
├── .gitignore
│
├── config/
│   └── config.example.yaml          ← Template (copy → config.yaml)
│
├── src/
│   ├── listener/
│   │   └── telegram_client.py       ← Telethon MTProto userbot
│   ├── ai/
│   │   └── engine.py                ← Gemini / OpenAI / Ollama
│   ├── notifiers/
│   │   ├── dispatcher.py            ← Fans out to all notifiers
│   │   ├── gmail.py                 ← SMTP email sender
│   │   └── whatsapp.py              ← CallMeBot / Twilio / Meta
│   └── utils/
│       ├── config.py                ← YAML loader + validator
│       ├── logger.py                ← Rotating file + stdout logger
│       └── database.py              ← SQLite init + helpers
│
├── scripts/
│   ├── get_chat_ids.py              ← Lists all your Telegram chats + IDs
│   ├── test_notifications.py        ← Sends a test alert to verify setup
│   └── tg-ai-monitor.service        ← systemd unit file
│
├── data/                            ← Created at runtime (gitignored)
│   └── messages.db
└── logs/                            ← Created at runtime (gitignored)
    └── monitor.log
```
