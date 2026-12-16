# Trading automation demos

Small, safe examples of connecting TradingView alerts to a broker or exchange,
written in Python. Each demo runs on a **paper simulator or a test account
only**: none of this code can trade real money.

▶ **Video walkthrough (3 min):** [Stop Placing Your Chart Signals by Hand — Let the Bot Do It](https://youtu.be/IY2UB7lCMGY)

🤖 **Want a ready-to-run version?** [FalconTick Webhook Bot Pro](https://falcontick.gumroad.com/l/webhook-bot-pro) ($39): TradingView alerts → Binance, Bybit or OKX, with paper/testnet/live modes, daily loss stop, kill switch and Telegram control.

🛠 **Want this built for your own strategy?** Hire FalconTick on Fiverr: [TradingView → Binance / Bybit / OKX bot](https://fiverr.com/s/xrE6awa) · [IBKR / Schwab / Alpaca API bot](https://fiverr.com/s/bkegxVq)

| Folder | What it shows |
|---|---|
| [`demo1-tv-webhook-bot`](demo1-tv-webhook-bot) | TradingView alert → crypto exchange **testnet** order (via ccxt), with safety checks, a trade journal, a status page and optional Telegram messages |
| [`demo2-tv-alpaca-bot`](demo2-tv-alpaca-bot) | TradingView alert → US stock order on an **Alpaca paper** account, with market-hours and no-short checks |
| [`tradingview-webhook-alert-builder`](tradingview-webhook-alert-builder) | Pine Script v6 indicator that builds a clean JSON webhook message with a duplicate-safe ID |

## Safety checks used in the bots

- Shared secret on every alert (constant-time compare)
- Duplicate alert blocking by unique ID
- Allowed-symbol list, maximum order size, maximum orders per day, cooldown
- Kill switch file that blocks all orders
- Every decision logged to a SQLite journal

## Important

- These are **demos**: example triggers, not trading strategies.
- No trading advice is given and nothing here says anything about future results.
- Never commit your `.env` file. Use test or paper keys only, without withdrawal permission.

## Licence

MIT, see [LICENSE](LICENSE).
