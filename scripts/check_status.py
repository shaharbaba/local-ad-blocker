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

import dns.message
import dns.query
import dns.rcode
import dns.rdatatype

BLOCKED_TEST_DOMAIN = "doubleclick.net"
ALLOWED_TEST_DOMAIN = "example.com"


def query(host: str, port: int, domain: str, timeout: float):
    q = dns.message.make_query(domain, dns.rdatatype.A)
    return dns.query.udp(q, host, port=port, timeout=timeout)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1", help="server address to check (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=53, help="server port to check (default: 53)")
    parser.add_argument("--timeout", type=float, default=3.0)
    args = parser.parse_args(argv)

    ok = True

    try:
        resp = query(args.host, args.port, BLOCKED_TEST_DOMAIN, args.timeout)
        if resp.rcode() == dns.rcode.NXDOMAIN:
            print(f"OK    blocking works  ({BLOCKED_TEST_DOMAIN} -> NXDOMAIN)")
        else:
            print(f"FAIL  {BLOCKED_TEST_DOMAIN} did not come back NXDOMAIN "
                  f"(got {dns.rcode.to_text(resp.rcode())}) -- is the blocklist loaded?")
            ok = False
    except Exception as exc:
        print(f"FAIL  no response from {args.host}:{args.port} -- is the server running? ({exc})")
        ok = False

    try:
        resp = query(args.host, args.port, ALLOWED_TEST_DOMAIN, args.timeout)
        if resp.rcode() == dns.rcode.NOERROR and resp.answer:
            print(f"OK    forwarding works ({ALLOWED_TEST_DOMAIN} resolved normally)")
        else:
            print(f"FAIL  {ALLOWED_TEST_DOMAIN} did not resolve "
                  f"(got {dns.rcode.to_text(resp.rcode())}) -- upstream DNS unreachable?")
            ok = False
    except Exception as exc:
        print(f"FAIL  no response from {args.host}:{args.port} -- is the server running? ({exc})")
        ok = False

    print("STATUS: RUNNING" if ok else "STATUS: NOT WORKING")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
