"""End-to-end tests: real UDP DNS traffic against the server, with a fake
in-process upstream resolver so tests don't depend on internet access.
"""

import socket
import threading
import time

import dns.message
import dns.query
import dns.rcode
import dns.rdatatype
import dns.rrset
import pytest

from ad_blocker.blocklist import Blocklist
from ad_blocker.server import AdBlockerDNSServer
from ad_blocker.stats import Stats

FAKE_UPSTREAM_IP = "93.184.216.34"


def _free_udp_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _start_fake_upstream(host: str, port: int, answer_ip: str = FAKE_UPSTREAM_IP):
    """A minimal DNS server that answers every A query with `answer_ip`."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    sock.settimeout(5)
    stop = threading.Event()

    def run():
        while not stop.is_set():
            try:
                data, addr = sock.recvfrom(512)
            except socket.timeout:
                continue
            try:
                query = dns.message.from_wire(data)
                response = dns.message.make_response(query)
                qname = query.question[0].name
                rrset = dns.rrset.from_text(qname, 60, "IN", "A", answer_ip)
                response.answer.append(rrset)
                sock.sendto(response.to_wire(), addr)
            except Exception:
                pass

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return sock, stop


@pytest.fixture
def running_server():
    upstream_port = _free_udp_port()
    upstream_sock, upstream_stop = _start_fake_upstream("127.0.0.1", upstream_port)

    server_port = _free_udp_port()
    blocklist = Blocklist(["ads.example.com", "doubleclick.net"])
    stats = Stats()
    server = AdBlockerDNSServer(
        "127.0.0.1",
        server_port,
        blocklist,
        upstream_host="127.0.0.1",
        upstream_port=upstream_port,
        timeout=2.0,
        stats=stats,
    )
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    time.sleep(0.2)  # let both sockets come up

    yield server, server_port

    server.shutdown()
    server.server_close()
    upstream_stop.set()
    upstream_sock.close()


def test_blocked_domain_returns_nxdomain(running_server):
    server, port = running_server
    query = dns.message.make_query("ads.example.com", dns.rdatatype.A)
    response = dns.query.udp(query, "127.0.0.1", port=port, timeout=2)

    assert response.rcode() == dns.rcode.NXDOMAIN
    assert server.stats.blocked == 1
    assert server.stats.allowed == 0


def test_blocked_subdomain_returns_nxdomain(running_server):
    server, port = running_server
    query = dns.message.make_query("ad.doubleclick.net", dns.rdatatype.A)
    response = dns.query.udp(query, "127.0.0.1", port=port, timeout=2)

    assert response.rcode() == dns.rcode.NXDOMAIN
    assert server.stats.blocked == 1


def test_allowed_domain_forwards_to_upstream(running_server):
    server, port = running_server
    query = dns.message.make_query("example.com", dns.rdatatype.A)
    response = dns.query.udp(query, "127.0.0.1", port=port, timeout=2)

    assert response.rcode() == dns.rcode.NOERROR
    answers = [str(rdata) for rrset in response.answer for rdata in rrset]
    assert FAKE_UPSTREAM_IP in answers
    assert server.stats.allowed == 1
    assert server.stats.blocked == 0


def test_port_already_in_use_raises(running_server):
    """A second instance on the same host:port must fail loudly (not
    silently double-bind) so operators/process managers can detect and
    react to real port conflicts, e.g. Docker or a VPN client already
    holding port 53."""
    server, port = running_server
    blocklist = Blocklist(["ads.example.com"])
    with pytest.raises(OSError):
        AdBlockerDNSServer("127.0.0.1", port, blocklist)


def test_only_opted_in_queries_are_touched(running_server):
    """Sanity check on the opt-in model: the server only ever sees and acts
    on DNS queries sent *to it*. A device that never configures this
    server as its DNS resolver never sends it a packet, so it is never
    affected -- there is no network-wide interception happening here."""
    server, port = running_server
    for domain in ("example.com", "example.org", "example.net"):
        query = dns.message.make_query(domain, dns.rdatatype.A)
        dns.query.udp(query, "127.0.0.1", port=port, timeout=2)

    summary = server.stats.summary()
    assert summary["allowed"] == 3
    assert summary["blocked"] == 0
