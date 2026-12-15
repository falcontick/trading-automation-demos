"""Parse and normalise TradingView alert messages."""
from decimal import Decimal, InvalidOperation
from typing import Optional

from pydantic import BaseModel, field_validator

# TradingView sends e.g. "BINANCE:BTCUSDT", "BTCUSDT.P", "BTCUSD"
_QUOTES = ("USDT", "USDC", "USD", "BTC", "ETH")


def normalise_symbol(raw: str) -> str:
    """'BYBIT:BTCUSDT.P' -> 'BTC/USDT'. Already-slashed symbols pass through."""
    s = raw.strip().upper()
    if ":" in s:
        s = s.split(":", 1)[1]
    if s.endswith(".P"):
        s = s[:-2]
    if "/" in s:
        return s
    for quote in _QUOTES:
        if s.endswith(quote) and len(s) > len(quote):
            return f"{s[:-len(quote)]}/{quote}"
    raise ValueError(f"cannot understand symbol {raw!r}")


class Alert(BaseModel):
    """The JSON body TradingView posts to /webhook.

    Recommended TradingView alert message:
    {"secret":"<WEBHOOK_SECRET>","symbol":"{{ticker}}","side":"{{strategy.order.action}}",
     "qty":"{{strategy.order.contracts}}","price":"{{close}}","id":"{{timenow}}"}
    """

    secret: str
    symbol: str
    side: str
    qty: Decimal
    price: Decimal
    id: Optional[str] = None  # used to ignore duplicate deliveries

    @field_validator("symbol")
    @classmethod
    def _symbol(cls, v: str) -> str:
        return normalise_symbol(v)

    @field_validator("side")
    @classmethod
    def _side(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in ("buy", "sell"):
            raise ValueError("side must be 'buy' or 'sell'")
        return v

    @field_validator("qty", "price", mode="before")
    @classmethod
    def _positive(cls, v):
        try:
            d = Decimal(str(v).strip())
        except (InvalidOperation, ValueError):
            raise ValueError("must be a number")
        if not d.is_finite() or d <= 0:
            raise ValueError("must be greater than zero")
        return d

    @property
    def notional_usd(self) -> Decimal:
        return self.qty * self.price
