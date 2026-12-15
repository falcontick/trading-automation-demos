"""FalconTick Demo 2 — TradingView alert -> Alpaca PAPER stock order.

Endpoints
  POST /webhook  TradingView posts the alert here
  GET  /health   machine check: {"ok": true, ...}
  GET  /         small status page (last events, limits, kill switch)
"""
import html
import json
import logging
import time
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError

from . import guard
from .alerts import Alert
from .broker import Broker, make_broker
from .config import Settings, load_settings
from .journal import Journal
from .notify import Notifier

log = logging.getLogger("ftbot")
MAX_BODY_BYTES = 4096


def create_app(settings: Optional[Settings] = None, broker: Optional[Broker] = None,
               notifier: Optional[Notifier] = None) -> FastAPI:
    settings = settings or load_settings()
    journal = Journal(settings.db_path)
    broker = broker or make_broker(settings)
    notifier = notifier or Notifier(settings)
    started = time.time()

    def broker_checks(alert: Alert) -> Optional[str]:
        """Checks that need the broker: market hours and no accidental short selling."""
        if settings.market_hours_only and not broker.market_open():
            return "US market is closed"
        if alert.side == "sell" and not settings.allow_short:
            held = broker.position_qty(alert.symbol)
            if alert.qty > held:
                return f"sell {alert.qty} {alert.symbol} but only {held} held (no short selling)"
        return None

    app = FastAPI(title="FalconTick Demo 2", docs_url=None, redoc_url=None)

    @app.post("/webhook")
    async def webhook(request: Request):
        raw = await request.body()
        if len(raw) > MAX_BODY_BYTES:
            return JSONResponse({"ok": False, "error": "body too large"}, status_code=413)
        try:
            data = json.loads(raw)  # TradingView often sends JSON as text/plain
            alert = Alert(**data)
        except (ValueError, TypeError, ValidationError) as exc:
            reason = exc.errors()[0]["msg"] if isinstance(exc, ValidationError) else "invalid JSON"
            journal.record(status="rejected", reason=f"bad alert: {reason}")
            return JSONResponse({"ok": False, "error": f"bad alert: {reason}"}, status_code=400)

        common = dict(alert_id=alert.id, symbol=alert.symbol, side=alert.side,
                      qty=alert.qty, price=alert.price)

        blocked = guard.check(alert, settings, journal)
        if not blocked:
            try:
                blocked = broker_checks(alert)
            except Exception as exc:  # noqa: BLE001 - broker unreachable: fail safe, don't trade
                log.exception("broker check failed")
                blocked = f"broker check failed: {str(exc)[:120]}"
        if blocked == "bad secret":
            journal.record(status="rejected", reason=blocked)  # don't store payload details
            return JSONResponse({"ok": False, "error": "unauthorised"}, status_code=401)
        if blocked:
            journal.record(status="rejected", reason=blocked, **common)
            notifier.send(f"BLOCKED {alert.side} {alert.qty} {alert.symbol}: {blocked}")
            return {"ok": False, "blocked": blocked}

        try:
            order = broker.place(alert)
        except Exception as exc:  # noqa: BLE001 - report every exchange failure
            journal.record(status="error", reason=str(exc)[:300], **common)
            notifier.send(f"ERROR {alert.side} {alert.qty} {alert.symbol}: {exc}")
            log.exception("order failed")
            return JSONResponse({"ok": False, "error": "order failed"}, status_code=502)

        journal.record(status="filled", reason=broker.name, detail=order, **common)
        notifier.send(f"FILLED {alert.side} {alert.qty} {alert.symbol} @ ~{alert.price} via {broker.name}")
        return {"ok": True, "order": order}

    @app.get("/health")
    def health():
        return {
            "ok": True,
            "mode": broker.name,
            "kill_switch": settings.kill_switch_file.exists(),
            "uptime_s": int(time.time() - started),
        }

    @app.get("/", response_class=HTMLResponse)
    def status_page():
        rows = []
        for e in journal.recent(25):
            when = datetime.fromtimestamp(e["ts"], tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            cells = [when, e["status"], e["side"] or "", e["qty"] or "", e["symbol"] or "",
                     e["price"] or "", e["reason"] or ""]
            css = {"filled": "ok", "rejected": "warn", "error": "bad"}.get(e["status"], "")
            rows.append(f'<tr class="{css}">' + "".join(f"<td>{html.escape(str(c))}</td>" for c in cells) + "</tr>")
        kill = settings.kill_switch_file.exists()
        body = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="2">
<title>FalconTick Demo 2 — status</title>
<style>
body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f5f7fa;color:#0b1f3a}}
header{{background:#0b1f3a;color:#fff;padding:18px 24px}} header b{{color:#e0a100}}
main{{padding:20px 24px;max-width:1000px}} .cards{{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:18px}}
.card{{background:#fff;border-radius:10px;padding:12px 16px;box-shadow:0 1px 3px #0001;min-width:140px}}
.card small{{color:#667;display:block}} .card span{{font-size:20px;font-weight:600}}
table{{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden;font-size:14px}}
th,td{{padding:8px 10px;text-align:left;border-bottom:1px solid #eef}} th{{background:#eef2f7}}
tr.ok td:nth-child(2){{color:#137333;font-weight:600}} tr.warn td:nth-child(2){{color:#b06000;font-weight:600}}
tr.bad td:nth-child(2){{color:#c5221f;font-weight:600}} .note{{color:#667;font-size:13px;margin-top:14px}}
</style></head><body>
<header>Falcon<b>Tick</b> · Demo 2 — TradingView alert → {html.escape(broker.name)} order</header>
<main><div class="cards">
<div class="card"><small>Mode</small><span>{html.escape(broker.name)}</span></div>
<div class="card"><small>Kill switch</small><span>{"ON ⛔" if kill else "off ✅"}</span></div>
<div class="card"><small>Max order</small><span>${settings.max_order_usd:,.0f}</span></div>
<div class="card"><small>Max orders/day</small><span>{settings.max_orders_per_day}</span></div>
<div class="card"><small>Symbols</small><span>{html.escape(", ".join(sorted(settings.allowed_symbols)))}</span></div>
</div>
<table><tr><th>Time (UTC)</th><th>Result</th><th>Side</th><th>Qty</th><th>Symbol</th><th>Price</th><th>Note</th></tr>
{''.join(rows) or '<tr><td colspan="7">No alerts yet.</td></tr>'}</table>
<p class="note">Demo only — Alpaca paper trading, no real money. Page refreshes every 2 s.</p>
</main></body></html>"""
        return HTMLResponse(body)

    return app
