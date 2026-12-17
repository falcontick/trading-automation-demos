# 5 popular trading rules vs. buy & hold

The test code from the FalconTick video **"I Tested 5 Popular Trading Rules on Real Data"**.
Video: https://youtu.be/3G6t-wnghXk

It tests 5 rules against buy & hold on **Bitcoin (BTC/USDT)** and the **S&P 500 (SPY)**, over 1 year and 5 years:

1. Above the 200-day average
2. Golden cross (50-day above 200-day)
3. RSI 30/70 (buy below 30, sell above 70)
4. 20-day breakout (buy a new 20-day high, sell a new 10-day low)
5. Buy the dip (after a −5% day on BTC / −2% day on SPY, hold 5 days)

## Run it

```bash
pip install pandas numpy requests
python backtest.py --end 2026-12-16   # same period as the video
python backtest.py                    # up to the latest data
```

The first run downloads daily data (Binance for BTC, Yahoo Finance for SPY) into `./data`. Use `--refresh` to download again.

## Rules of the test

- A signal on a day's close is traded the **next** day (no look-ahead).
- Long or cash only. No leverage.
- Fees per side: 0.10% BTC, 0.02% SPY. Taxes and slippage are not included.

## Test your own rule

Add it to `rules()` in `backtest.py`. A rule is a Series of `1` (in the market) or `0` (cash), one value per day.

---

Educational only. Past results do not predict future results. This is not financial advice.
