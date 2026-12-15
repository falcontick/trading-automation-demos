"""Settings, read from environment variables (or a local .env file).

Safety defaults: DRY_RUN is on and live trading is impossible —
this demo only ever talks to Alpaca PAPER trading or a local simulator.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import FrozenSet, Optional


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines) so we need no extra library."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    return float(raw) if raw not in (None, "") else default


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    return int(raw) if raw not in (None, "") else default


@dataclass(frozen=True)
class Settings:
    webhook_secret: str
    api_key: str = ""
    api_secret: str = ""
    dry_run: bool = True               # True = paper fills, no exchange orders
    allowed_symbols: FrozenSet[str] = field(default_factory=lambda: frozenset({"AAPL", "MSFT", "SPY", "QQQ"}))
    max_order_usd: float = 1000.0       # biggest single order allowed
    max_orders_per_day: int = 20       # stop after this many orders (UTC day)
    cooldown_seconds: int = 5          # ignore a second order on the same symbol this soon
    market_hours_only: bool = True     # block orders while the US market is closed
    allow_short: bool = False          # block a sell bigger than the shares held
    kill_switch_file: Path = Path("KILL_SWITCH")
    db_path: Path = Path("data/journal.sqlite3")
    telegram_token: str = ""
    telegram_chat_id: str = ""
    label: str = "FT-DEMO"

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_token and self.telegram_chat_id)


def load_settings(env_file: Optional[Path] = None) -> Settings:
    _load_dotenv(env_file or Path(".env"))
    secret = os.environ.get("WEBHOOK_SECRET", "")
    if len(secret) < 16:
        raise RuntimeError("WEBHOOK_SECRET must be set and at least 16 characters long")
    symbols = os.environ.get("ALLOWED_SYMBOLS", "AAPL,MSFT,SPY,QQQ")
    return Settings(
        webhook_secret=secret,
        api_key=os.environ.get("ALPACA_KEY_ID", ""),
        api_secret=os.environ.get("ALPACA_SECRET_KEY", ""),
        dry_run=_bool("DRY_RUN", True),
        allowed_symbols=frozenset(s.strip().upper() for s in symbols.split(",") if s.strip()),
        max_order_usd=_float("MAX_ORDER_USD", 1000.0),
        max_orders_per_day=_int("MAX_ORDERS_PER_DAY", 20),
        cooldown_seconds=_int("COOLDOWN_SECONDS", 5),
        market_hours_only=_bool("MARKET_HOURS_ONLY", True),
        allow_short=_bool("ALLOW_SHORT", False),
        kill_switch_file=Path(os.environ.get("KILL_SWITCH_FILE", "KILL_SWITCH")),
        db_path=Path(os.environ.get("DB_PATH", "data/journal.sqlite3")),
        telegram_token=os.environ.get("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id=os.environ.get("TELEGRAM_CHAT_ID", ""),
        label=os.environ.get("BOT_LABEL", "FT-DEMO"),
    )
