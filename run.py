#!/usr/bin/env python3
"""Entry point for the local, opt-in ad-blocking DNS server.

Usage:
    python3 run.py                      # listen on 0.0.0.0:53 (needs root)
    python3 run.py --port 5353          # unprivileged port, for testing
    python3 run.py --blocklist path.txt --upstream 1.1.1.1

Always writes a rotating log file (default: ad_blocker.log next to this
script) in addition to the console, so it can be checked even when this
runs headless with no console attached (e.g. Windows Task Scheduler).
"""

from __future__ import annotations

import argparse
import logging
import logging.handlers
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ad_blocker.blocklist import Blocklist
from ad_blocker.server import AdBlockerDNSServer
from ad_blocker.telegram_client import notify

DEFAULT_BLOCKLIST = Path(__file__).resolve().parent / "blocklists" / "default_blocklist.txt"
DEFAULT_LOG_FILE = Path(__file__).resolve().parent / "ad_blocker.log"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="0.0.0.0", help="address to listen on (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=53, help="port to listen on (default: 53, needs root)")
    parser.add_argument("--blocklist", default=str(DEFAULT_BLOCKLIST), help="path to blocklist file")
    parser.add_argument("--upstream", default="1.1.1.1", help="upstream DNS server for allowed queries")
    parser.add_argument("--upstream-port", type=int, default=53)
    parser.add_argument("--log-file", default=str(DEFAULT_LOG_FILE), help="path to the log file (rotates automatically)")
    parser.add_argument("--telegram-config", default=None,
                         help="path to telegram_config.json (default: telegram_config.json next to run.py). "
                              "If missing, Telegram notifications are silently skipped.")
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    level = logging.DEBUG if args.verbose else logging.INFO
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    root = logging.getLogger()
    root.setLevel(level)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)
    root.addHandler(console_handler)

    file_handler = logging.handlers.RotatingFileHandler(
        args.log_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    log = logging.getLogger("ad_blocker")

    blocklist = Blocklist()
    count = blocklist.load_file(args.blocklist)
    log.info("Loaded %d blocked domains from %s", count, args.blocklist)

    try:
        server = AdBlockerDNSServer(
            args.host,
            args.port,
            blocklist,
            upstream_host=args.upstream,
            upstream_port=args.upstream_port,
        )
    except OSError as exc:
        log.exception(
            "Could not bind %s:%s -- port already in use (Docker, a VPN client, "
            "and other DNS tools are common culprits) or missing permission "
            "(port 53 needs admin/root).", args.host, args.port,
        )
        notify(
            f"\U0001F534 Local Ad Blocker on {socket.gethostname()} failed to start: "
            f"could not bind {args.host}:{args.port} ({exc}). "
            f"Port may already be in use or permission is missing.",
            config_path=args.telegram_config,
        )
        return 1

    log.info("Ad-blocking DNS server listening on %s:%s (upstream=%s:%s)",
              args.host, args.port, args.upstream, args.upstream_port)
    log.info("Point a device's DNS at this machine's LAN IP to opt it in. "
              "No other device on the network is affected.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Shutting down (%s)", server.stats.summary())
    except Exception as exc:
        log.exception("Server crashed unexpectedly")
        notify(
            f"\U0001F534 Local Ad Blocker on {socket.gethostname()} crashed: "
            f"{type(exc).__name__}: {exc}. Check ad_blocker.log for the full traceback. "
            f"It should restart automatically shortly.",
            config_path=args.telegram_config,
        )
        return 1
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
