"""Safety checks that run before any order is placed.

Each check returns a short reason string when the order must be blocked,
or None when it may go ahead. The first failing check wins.
"""
import hmac
import time
from datetime import datetime, timezone
from typing import Optional

from .alerts import Alert
from .config import Settings
from .journal import Journal


def _utc_midnight_ts(now: float) -> float:
    d = datetime.fromtimestamp(now, tz=timezone.utc)
    return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def check(alert: Alert, settings: Settings, journal: Journal, now: Optional[float] = None) -> Optional[str]:
    now = time.time() if now is None else now

    if not hmac.compare_digest(alert.secret.encode(), settings.webhook_secret.encode()):
        return "bad secret"
    if settings.kill_switch_file.exists():
        return "kill switch is ON"
    if alert.symbol not in settings.allowed_symbols:
        return f"symbol {alert.symbol} not allowed"
    if alert.notional_usd > settings.max_order_usd:
        return f"order ${alert.notional_usd:.2f} is above the ${settings.max_order_usd:.2f} limit"
    if alert.id and journal.seen_alert_id(alert.id):
        return "duplicate alert (same id already filled)"
    if journal.filled_since(_utc_midnight_ts(now)) >= settings.max_orders_per_day:
        return f"daily limit of {settings.max_orders_per_day} orders reached"
    last = journal.last_fill_ts(alert.symbol)
    if last is not None and now - last < settings.cooldown_seconds:
        return f"cooldown: last {alert.symbol} order was {now - last:.1f}s ago"
    return None
