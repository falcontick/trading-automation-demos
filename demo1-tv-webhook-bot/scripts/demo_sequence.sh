#!/bin/bash
# Fires a scripted set of TradingView-style alerts at the local bot, for the demo video.
# Testnet only (the bot refuses to run otherwise). 4 fills + 2 safety blocks.
cd "$(dirname "$0")/.."
S=$(grep ^WEBHOOK_SECRET= .env | cut -d= -f2-)
URL=${URL:-http://127.0.0.1:8765/webhook}
RUN=vid-$(date +%s)
send() { echo ">> $1"; curl -s -m 30 -X POST "$URL" -H 'Content-Type: text/plain' -d "$2"; echo; sleep "${3:-6}"; }
send "1. BUY 0.001 BTC (FILL)"              "{\"secret\":\"$S\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"buy\",\"qty\":\"0.001\",\"price\":\"46900\",\"id\":\"$RUN-1\"}"
send "2. BUY 0.05 ETH (FILL)"               "{\"secret\":\"$S\",\"symbol\":\"BINANCE:ETHUSDT\",\"side\":\"buy\",\"qty\":\"0.05\",\"price\":\"1454\",\"id\":\"$RUN-2\"}"
send "3. Same BTC alert again (DUPLICATE)"  "{\"secret\":\"$S\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"buy\",\"qty\":\"0.001\",\"price\":\"46900\",\"id\":\"$RUN-1\"}"
send "4. Huge order 1 BTC (TOO BIG)"        "{\"secret\":\"$S\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"buy\",\"qty\":\"1\",\"price\":\"46900\",\"id\":\"$RUN-4\"}"
send "5. SELL 0.001 BTC (FILL)"             "{\"secret\":\"$S\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"sell\",\"qty\":\"0.001\",\"price\":\"46900\",\"id\":\"$RUN-5\"}"
send "6. SELL 0.05 ETH (FILL)"              "{\"secret\":\"$S\",\"symbol\":\"BINANCE:ETHUSDT\",\"side\":\"sell\",\"qty\":\"0.05\",\"price\":\"1454\",\"id\":\"$RUN-6\"}" 1
echo "done"
