"""SQLite storage — message audit log + dedup tracking."""

import aiosqlite
import hashlib
import time
from pathlib import Path


async def init_db(config: dict) -> None:
    db_path = Path(config["storage"]["db_path"])
    db_path.parent.mkdir(parents=True, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS messages (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                received_at TEXT    NOT NULL DEFAULT (datetime('now')),
                channel     TEXT    NOT NULL,
                sender      TEXT,
                message     TEXT    NOT NULL,
                msg_hash    TEXT    NOT NULL,
                alerted     INTEGER NOT NULL DEFAULT 0,
                priority    TEXT,
                summary     TEXT,
                tags        TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_msg_hash ON messages(msg_hash);
            CREATE INDEX IF NOT EXISTS idx_received ON messages(received_at);

            CREATE TABLE IF NOT EXISTS alert_log (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                sent_at     TEXT    NOT NULL DEFAULT (datetime('now')),
                msg_hash    TEXT    NOT NULL,
                channel     TEXT    NOT NULL,
                notifiers   TEXT    NOT NULL,
                priority    TEXT,
                summary     TEXT
            );
        """)
        await db.commit()


def make_hash(channel: str, message: str) -> str:
    return hashlib.sha256(f"{channel}:{message}".encode()).hexdigest()[:16]


async def is_duplicate(config: dict, msg_hash: str) -> bool:
    """Return True if this hash was alerted within the dedup window."""
    window = config["settings"].get("dedup_window_seconds", 300)
    db_path = config["storage"]["db_path"]

    async with aiosqlite.connect(db_path) as db:
        cursor = await db.execute(
            "SELECT sent_at FROM alert_log WHERE msg_hash = ? "
            "AND sent_at >= datetime('now', ? || ' seconds') "
            "ORDER BY sent_at DESC LIMIT 1",
            (msg_hash, f"-{window}"),
        )
        row = await cursor.fetchone()
        return row is not None


async def save_message(config: dict, channel: str, sender: str, message: str,
                       msg_hash: str, alerted: bool, ai_result: dict) -> None:
    import json
    db_path = config["storage"]["db_path"]
    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            "INSERT INTO messages (channel, sender, message, msg_hash, alerted, priority, summary, tags) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                channel,
                sender,
                message,
                msg_hash,
                int(alerted),
                ai_result.get("priority"),
                ai_result.get("summary"),
                json.dumps(ai_result.get("tags", [])),
            ),
        )
        await db.commit()


async def log_alert(config: dict, msg_hash: str, channel: str,
                    notifiers: list, priority: str, summary: str) -> None:
    import json
    db_path = config["storage"]["db_path"]
    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            "INSERT INTO alert_log (msg_hash, channel, notifiers, priority, summary) "
            "VALUES (?, ?, ?, ?, ?)",
            (msg_hash, channel, json.dumps(notifiers), priority, summary),
        )
        await db.commit()
