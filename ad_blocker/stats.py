"""In-memory query counters for the ad-blocker server."""

from __future__ import annotations

import threading
from collections import Counter


class Stats:
    def __init__(self):
        self._lock = threading.Lock()
        self.blocked = 0
        self.allowed = 0
        self.failed = 0
        self._blocked_domains: Counter = Counter()

    def record_blocked(self, qname: str) -> None:
        with self._lock:
            self.blocked += 1
            self._blocked_domains[qname] += 1

    def record_allowed(self, qname: str) -> None:
        with self._lock:
            self.allowed += 1

    def record_failed(self, qname: str) -> None:
        with self._lock:
            self.failed += 1

    def summary(self) -> dict:
        with self._lock:
            return {
                "blocked": self.blocked,
                "allowed": self.allowed,
                "failed": self.failed,
                "top_blocked_domains": self._blocked_domains.most_common(10),
            }
