"""SQLite journal: every alert and what the bot did with it.

Used for duplicate detection, daily limits, cooldowns and the status page.
"""
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


class Journal:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS events (
                   ts REAL NOT NULL,
                   alert_id TEXT,
                   symbol TEXT,
                   side TEXT,
                   qty TEXT,
                   price TEXT,
                   status TEXT NOT NULL,      -- filled | rejected | error
                   reason TEXT,
                   detail TEXT
               )"""
        )
        self._db.execute("CREATE INDEX IF NOT EXISTS ix_events_ts ON events(ts)")
        self._db.commit()

    def record(self, *, status: str, alert_id: Optional[str] = None, symbol: Optional[str] = None,
               side: Optional[str] = None, qty: Any = None, price: Any = None,
               reason: str = "", detail: Optional[Dict[str, Any]] = None) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?)",
                (time.time(), alert_id, symbol, side,
                 None if qty is None else str(qty), None if price is None else str(price),
                 status, reason, json.dumps(detail or {}, default=str)),
            )
            self._db.commit()

    def seen_alert_id(self, alert_id: str) -> bool:
        with self._lock:
            row = self._db.execute(
                "SELECT 1 FROM events WHERE alert_id = ? AND status = 'filled' LIMIT 1", (alert_id,)
            ).fetchone()
        return row is not None

    def filled_since(self, since_ts: float) -> int:
        with self._lock:
            (n,) = self._db.execute(
                "SELECT COUNT(*) FROM events WHERE status = 'filled' AND ts >= ?", (since_ts,)
            ).fetchone()
        return int(n)

    def last_fill_ts(self, symbol: str) -> Optional[float]:
        with self._lock:
            row = self._db.execute(
                "SELECT MAX(ts) FROM events WHERE status = 'filled' AND symbol = ?", (symbol,)
            ).fetchone()
        return row[0] if row and row[0] is not None else None

    def recent(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM events ORDER BY ts DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
