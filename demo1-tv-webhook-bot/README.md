# FalconTick Demo 1 — TradingView alert → exchange order (paper / testnet)

A small, safe webhook bot: TradingView fires an alert, the bot checks it
against safety limits, places the order on a **paper simulator or an exchange
testnet**, logs everything, and (optionally) pings Telegram.

![status page](docs/status-page.png)

> Demo only. This code cannot trade real money: live mode does not exist,
> and testnet mode refuses to start unless the exchange is in sandbox mode.

## What it does

```
TradingView alert ──POST /webhook──▶ parse ─▶ safety checks ─▶ paper / testnet order
                                                   │                    │
                                                   ▼                    ▼
                                             journal (SQLite)    Telegram message
                                                   │
                                                   ▼
                                      status page  /   health check  /health
```

## Safety checks (run before every order)

| Check | Default |
|---|---|
| Shared secret in every alert (constant-time compare) | required, 16+ chars |
| Kill switch: create a file `KILL_SWITCH` → all orders blocked | off |
| Only allowed symbols | BTC/USDT, ETH/USDT |
| Max size of one order | $200 |
| Max orders per UTC day | 20 |
| Cooldown per symbol | 5 s |
| Duplicate alert id ignored (TradingView can resend) | on |
| Exchange errors reported, never crash the bot | on |

## Run it (2 minutes)

```bash
python3 -m venv .venv
.venv/bin/pip install fastapi uvicorn ccxt httpx pytest
cp .env.example .env          # then set WEBHOOK_SECRET to a long random string
.venv/bin/python main.py      # http://127.0.0.1:8080  (status page)
.venv/bin/python -m pytest -q # 18 tests
```

Send a test alert:

```bash
curl -X POST http://127.0.0.1:8080/webhook -H 'content-type: text/plain' \
  -d '{"secret":"<your secret>","symbol":"BINANCE:BTCUSDT","side":"buy","qty":"0.001","price":"60000","id":"test-1"}'
```

## TradingView alert message

Webhook URL: `https://<your-server>/webhook`  (TradingView needs a public HTTPS URL)

```json
{"secret":"<WEBHOOK_SECRET>","symbol":"{{ticker}}","side":"{{strategy.order.action}}",
 "qty":"{{strategy.order.contracts}}","price":"{{close}}","id":"{{timenow}}"}
```

## Testnet mode

Set `DRY_RUN=false`, `EXCHANGE=binance` (spot testnet at testnet.binance.vision — log in with GitHub, generate an HMAC key) or `bybit`, and a **testnet** API key
with trade permission only (no withdrawals). The bot switches ccxt into sandbox
mode and refuses to start if that fails.

## Files

| File | Job |
|---|---|
| `bot/alerts.py` | Parse TradingView JSON, normalise symbols (`BINANCE:BTCUSDT.P` → `BTC/USDT`) |
| `bot/guard.py` | All safety checks |
| `bot/broker.py` | Paper broker and testnet broker (ccxt) |
| `bot/journal.py` | SQLite log of every alert and result |
| `bot/notify.py` | Telegram messages |
| `bot/app.py` | Web endpoints and status page |

Built by FalconTick — trading automation that stays up. https://falcontick.com
Tools only: no financial advice, no signals, no profit promises.
