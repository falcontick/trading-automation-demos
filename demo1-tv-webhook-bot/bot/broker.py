"""Where orders go.

PaperBroker  - simulates a fill at the alert price. No network, no keys.
TestnetBroker - sends a market order to an exchange TESTNET through ccxt.
                It refuses to start unless the exchange is in sandbox mode,
                so this demo can never touch real money.
"""
import uuid
from typing import Any, Dict, Protocol

from .alerts import Alert
from .config import Settings


class Broker(Protocol):
    name: str

    def place(self, alert: Alert) -> Dict[str, Any]: ...


class PaperBroker:
    name = "paper"

    def place(self, alert: Alert) -> Dict[str, Any]:
        return {
            "id": f"paper-{uuid.uuid4().hex[:10]}",
            "symbol": alert.symbol,
            "side": alert.side,
            "amount": str(alert.qty),
            "average": str(alert.price),
            "status": "closed",
        }


class TestnetBroker:
    def __init__(self, settings: Settings):
        import ccxt  # imported here so paper mode works without network setup

        if not settings.api_key or not settings.api_secret:
            raise RuntimeError("API_KEY and API_SECRET are needed when DRY_RUN is off")
        klass = getattr(ccxt, settings.exchange, None)
        if klass is None:
            raise RuntimeError(f"unknown exchange {settings.exchange!r}")
        self._ex = klass({"apiKey": settings.api_key, "secret": settings.api_secret,
                          "enableRateLimit": True,
                          # spot only: this demo never trades futures/margin
                          "options": {"defaultType": "spot", "fetchMarkets": ["spot"]}})
        # Hard safety: testnet only. set_sandbox_mode raises if no testnet exists.
        self._ex.set_sandbox_mode(True)
        if not self._is_sandbox():
            raise RuntimeError("refusing to run: exchange is not in sandbox/testnet mode")
        self.name = f"{settings.exchange}-testnet"

    def _is_sandbox(self) -> bool:
        urls = self._ex.urls or {}
        api = urls.get("api")
        test = urls.get("test")
        return bool(test) and api == test

    def place(self, alert: Alert) -> Dict[str, Any]:
        order = self._ex.create_order(alert.symbol, "market", alert.side, float(alert.qty))
        return {k: order.get(k) for k in ("id", "symbol", "side", "amount", "average", "status")}


def make_broker(settings: Settings) -> Broker:
    return PaperBroker() if settings.dry_run else TestnetBroker(settings)
