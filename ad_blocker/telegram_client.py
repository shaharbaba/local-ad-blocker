"""Minimal Telegram Bot API client: load credentials from a local (never
committed) config file, and send notification messages.

Telegram notifications are entirely optional -- if no config file exists,
notify() is a no-op that returns False. This must never raise: a failed
notification must not crash whatever is reporting its own failure.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

logger = logging.getLogger("ad_blocker.telegram")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "telegram_config.json"
DEFAULT_COOLDOWN_STATE_PATH = PROJECT_ROOT / ".telegram_notify_state.json"
API_BASE = "https://api.telegram.org"


@dataclass
class TelegramConfig:
    bot_token: str
    chat_id: str


def load_config(path: Optional[str] = None) -> Optional[TelegramConfig]:
    config_path = Path(path) if path else DEFAULT_CONFIG_PATH
    if not config_path.exists():
        return None
    try:
        data = json.loads(config_path.read_text(encoding="utf-8"))
        return TelegramConfig(bot_token=str(data["bot_token"]), chat_id=str(data["chat_id"]))
    except Exception:
        logger.exception("Failed to load Telegram config from %s", config_path)
        return None


def send_message(config: TelegramConfig, text: str, timeout: float = 10.0) -> bool:
    """Best-effort send. Never raises."""
    url = f"{API_BASE}/bot{config.bot_token}/sendMessage"
    payload = urllib.parse.urlencode({"chat_id": config.chat_id, "text": text}).encode()
    try:
        req = urllib.request.Request(url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception:
        logger.exception("Failed to send Telegram notification")
        return False


def _cooldown_ok(state_path: Path, cooldown_seconds: float) -> bool:
    if cooldown_seconds <= 0:
        return True
    try:
        last_sent = json.loads(state_path.read_text(encoding="utf-8")).get("last_sent", 0)
    except Exception:
        last_sent = 0
    return (time.time() - last_sent) >= cooldown_seconds


def _record_sent(state_path: Path) -> None:
    try:
        state_path.write_text(json.dumps({"last_sent": time.time()}), encoding="utf-8")
    except Exception:
        logger.exception("Failed to persist Telegram notification cooldown state")


def notify(
    text: str,
    config_path: Optional[str] = None,
    cooldown_seconds: float = 300.0,
    state_path: Optional[str] = None,
) -> bool:
    """Send a notification, unless one was already sent within
    `cooldown_seconds` -- protects against flooding Telegram (and getting
    the bot rate-limited) if the service is stuck in a crash loop."""
    config = load_config(config_path)
    if config is None:
        return False

    state = Path(state_path) if state_path else DEFAULT_COOLDOWN_STATE_PATH
    if not _cooldown_ok(state, cooldown_seconds):
        logger.info("Skipping Telegram notification (cooldown active): %s", text)
        return False

    sent = send_message(config, text)
    if sent:
        _record_sent(state)
    return sent
