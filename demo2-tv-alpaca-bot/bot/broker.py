"""Where orders go.

PaperBroker        - simulates a fill at the alert price. No network, no keys.
AlpacaPaperBroker  - sends a market order to Alpaca's PAPER trading API.
                     The paper URL is hard-coded: this demo can never reach
                     a live brokerage account.
"""
import hashlib
import time
import uuid
from decimal import Decimal
from typing import Any, Dict, Optional, Protocol

import httpx

from .alerts import Alert
from .config import Settings

ALPACA_PAPER_URL = "https://paper-api.alpaca.markets"


class Broker(Protocol):
    name: str

    def place(self, alert: Alert) -> Dict[str, Any]: ...
    def market_open(self) -> bool: ...
    def position_qty(self, symbol: str) -> Decimal: ...


class PaperBroker:
    """Offline simulator. Tracks its own positions so the no-short rule works."""
    name = "paper"

    def __init__(self):
        self._pos: Dict[str, Decimal] = {}

    def market_open(self) -> bool:
        return True

    def position_qty(self, symbol: str) -> Decimal:
        return self._pos.get(symbol, Decimal(0))

    def place(self, alert: Alert) -> Dict[str, Any]:
        sign = 1 if alert.side == "buy" else -1
        self._pos[alert.symbol] = self.position_qty(alert.symbol) + sign * alert.qty
        return {"id": f"paper-{uuid.uuid4().hex[:10]}", "symbol": alert.symbol, "side": alert.side,
                "qty": str(alert.qty), "filled_avg_price": str(alert.price), "status": "filled"}


class AlpacaPaperBroker:
    name = "alpaca-paper"

    def __init__(self, settings: Settings, transport: Optional[httpx.BaseTransport] = None):
        if not settings.api_key or not settings.api_secret:
            raise RuntimeError("ALPACA_KEY_ID and ALPACA_SECRET_KEY are needed when DRY_RUN is off")
        if settings.api_key.startswith("AK"):
            # Alpaca live keys start with AK, paper keys with PK
            raise RuntimeError("refusing to run: this looks like a LIVE Alpaca key (paper keys start with PK)")
        self._http = httpx.Client(
            base_url=ALPACA_PAPER_URL, timeout=10, transport=transport,
            headers={"APCA-API-KEY-ID": settings.api_key, "APCA-API-SECRET-KEY": settings.api_secret})

    def _get(self, path: str):
        r = self._http.get(path)
        r.raise_for_status()
        return r.json()

    def account(self) -> Dict[str, Any]:
        return self._get("/v2/account")

    def market_open(self) -> bool:
        return bool(self._get("/v2/clock").get("is_open"))

    def position_qty(self, symbol: str) -> Decimal:
        r = self._http.get(f"/v2/positions/{symbol}")
        if r.status_code == 404:
            return Decimal(0)
        r.raise_for_status()
        return Decimal(str(r.json().get("qty", "0")))

    def place(self, alert: Alert) -> Dict[str, Any]:
        body = {"symbol": alert.symbol, "qty": str(alert.qty), "side": alert.side,
                "type": "market", "time_in_force": "day"}
        if alert.id:
            # same alert id -> same client_order_id, so Alpaca itself also rejects a repeat
            body["client_order_id"] = "ft-" + hashlib.sha256(alert.id.encode()).hexdigest()[:40]
        r = self._http.post("/v2/orders", json=body)
        if r.status_code >= 400:
            raise RuntimeError(f"alpaca {r.status_code}: {r.json().get('message', r.text)[:200]}")
        order = r.json()
        for _ in range(10):  # market orders usually fill within a second during market hours
            if order.get("status") == "filled":
                break
            time.sleep(0.5)
            order = self._get(f"/v2/orders/{order['id']}")
        return {k: order.get(k) for k in ("id", "symbol", "side", "qty", "filled_avg_price", "status")}


def make_broker(settings: Settings) -> Broker:
    return PaperBroker() if settings.dry_run else AlpacaPaperBroker(settings)
