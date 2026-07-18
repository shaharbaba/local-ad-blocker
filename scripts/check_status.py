#!/usr/bin/env python3
"""Check whether the ad-blocker DNS server is actually working right now.

Sends two real DNS queries to the server: one for a known ad domain
(should come back NXDOMAIN) and one for a normal domain (should resolve).
Prints a clear OK/FAIL and exits 0 on success, 1 on failure -- safe to run
by hand or from a scheduled health-check.

Usage:
    python3 scripts/check_status.py                  # checks 127.0.0.1:53
    python3 scripts/check_status.py --host 192.168.1.50 --port 53
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ad_blocker.health import check


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1", help="server address to check (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=53, help="server port to check (default: 53)")
    parser.add_argument("--timeout", type=float, default=3.0)
    args = parser.parse_args(argv)

    ok, lines = check(args.host, args.port, args.timeout)
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
