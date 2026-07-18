"""A tiny DNS server: NXDOMAIN for blocklisted domains, otherwise forwards
the query verbatim to an upstream resolver and relays the answer back.

Only devices that explicitly set this machine as their DNS server are
affected. Every other device on the network keeps using the router's normal
DNS and is untouched -- this process never touches anyone else's traffic.
"""

from __future__ import annotations

import logging
import socketserver

import dns.message
import dns.query
import dns.rcode

from ad_blocker.blocklist import Blocklist
from ad_blocker.stats import Stats

logger = logging.getLogger("ad_blocker")


class _DNSHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        data, sock = self.request
        server: AdBlockerDNSServer = self.server  # type: ignore[assignment]

        try:
            query = dns.message.from_wire(data)
        except Exception:
            logger.debug("Dropped malformed DNS packet from %s", self.client_address)
            return

        if not query.question:
            return

        qname = str(query.question[0].name)

        if server.blocklist.is_blocked(qname):
            response = dns.message.make_response(query)
            response.set_rcode(dns.rcode.NXDOMAIN)
            server.stats.record_blocked(qname)
            logger.info("BLOCKED  %s", qname)
            wire = response.to_wire()
        else:
            try:
                upstream_response = dns.query.udp(
                    query,
                    server.upstream_host,
                    port=server.upstream_port,
                    timeout=server.timeout,
                )
                server.stats.record_allowed(qname)
                wire = upstream_response.to_wire()
            except Exception as exc:
                server.stats.record_failed(qname)
                logger.warning("Upstream lookup failed for %s: %s", qname, exc)
                response = dns.message.make_response(query)
                response.set_rcode(dns.rcode.SERVFAIL)
                wire = response.to_wire()

        sock.sendto(wire, self.client_address)


class AdBlockerDNSServer(socketserver.ThreadingUDPServer):
    # Deliberately NOT setting allow_reuse_address: UDP sockets don't have a
    # TCP-style TIME_WAIT to work around, and allowing address reuse would
    # let a second instance (or something else, e.g. Docker/a VPN client)
    # silently double-bind port 53 instead of failing loudly with EADDRINUSE.

    def __init__(
        self,
        host: str,
        port: int,
        blocklist: Blocklist,
        upstream_host: str = "1.1.1.1",
        upstream_port: int = 53,
        timeout: float = 3.0,
        stats: Stats | None = None,
    ):
        self.blocklist = blocklist
        self.upstream_host = upstream_host
        self.upstream_port = upstream_port
        self.timeout = timeout
        self.stats = stats or Stats()
        super().__init__((host, port), _DNSHandler)
