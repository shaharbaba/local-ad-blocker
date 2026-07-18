#!/usr/bin/env python3
"""Fetch a large public ad/tracker hosts-file list and merge it into
blocklists/default_blocklist.txt. Run this on the home machine (it needs
internet access); it is never invoked automatically or during tests.

Usage:
    python3 scripts/update_blocklist.py
    python3 scripts/update_blocklist.py --url <alternate hosts-file URL>
"""

from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path

DEFAULT_SOURCE = "https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts"
BLOCKLIST_PATH = Path(__file__).resolve().parent.parent / "blocklists" / "default_blocklist.txt"


def fetch_domains(url: str) -> set[str]:
    domains: set[str] = set()
    with urllib.request.urlopen(url, timeout=30) as resp:
        for raw_line in resp.read().decode("utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) >= 2 and parts[0] in ("0.0.0.0", "127.0.0.1"):
                domain = parts[1].strip().lower()
                if domain and domain != "localhost":
                    domains.add(domain)
    return domains


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_SOURCE)
    args = parser.parse_args()

    existing = set()
    if BLOCKLIST_PATH.exists():
        for line in BLOCKLIST_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                existing.add(line.lower())

    print(f"Fetching {args.url} ...")
    fetched = fetch_domains(args.url)
    merged = sorted(existing | fetched)

    BLOCKLIST_PATH.write_text(
        "# Merged blocklist (curated defaults + " + args.url + ")\n"
        + "\n".join(merged) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(merged)} domains to {BLOCKLIST_PATH} "
          f"({len(fetched)} fetched, {len(existing)} previously present).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
