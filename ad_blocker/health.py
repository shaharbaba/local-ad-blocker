"""Shared liveness check: proves the DNS server is actually resolving
correctly, not just that some process happens to be running. Used by both
scripts/check_status.py (CLI) and scripts/telegram_bot.py (/status)."""

from __future__ import annotations

import dns.message
import dns.query
import dns.rcode
import dns.rdatatype

BLOCKED_TEST_DOMAIN = "doubleclick.net"
ALLOWED_TEST_DOMAIN = "example.com"


def check(host: str = "127.0.0.1", port: int = 53, timeout: float = 3.0) -> tuple[bool, list[str]]:
    """Returns (ok, lines) where `lines` is a human-readable report."""
    lines: list[str] = []
    ok = True

    try:
        q = dns.message.make_query(BLOCKED_TEST_DOMAIN, dns.rdatatype.A)
        resp = dns.query.udp(q, host, port=port, timeout=timeout)
        if resp.rcode() == dns.rcode.NXDOMAIN:
            lines.append(f"OK blocking works ({BLOCKED_TEST_DOMAIN} -> NXDOMAIN)")
        else:
            lines.append(f"FAIL {BLOCKED_TEST_DOMAIN} did not come back NXDOMAIN "
                          f"(got {dns.rcode.to_text(resp.rcode())})")
            ok = False
    except Exception as exc:
        lines.append(f"FAIL no response from {host}:{port} ({exc})")
        ok = False

    try:
        q = dns.message.make_query(ALLOWED_TEST_DOMAIN, dns.rdatatype.A)
        resp = dns.query.udp(q, host, port=port, timeout=timeout)
        if resp.rcode() == dns.rcode.NOERROR and resp.answer:
            lines.append(f"OK forwarding works ({ALLOWED_TEST_DOMAIN} resolved normally)")
        else:
            lines.append(f"FAIL {ALLOWED_TEST_DOMAIN} did not resolve "
                          f"(got {dns.rcode.to_text(resp.rcode())})")
            ok = False
    except Exception as exc:
        lines.append(f"FAIL no response from {host}:{port} ({exc})")
        ok = False

    lines.append("STATUS: RUNNING" if ok else "STATUS: NOT WORKING")
    return ok, lines
