"""Telegram notifications. Silently does nothing when not configured,
and never lets a Telegram problem stop an order from being handled."""
import logging

import httpx

from .config import Settings

log = logging.getLogger("ftbot.notify")


class Notifier:
    def __init__(self, settings: Settings):
        self._s = settings

    def send(self, text: str) -> None:
        if not self._s.telegram_enabled:
            log.info("telegram off: %s", text)
            return
        try:
            httpx.post(
                f"https://api.telegram.org/bot{self._s.telegram_token}/sendMessage",
                json={"chat_id": self._s.telegram_chat_id, "text": f"[{self._s.label}] {text}"},
                timeout=5,
            )
        except Exception as exc:  # noqa: BLE001 - notifications must never crash the bot
            log.warning("telegram send failed: %s", exc)
