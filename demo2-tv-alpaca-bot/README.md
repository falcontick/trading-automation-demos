# FalconTick Demo 2 — TradingView alert → Alpaca PAPER stock order

![status page and Telegram alerts](docs/thumb-demo2-fiverr.jpg)

A small, safe bot: a TradingView alert arrives, safety checks run, and a market order is
placed on **Alpaca paper trading** (fake money, real US market prices). Every event is
journaled, shown on a status page, and sent to Telegram.

**Paper only.** The Alpaca paper URL is hard-coded and live keys (starting `AK`) are refused.

## Safety checks (before any order)
1. Secret in the alert must match (wrong secret → 401, nothing stored)
2. Kill switch file → everything blocked
3. Allowed symbols only (default AAPL, MSFT, SPY, QQQ)
4. Max order size in USD (default $1,000)
5. Duplicate alert id ignored (and Alpaca `client_order_id` blocks repeats too)
6. Max orders per day, cooldown per symbol
7. **US market must be open** (Alpaca clock)
8. **No accidental short selling** — a sell bigger than the shares held is blocked
9. If Alpaca can't be reached for these checks → **no trade** (fail safe)

## Run
```bash
python3 -m venv .venv && .venv/bin/pip install fastapi uvicorn httpx pydantic pytest
cp .env.example .env      # fill in; DRY_RUN=true works without any keys
.venv/bin/python -m pytest -q
.venv/bin/python main.py  # http://127.0.0.1:8766
```

TradingView alert message:
```json
{"secret":"<WEBHOOK_SECRET>","symbol":"{{ticker}}","side":"{{strategy.order.action}}",
 "qty":"{{strategy.order.contracts}}","price":"{{close}}","id":"{{timenow}}"}
```

Not investment advice. A tool only; the user's own strategy, account and decisions.
