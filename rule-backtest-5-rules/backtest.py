"""
5 popular trading rules vs. buy & hold — Bitcoin (BTC/USDT) and the S&P 500 (SPY).

From the FalconTick video "I Tested 5 Popular Trading Rules on Real Data".
Educational only. Past results do not predict future results. Not financial advice.

How it works
- Daily closes. BTC/USDT from Binance, SPY adjusted closes (dividends included) from Yahoo Finance.
- A signal on a day's close is traded the NEXT day (no look-ahead).
- Long or cash only, no leverage.
- Fees per side: BTC 0.10%, SPY 0.02%. Taxes and slippage are not included.

Run:
    pip install pandas numpy requests
    python backtest.py                      # last 1 year and last 5 years
    python backtest.py --end 2026-12-16     # fix the end date to repeat the video's test

Test your own rule: add it to rules() below. A rule is a Series of 1 (in the market) / 0 (cash).
"""
import argparse, json, os, time
import numpy as np
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "data")
UA = {"User-Agent": "Mozilla/5.0 (rule-backtest)"}


# ---------------- data ----------------
def load_btc(refresh=False):
    """BTC/USDT daily closes from Binance since 2018 (cached in ./data)."""
    path = os.path.join(CACHE, "btc_1d.json")
    if refresh or not os.path.exists(path):
        rows, start = [], int(pd.Timestamp("2018-01-01").timestamp() * 1000)
        while True:
            url = f"https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1d&limit=1000&startTime={start}"
            part = requests.get(url, headers=UA, timeout=30).json()
            if not part:
                break
            rows += part
            start = part[-1][0] + 86_400_000
            if len(part) < 1000:
                break
            time.sleep(0.3)
        os.makedirs(CACHE, exist_ok=True)
        json.dump(rows, open(path, "w"))
    rows = json.load(open(path))
    s = pd.Series([float(r[4]) for r in rows], index=pd.to_datetime([r[0] for r in rows], unit="ms"), name="close")
    return s[~s.index.duplicated()]


def load_spy(refresh=False):
    """SPY daily adjusted closes from Yahoo Finance, last 10 years (cached in ./data)."""
    path = os.path.join(CACHE, "spy_1d.json")
    if refresh or not os.path.exists(path):
        url = "https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=10y&interval=1d&events=div,split"
        j = requests.get(url, headers=UA, timeout=30).json()
        os.makedirs(CACHE, exist_ok=True)
        json.dump(j, open(path, "w"))
    j = json.load(open(path))["chart"]["result"][0]
    idx = pd.to_datetime(j["timestamp"], unit="s").normalize()
    return pd.Series(j["indicators"]["adjclose"][0]["adjclose"], index=idx, name="close").dropna()


# ---------------- indicators ----------------
def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def stateful(entry, exit_):
    """Enter when `entry` is true, stay in until `exit_` is true."""
    pos, out = 0, []
    for e, x in zip(entry, exit_):
        if pos == 0 and e:
            pos = 1
        elif pos == 1 and x:
            pos = 0
        out.append(pos)
    return pd.Series(out, index=entry.index)


# ---------------- the 5 rules (add your own here) ----------------
def rules(c, dip):
    s200, s50 = c.rolling(200).mean(), c.rolling(50).mean()
    r = rsi(c)
    hi20, lo10 = c.rolling(20).max().shift(1), c.rolling(10).min().shift(1)
    dip_day = c.pct_change() <= -dip
    return {
        "Buy & hold": pd.Series(1, index=c.index),
        "1. Above 200-day average": (c > s200).astype(int),
        "2. Golden cross 50/200": (s50 > s200).astype(int),
        "3. RSI <30 buy, >70 sell": stateful(r < 30, r > 70),
        "4. 20-day breakout (exit 10-day low)": stateful(c > hi20, c < lo10),
        f"5. Buy the dip (-{dip*100:.0f}% day, hold 5d)": dip_day.astype(int).rolling(5).max().fillna(0).astype(int),
    }


# ---------------- backtest ----------------
def run(c, pos, fee, start, end):
    p = pos.shift(1).fillna(0)                 # trade on the NEXT day
    r = c.pct_change().fillna(0)
    trades = p.diff().abs().fillna(0)
    net = p * r - trades * fee
    m = (c.index >= start) & (c.index <= end)
    net, p = net[m], p[m]
    eq = (1 + net).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    wins = n = 0
    inpos, e0 = False, 1.0
    for i, pp in enumerate(p):
        if pp == 1 and not inpos:
            inpos, e0 = True, (eq.iloc[i - 1] if i else 1.0)
        if pp == 0 and inpos:
            inpos = False
            n += 1
            wins += eq.iloc[i - 1] > e0
    if inpos:
        n += 1
        wins += eq.iloc[-1] > e0
    return dict(ret=eq.iloc[-1] - 1, dd=dd, trades=n, win=(wins / n if n else float("nan")), inmkt=p.mean())


def table(name, c, fee, dip, start, end):
    print(f"\n=== {name}  {start.date()} -> {end.date()}  (fee {fee*100:.2f}% per side)")
    print(f"{'rule':42s} {'return':>8s} {'max DD':>8s} {'trades':>6s} {'win%':>6s} {'in mkt':>7s}")
    for k, v in rules(c, dip).items():
        s = run(c, v, fee, start, end)
        win = 0 if s["win"] != s["win"] else s["win"] * 100
        print(f"{k:42s} {s['ret']*100:7.1f}% {s['dd']*100:7.1f}% {s['trades']:6d} {win:5.0f}% {s['inmkt']*100:6.0f}%")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", help="last date of the test, YYYY-MM-DD (default: latest data)")
    ap.add_argument("--refresh", action="store_true", help="download fresh data")
    a = ap.parse_args()
    btc, spy = load_btc(a.refresh), load_spy(a.refresh)
    end = pd.Timestamp(a.end) if a.end else min(btc.index[-1], spy.index[-1])
    for years in (1, 5):
        start = end - pd.Timedelta(days=365 * years)
        table(f"Bitcoin {years}y", btc, 0.001, 0.05, start, end)
        table(f"S&P 500 (SPY) {years}y", spy, 0.0002, 0.02, start, end)
    print("\nEducational only. Past results do not predict future results. Not financial advice.")
