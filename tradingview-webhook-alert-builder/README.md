# Webhook Alert Builder (TradingView, Pine Script v6)

Builds a clean, machine-readable JSON message from a TradingView alert, so an
external program (for example the bots in this repo) can read it reliably.

## What it does

- Sends one JSON message per confirmed signal with `alert()`, only after the bar closes.
- Adds a unique `id` (symbol + side + bar time), so the receiver can ignore duplicate deliveries.
- Shows a preview of the message on the chart. The secret is always masked.

## Message format

```json
{"secret":"...","symbol":"EXCHANGE:TICKER","side":"buy|sell","qty":"0.001","price":"<close>","id":"<symbol>-<side>-<bar time>"}
```

## The example trigger

The fast/slow EMA cross is only a placeholder so the script produces messages.
It is not a strategy. Replace the `buySig` and `sellSig` lines with your own conditions.

## How to use

1. TradingView → Pine Editor → new indicator → paste `webhook_alert_builder.pine` → Save → Add to chart.
2. Settings: set the order quantity and, if your receiver checks one, the webhook secret.
3. Create alert → Condition: this script → **Any alert() function call**.
4. Notifications → Webhook URL → your receiver's address (needs a TradingView plan with webhooks). Leave the message box as is.

## Safety notes

- Never share a chart or screenshot with the secret filled in.
- Test with a paper or test account first.
- Educational tool. Not trading advice.
