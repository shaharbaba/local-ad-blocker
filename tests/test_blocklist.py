from pathlib import Path

from ad_blocker.blocklist import Blocklist

DEFAULT_BLOCKLIST = Path(__file__).resolve().parent.parent / "blocklists" / "default_blocklist.txt"


def test_exact_match():
    bl = Blocklist(["doubleclick.net"])
    assert bl.is_blocked("doubleclick.net")


def test_subdomain_match():
    bl = Blocklist(["doubleclick.net"])
    assert bl.is_blocked("ad.doubleclick.net")
    assert bl.is_blocked("x.y.doubleclick.net")


def test_non_match():
    bl = Blocklist(["doubleclick.net"])
    assert not bl.is_blocked("example.com")
    assert not bl.is_blocked("notdoubleclick.net")


def test_case_and_trailing_dot_insensitive():
    bl = Blocklist(["DoubleClick.NET"])
    assert bl.is_blocked("doubleclick.net.")
    assert bl.is_blocked("Ad.DoubleClick.net")


def test_load_file_plain_domains(tmp_path):
    f = tmp_path / "list.txt"
    f.write_text("# comment\nads.example.com\n\ntrack.example.org\n")
    bl = Blocklist()
    added = bl.load_file(f)
    assert added == 2
    assert bl.is_blocked("ads.example.com")
    assert bl.is_blocked("track.example.org")
    assert not bl.is_blocked("example.com")


def test_load_file_hosts_format(tmp_path):
    f = tmp_path / "hosts.txt"
    f.write_text("0.0.0.0 ads.example.com\n127.0.0.1 track.example.org\n")
    bl = Blocklist()
    bl.load_file(f)
    assert bl.is_blocked("ads.example.com")
    assert bl.is_blocked("track.example.org")


def test_default_blocklist_file_loads():
    bl = Blocklist()
    count = bl.load_file(DEFAULT_BLOCKLIST)
    assert count > 50
    assert bl.is_blocked("doubleclick.net")
    assert bl.is_blocked("pagead2.googlesyndication.com")
    assert not bl.is_blocked("example.com")
