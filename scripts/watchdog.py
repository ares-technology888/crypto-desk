#!/usr/bin/env python3
"""Scan watchdog — speaks only if today's brief is missing or stale.

The 08:00 job has silently missed 27-30 Nov and died twice to a parse bug. Nothing told us
until the research pass noticed. This runs after both and shouts if the brief is absent.
"""
import os
import subprocess
import sys
from datetime import datetime, timezone

VAULT = os.environ.get("NOTES_DIR") or "/Users/TJ/Library/Mobile Documents/iCloud~md~obsidian/Documents/HERMES-ANDERSON-AGENT"
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")
NOTE = f"{VAULT}/Crypto/Signals/{TODAY}.md"
SIG = os.path.join(os.environ.get("DESK_DIR") or ".", "signals", TODAY, "signals.json")


def main():
    problems = []
    if not os.path.exists(SIG):
        problems.append("no signals.json — the 08:00 scan did not run or failed")
    if not os.path.exists(NOTE):
        problems.append("no signal note in the vault")
    else:
        mtime = datetime.fromtimestamp(os.path.getmtime(NOTE), timezone.utc)
        if mtime.hour < 7:
            problems.append(f"brief is stale (written {mtime:%H:%M} UTC)")
    if not problems:
        return 0
    print(f"SCAN WATCHDOG {TODAY}: " + " · ".join(problems))
    print("Run by hand: python3 ~/.hermes/scripts/crypto-desk-daily.py")
    return 1


if __name__ == "__main__":
    sys.exit(main())
