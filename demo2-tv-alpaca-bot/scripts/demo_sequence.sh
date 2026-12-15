#!/bin/bash
# Fires a scripted set of TradingView-style alerts at the local Demo 2 bot, for the demo video.
# Alpaca PAPER only. Run during US market hours (8:00 PM - 2:30 AM India time in winter).
# 4 fills + 2 safety blocks.
cd "$(dirname "$0")/.."
S=$(grep ^WEBHOOK_SECRET= .env | cut -d= -f2-)
URL=${URL:-http://127.0.0.1:8766/webhook}
RUN=vid-$(date +%s)
P_AAPL=${P_AAPL:-337}; P_SPY=${P_SPY:-708}; P_MSFT=${P_MSFT:-437}
send() { echo ">> $1"; curl -s -m 30 -X POST "$URL" -H 'Content-Type: text/plain' -d "$2"; echo; sleep "${3:-6}"; }
send "1. BUY 2 AAPL (FILL)"                 "{\"secret\":\"$S\",\"symbol\":\"NASDAQ:AAPL\",\"side\":\"buy\",\"qty\":\"2\",\"price\":\"$P_AAPL\",\"id\":\"$RUN-1\"}"
send "2. BUY 1 SPY (FILL)"                  "{\"secret\":\"$S\",\"symbol\":\"AMEX:SPY\",\"side\":\"buy\",\"qty\":\"1\",\"price\":\"$P_SPY\",\"id\":\"$RUN-2\"}"
send "3. SELL 1 MSFT - none held (NO SHORT)" "{\"secret\":\"$S\",\"symbol\":\"NASDAQ:MSFT\",\"side\":\"sell\",\"qty\":\"1\",\"price\":\"$P_MSFT\",\"id\":\"$RUN-3\"}"
send "4. BUY 100 SPY (TOO BIG)"             "{\"secret\":\"$S\",\"symbol\":\"AMEX:SPY\",\"side\":\"buy\",\"qty\":\"100\",\"price\":\"$P_SPY\",\"id\":\"$RUN-4\"}"
send "5. SELL 2 AAPL (FILL)"                "{\"secret\":\"$S\",\"symbol\":\"NASDAQ:AAPL\",\"side\":\"sell\",\"qty\":\"2\",\"price\":\"$P_AAPL\",\"id\":\"$RUN-5\"}"
send "6. SELL 1 SPY (FILL)"                 "{\"secret\":\"$S\",\"symbol\":\"AMEX:SPY\",\"side\":\"sell\",\"qty\":\"1\",\"price\":\"$P_SPY\",\"id\":\"$RUN-6\"}" 1
echo "done"
