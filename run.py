#!/usr/bin/env python3
"""Entry point for the local, opt-in ad-blocking DNS server.

Usage:
    python3 run.py                      # listen on 0.0.0.0:53 (needs root)
    python3 run.py --port 5353          # unprivileged port, for testing
    python3 run.py --blocklist path.txt --upstream 1.1.1.1
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ad_blocker.blocklist import Blocklist
from ad_blocker.server import AdBlockerDNSServer

DEFAULT_BLOCKLIST = Path(__file__).resolve().parent / "blocklists" / "default_blocklist.txt"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="0.0.0.0", help="address to listen on (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=53, help="port to listen on (default: 53, needs root)")
    parser.add_argument("--blocklist", default=str(DEFAULT_BLOCKLIST), help="path to blocklist file")
    parser.add_argument("--upstream", default="1.1.1.1", help="upstream DNS server for allowed queries")
    parser.add_argument("--upstream-port", type=int, default=53)
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    log = logging.getLogger("ad_blocker")

    blocklist = Blocklist()
    count = blocklist.load_file(args.blocklist)
    log.info("Loaded %d blocked domains from %s", count, args.blocklist)

    server = AdBlockerDNSServer(
        args.host,
        args.port,
        blocklist,
        upstream_host=args.upstream,
        upstream_port=args.upstream_port,
    )

    log.info("Ad-blocking DNS server listening on %s:%s (upstream=%s:%s)",
              args.host, args.port, args.upstream, args.upstream_port)
    log.info("Point a device's DNS at this machine's LAN IP to opt it in. "
              "No other device on the network is affected.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Shutting down (%s)", server.stats.summary())
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
