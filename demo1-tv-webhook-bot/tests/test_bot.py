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
    body = {"secret": SECRET, "symbol": "BINANCE:BTCUSDT", "side": "buy",
            "qty": "0.001", "price": "60000", "id": "a1"}
    body.update(kw)
    return json.dumps(body)


@pytest.mark.parametrize("raw,expected", [
    ("BINANCE:BTCUSDT", "BTC/USDT"), ("BTCUSDT.P", "BTC/USDT"),
    ("ethusdt", "ETH/USDT"), ("BTC/USDT", "BTC/USDT"), ("SOLUSD", "SOL/USD"),
])
def test_normalise_symbol(raw, expected):
    assert normalise_symbol(raw) == expected


def test_good_alert_is_filled_on_paper(make):
    client, notes, _ = make()
    r = client.post("/webhook", content=alert(), headers={"content-type": "text/plain"})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert r.json()["order"]["symbol"] == "BTC/USDT"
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
    r = client.post("/webhook", content=alert(symbol="DOGEUSDT"))
    assert r.json()["blocked"].startswith("symbol DOGE/USDT not allowed")


def test_order_too_big(make):
    client, _, _ = make(max_order_usd=50.0)
    r = client.post("/webhook", content=alert())  # 0.001 * 60000 = $60
    assert "above the $50.00 limit" in r.json()["blocked"]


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
    assert page.status_code == 200 and "BTC/USDT" in page.text and "FalconTick" in page.text
    assert client.get("/health").json()["mode"] == "paper"


def test_status_page_escapes_html(make):
    client, _, _ = make()
    client.post("/webhook", content=alert(symbol="<script>USDT"))
    assert "<script>" not in client.get("/").text


def test_short_secret_rejected(monkeypatch):
    from bot.config import load_settings
    monkeypatch.setenv("WEBHOOK_SECRET", "short")
    with pytest.raises(RuntimeError):
        load_settings(Path("/nonexistent/.env"))
