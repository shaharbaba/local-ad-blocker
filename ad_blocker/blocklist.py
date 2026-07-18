"""Domain blocklist with exact + subdomain matching."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Optional


def _normalize(domain: str) -> str:
    return domain.strip().lower().rstrip(".")


class Blocklist:
    """A set of ad/tracker domains. Blocks the domain itself and any subdomain."""

    def __init__(self, domains: Optional[Iterable[str]] = None):
        self._domains: set[str] = set()
        for domain in domains or ():
            self.add(domain)

    def add(self, domain: str) -> None:
        domain = _normalize(domain)
        if domain:
            self._domains.add(domain)

    def load_file(self, path: str | Path) -> int:
        """Load one domain per line from a plain-text file. Lines starting
        with '#' or blank lines are ignored. Returns the number of domains
        added."""
        added = 0
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                # Tolerate hosts-file format ("0.0.0.0 ads.example.com").
                parts = line.split()
                candidate = parts[-1]
                before = len(self._domains)
                self.add(candidate)
                if len(self._domains) > before:
                    added += 1
        return added

    def is_blocked(self, qname: str) -> bool:
        qname = _normalize(qname)
        if not qname:
            return False
        labels = qname.split(".")
        for i in range(len(labels)):
            candidate = ".".join(labels[i:])
            if candidate in self._domains:
                return True
        return False

    def __len__(self) -> int:
        return len(self._domains)
