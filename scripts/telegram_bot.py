#!/usr/bin/env python3
"""Telegram bot: check status, restart, and view recent logs for the local
ad-blocker DNS server from your phone -- no monitor needed.

Only understands a FIXED set of commands (/status /restart /logs /help)
and only replies to the single chat id configured in telegram_config.json.
There is no general command-execution path -- anything else is ignored.

Setup: see README.md "Control it from your phone via Telegram".

Usage:
    python3 scripts/telegram_bot.py
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ad_blocker.health import check
from ad_blocker.service_control import restart_service, tail_log
from ad_blocker.telegram_client import API_BASE, TelegramConfig, load_config, send_message

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOG_FILE = PROJECT_ROOT / "ad_blocker.log"
DEFAULT_OFFSET_FILE = PROJECT_ROOT / ".telegram_bot_offset.json"

logger = logging.getLogger("ad_blocker.telegram_bot")

HELP_TEXT = (
    "Available commands:\n"
    "/status - check whether ad-blocking is actually working right now\n"
    "/restart - restart the ad-blocker service\n"
    "/logs [n] - show the last n log lines (default 20, max 200)\n"
    "/help - show this message"
)


def is_authorized(chat_id: str, allowed_chat_id: str) -> bool:
    return str(chat_id) == str(allowed_chat_id)


def handle_command(text: str, dns_host: str, dns_port: int, log_file: Path) -> str:
    text = (text or "").strip()
    parts = text.split()
    command = parts[0].lower().lstrip("/") if parts else ""
    args = parts[1:]

    if command == "status":
        _, lines = check(dns_host, dns_port)
        return "\n".join(lines)
    if command == "restart":
        return restart_service()
    if command == "logs":
        n = 20
        if args:
            try:
                n = int(args[0])
            except ValueError:
                pass
        return tail_log(log_file, n)
    if command in ("help", "start", ""):
        return HELP_TEXT
    return f"Unknown command: /{command}\n\n{HELP_TEXT}"


def get_updates(config: TelegramConfig, offset: Optional[int], timeout: int = 30) -> dict:
    params = {"timeout": timeout}
    if offset is not None:
        params["offset"] = offset
    url = f"{API_BASE}/bot{config.bot_token}/getUpdates?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=timeout + 10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_offset(path: Path) -> Optional[int]:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("offset")
    except Exception:
        return None


def save_offset(path: Path, offset: int) -> None:
    try:
        path.write_text(json.dumps({"offset": offset}), encoding="utf-8")
    except Exception:
        logger.exception("Failed to persist Telegram update offset")


def run(config: TelegramConfig, args) -> int:
    offset_path = Path(args.offset_file)
    offset = load_offset(offset_path)

    logger.info("Telegram bot started. Listening for commands from chat id %s.", config.chat_id)
    send_message(config, "✅ Local Ad Blocker Telegram bot is online. Send /help for commands.")

    while True:
        try:
            data = get_updates(config, offset)
        except Exception:
            logger.exception("getUpdates failed, retrying in 10s")
            time.sleep(10)
            continue

        for update in data.get("result", []):
            offset = update["update_id"] + 1
            save_offset(offset_path, offset)

            message = update.get("message") or update.get("edited_message")
            if not message or "text" not in message:
                continue

            chat_id = str(message["chat"]["id"])
            if not is_authorized(chat_id, config.chat_id):
                logger.warning("Ignoring message from unauthorized chat id %s", chat_id)
                continue

            reply = handle_command(message["text"], args.dns_host, args.dns_port, Path(args.log_file))
            send_message(config, reply)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--telegram-config", default=None)
    parser.add_argument("--dns-host", default="127.0.0.1")
    parser.add_argument("--dns-port", type=int, default=53)
    parser.add_argument("--log-file", default=str(DEFAULT_LOG_FILE))
    parser.add_argument("--offset-file", default=str(DEFAULT_OFFSET_FILE))
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    config = load_config(args.telegram_config)
    if config is None:
        logger.error("No telegram_config.json found (or it's invalid) -- see README for setup.")
        return 1

    return run(config, args)


if __name__ == "__main__":
    raise SystemExit(main())
