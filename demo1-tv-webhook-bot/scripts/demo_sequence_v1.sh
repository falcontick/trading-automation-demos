#!/bin/bash
# Fires a scripted set of TradingView-style alerts at the local bot, for the demo video.
# Testnet only (the bot refuses to run otherwise). Usage: scripts/demo_sequence.sh
cd "$(dirname "$0")/.."
S=$(grep ^WEBHOOK_SECRET= .env | cut -d= -f2-)
URL=${URL:-http://127.0.0.1:8765/webhook}
RUN=vid-$(date +%s)
send() { echo ">> $1"; curl -s -m 30 -X POST "$URL" -H 'Content-Type: text/plain' -d "$2"; echo; sleep "${3:-7}"; }
send "1. BUY 0.001 BTC (should FILL)"        "{\"secret\":\"$S\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"buy\",\"qty\":\"0.001\",\"price\":\"46900\",\"id\":\"$RUN-1\"}"
send "2. Same alert again (DUPLICATE, blocked)" "{\"secret\":\"$S\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"buy\",\"qty\":\"0.001\",\"price\":\"46900\",\"id\":\"$RUN-1\"}"
send "3. Huge order 1 BTC (TOO BIG, blocked)"   "{\"secret\":\"$S\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"buy\",\"qty\":\"1\",\"price\":\"46900\",\"id\":\"$RUN-3\"}"
send "4. DOGE (NOT ALLOWED, blocked)"           "{\"secret\":\"$S\",\"symbol\":\"BINANCE:DOGEUSDT\",\"side\":\"buy\",\"qty\":\"100\",\"price\":\"0.4\",\"id\":\"$RUN-4\"}"
send "5. Wrong secret (REJECTED)"               "{\"secret\":\"not-the-secret-123456\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"buy\",\"qty\":\"0.001\",\"price\":\"46900\",\"id\":\"$RUN-5\"}"
send "6. SELL 0.001 BTC (should FILL)"       "{\"secret\":\"$S\",\"symbol\":\"BINANCE:BTCUSDT\",\"side\":\"sell\",\"qty\":\"0.001\",\"price\":\"46900\",\"id\":\"$RUN-6\"}" 1
echo "done"
