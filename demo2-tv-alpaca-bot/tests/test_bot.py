import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bot.alerts import normalise_symbol
from bot.app import create_app
from bot.config import Settings

SECRET = "test-secret-1234567890"


class RecordingNotifier:
    def __init__(self):
        self.messages = []

    def send(self, text):
        self.messages.append(text)


class FailingBroker:
    name = "failing"

    def market_open(self):
        return True

    def position_qty(self, symbol):
        return 0

    def place(self, alert):
        raise RuntimeError("exchange down")


@pytest.fixture
def make(tmp_path: Path):
    def _make(broker=None, **overrides):
        overrides.setdefault("cooldown_seconds", 0)
        s = Settings(webhook_secret=SECRET, db_path=tmp_path / "j.sqlite3",
                     kill_switch_file=tmp_path / "KILL", **overrides)
        notifier = RecordingNotifier()
        client = TestClient(create_app(s, broker=broker, notifier=notifier))
        return client, notifier, s
    return _make


def alert(**kw):
    body = {"secret": SECRET, "symbol": "NASDAQ:AAPL", "side": "buy",
            "qty": "2", "price": "230", "id": "a1"}
    body.update(kw)
    return json.dumps(body)


@pytest.mark.parametrize("raw,expected", [
    ("NASDAQ:AAPL", "AAPL"), ("aapl", "AAPL"), ("AMEX:SPY", "SPY"), ("NYSE:BRK.B", "BRK.B"),
])
def test_normalise_symbol(raw, expected):
    assert normalise_symbol(raw) == expected


@pytest.mark.parametrize("raw", ["BINANCE:BTCUSDT", "AAPL; DROP", "", "TOOLONG"])
def test_bad_symbols_rejected(raw):
    with pytest.raises(ValueError):
        normalise_symbol(raw)


def test_good_alert_is_filled_on_paper(make):
    client, notes, _ = make()
    r = client.post("/webhook", content=alert(), headers={"content-type": "text/plain"})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["order"]["symbol"] == "AAPL"
    assert any(m.startswith("FILLED") for m in notes.messages)


def test_wrong_secret_is_401_and_not_traded(make):
    client, notes, _ = make()
    r = client.post("/webhook", content=alert(secret="wrong-secret-xxxxxxxx"))
    assert r.status_code == 401
    assert notes.messages == []


def test_bad_json_and_bad_side_are_400(make):
    client, _, _ = make()
    assert client.post("/webhook", content="not json").status_code == 400
    assert client.post("/webhook", content=alert(side="hold")).status_code == 400
    assert client.post("/webhook", content=alert(qty="-1")).status_code == 400


def test_symbol_not_allowed(make):
    client, _, _ = make()
    r = client.post("/webhook", content=alert(symbol="NASDAQ:TSLA"))
    assert r.json()["blocked"].startswith("symbol TSLA not allowed")


def test_order_too_big(make):
    client, _, _ = make(max_order_usd=400.0)
    r = client.post("/webhook", content=alert())  # 2 * 230 = $460
    assert "above the $400.00 limit" in r.json()["blocked"]


def test_duplicate_alert_id_ignored(make):
    client, _, _ = make()
    assert client.post("/webhook", content=alert()).json()["ok"] is True
    r = client.post("/webhook", content=alert())
    assert r.json()["blocked"].startswith("duplicate")


def test_daily_limit(make):
    client, _, _ = make(max_orders_per_day=2)
    for i in range(2):
        assert client.post("/webhook", content=alert(id=f"x{i}")).json()["ok"] is True
    assert "daily limit" in client.post("/webhook", content=alert(id="x9")).json()["blocked"]


def test_cooldown(make):
    client, _, _ = make(cooldown_seconds=60)
    assert client.post("/webhook", content=alert(id="c1")).json()["ok"] is True
    assert client.post("/webhook", content=alert(id="c2")).json()["blocked"].startswith("cooldown")


def test_kill_switch_blocks_everything(make):
    client, _, s = make()
    s.kill_switch_file.write_text("on")
    assert client.post("/webhook", content=alert()).json()["blocked"] == "kill switch is ON"
    assert client.get("/health").json()["kill_switch"] is True


def test_exchange_error_is_reported_not_crashed(make):
    client, notes, _ = make(broker=FailingBroker())
    r = client.post("/webhook", content=alert())
    assert r.status_code == 502
    assert any(m.startswith("ERROR") for m in notes.messages)


def test_status_page_and_health(make):
    client, _, _ = make()
    client.post("/webhook", content=alert())
    page = client.get("/")
    assert page.status_code == 200 and "AAPL" in page.text and "FalconTick" in page.text
    assert client.get("/health").json()["mode"] == "paper"


def test_status_page_escapes_html(make):
    client, _, _ = make()
    client.post("/webhook", content=alert(symbol="<script>"))
    assert "<script>" not in client.get("/").text


def test_short_secret_rejected(monkeypatch):
    from bot.config import load_settings
    monkeypatch.setenv("WEBHOOK_SECRET", "short")
    with pytest.raises(RuntimeError):
        load_settings(Path("/nonexistent/.env"))


# ---- Demo 2 extras: market hours, no short selling, Alpaca paper broker ----

from decimal import Decimal

import httpx

from bot.broker import ALPACA_PAPER_URL, AlpacaPaperBroker, PaperBroker


class ClosedMarketBroker(PaperBroker):
    def market_open(self):
        return False


def test_market_closed_blocks(make):
    client, notes, _ = make(broker=ClosedMarketBroker())
    assert client.post("/webhook", content=alert()).json()["blocked"] == "US market is closed"
    assert any(m.startswith("BLOCKED") for m in notes.messages)


def test_market_hours_check_can_be_switched_off(make):
    client, _, _ = make(broker=ClosedMarketBroker(), market_hours_only=False)
    assert client.post("/webhook", content=alert()).json()["ok"] is True


def test_no_short_selling(make):
    client, _, _ = make()
    r = client.post("/webhook", content=alert(side="sell", id="s0"))
    assert "no short selling" in r.json()["blocked"]
    assert client.post("/webhook", content=alert(id="b1")).json()["ok"] is True           # buy 2
    assert client.post("/webhook", content=alert(side="sell", id="s1")).json()["ok"] is True  # sell 2


def test_broker_unreachable_fails_safe(make):
    class Down(PaperBroker):
        def market_open(self):
            raise httpx.ConnectError("no network")
    client, _, _ = make(broker=Down())
    assert client.post("/webhook", content=alert()).json()["blocked"].startswith("broker check failed")


def _fake_alpaca(seen):
    def handler(req: httpx.Request):
        seen.append(req)
        assert str(req.url).startswith(ALPACA_PAPER_URL)
        assert req.headers["APCA-API-KEY-ID"] == "PKTEST"
        if req.url.path == "/v2/clock":
            return httpx.Response(200, json={"is_open": True})
        if req.url.path.startswith("/v2/positions/"):
            return httpx.Response(404, json={"message": "position does not exist"})
        if req.method == "POST" and req.url.path == "/v2/orders":
            body = json.loads(req.content)
            return httpx.Response(200, json={"id": "o1", "status": "accepted", **body})
        if req.url.path == "/v2/orders/o1":
            return httpx.Response(200, json={"id": "o1", "symbol": "AAPL", "side": "buy", "qty": "2",
                                             "status": "filled", "filled_avg_price": "230.12"})
        return httpx.Response(404, json={"message": "nope"})
    return httpx.MockTransport(handler)


def test_alpaca_paper_broker_places_order(make):
    seen = []
    s = Settings(webhook_secret=SECRET, api_key="PKTEST", api_secret="x" * 20)
    broker = AlpacaPaperBroker(s, transport=_fake_alpaca(seen))
    client, notes, _ = make(broker=broker)
    r = client.post("/webhook", content=alert())
    assert r.json()["ok"] is True
    assert r.json()["order"]["filled_avg_price"] == "230.12"
    post = next(q for q in seen if q.method == "POST")
    body = json.loads(post.content)
    assert body["type"] == "market" and body["symbol"] == "AAPL" and body["client_order_id"].startswith("ft-")
    assert broker.position_qty("AAPL") == Decimal(0)


def test_alpaca_refuses_live_key():
    s = Settings(webhook_secret=SECRET, api_key="AKLIVEKEY", api_secret="x" * 20)
    with pytest.raises(RuntimeError, match="LIVE"):
        AlpacaPaperBroker(s)


def test_alpaca_needs_keys():
    with pytest.raises(RuntimeError):
        AlpacaPaperBroker(Settings(webhook_secret=SECRET))
