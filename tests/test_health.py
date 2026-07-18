import socket
import threading
import time

import dns.message
import dns.rrset
import pytest

from ad_blocker.blocklist import Blocklist
from ad_blocker.health import check
from ad_blocker.server import AdBlockerDNSServer


def _free_udp_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _start_fake_upstream(host: str, port: int, answer_ip: str = "93.184.216.34"):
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
                rrset = dns.rrset.from_text(query.question[0].name, 60, "IN", "A", answer_ip)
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
    blocklist = Blocklist(["doubleclick.net"])
    server = AdBlockerDNSServer(
        "127.0.0.1", server_port, blocklist,
        upstream_host="127.0.0.1", upstream_port=upstream_port, timeout=2.0,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    time.sleep(0.2)

    yield server_port

    server.shutdown()
    server.server_close()
    upstream_stop.set()
    upstream_sock.close()


def test_check_reports_ok_when_server_healthy(running_server):
    ok, lines = check("127.0.0.1", running_server)
    assert ok is True
    assert any("blocking works" in line for line in lines)
    assert any("forwarding works" in line for line in lines)
    assert lines[-1] == "STATUS: RUNNING"


def test_check_reports_failure_when_nothing_listening():
    unused_port = _free_udp_port()  # closed immediately, nothing bound
    ok, lines = check("127.0.0.1", unused_port, timeout=1.0)
    assert ok is False
    assert lines[-1] == "STATUS: NOT WORKING"
