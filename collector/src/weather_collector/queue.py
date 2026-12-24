import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


class Queue:
    """Readings on local disk. Delivered ones are kept for a while so they can be replayed."""

    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, isolation_level=None, timeout=30)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")  # survive the Pi losing power
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS readings (ts TEXT PRIMARY KEY, body TEXT NOT NULL, delivered_at TEXT)")
        self.db.execute("CREATE INDEX IF NOT EXISTS pending ON readings (ts) WHERE delivered_at IS NULL")

    def add(self, reading: dict) -> None:
        self.db.execute("INSERT INTO readings (ts, body) VALUES (?, ?)", (reading["ts"], json.dumps(reading)))

    def pending(self, limit: int = 500) -> list[dict]:
        rows = self.db.execute(
            "SELECT body FROM readings WHERE delivered_at IS NULL ORDER BY ts LIMIT ?", (limit,))
        return [json.loads(body) for (body,) in rows]

    def pending_count(self) -> int:
        return self.db.execute("SELECT count(*) FROM readings WHERE delivered_at IS NULL").fetchone()[0]

    def mark_delivered(self, readings: list[dict]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.db.execute("BEGIN")
        self.db.executemany("UPDATE readings SET delivered_at = ? WHERE ts = ?", [(now, r["ts"]) for r in readings])
        self.db.execute("COMMIT")

    def prune(self, keep_days: int) -> None:
        """Drop old delivered readings. Undelivered ones are never dropped."""
        cutoff = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()
        self.db.execute("DELETE FROM readings WHERE delivered_at < ?", (cutoff,))

    def replay(self) -> int:
        """Mark everything as undelivered, for when Postgres has lost data."""
        return self.db.execute("UPDATE readings SET delivered_at = NULL WHERE delivered_at IS NOT NULL").rowcount
