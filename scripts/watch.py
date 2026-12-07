#!/usr/bin/env python3
"""Paper watcher — re-prices only the open rows, closes anything that hit TP/stop/time.

Silent unless something actually closed (cron no_agent treats empty stdout as nothing to say).
"""
import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

DESK = os.environ.get("DESK_DIR") or "."
LEDGER = f"{DESK}/paper/trades.jsonl"
B = "https://api.exchange.coinbase.com"
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "hermes-desk/1.0"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def price(pair):
    """Top-of-book mid, falling back to last trade. Mid survives thin-book odd prints."""
    for p in (pair, pair.replace("-USDC", "-USD")):
        try:
            b = _get(f"{B}/products/{p}/book?level=1")
            bid, ask = float(b["bids"][0][0]), float(b["asks"][0][0])
            if bid > 0 and ask > 0:
                return round((bid + ask) / 2, 10)
        except Exception:
            pass
        try:
            return float(_get(f"{B}/products/{p}/stats")["last"])
        except Exception:
            continue
    return None


def main():
    if not os.path.exists(LEDGER):
        return 0
    rows = [json.loads(l) for l in open(LEDGER) if l.strip()]
    open_rows = [r for r in rows if not r.get("closed")]
    if not open_rows:
        return 0

    metrics = {"pairs": {}}
    for r in open_rows:
        px = price(r["pair"])
        if px:
            metrics["pairs"][r["pair"]] = {"price": px}
    if not metrics["pairs"]:
        return 0

    mpath = f"{DESK}/snapshots/{TODAY}.watch.json"
    json.dump(metrics, open(mpath, "w"))

    g = subprocess.run(["python3", f"{DESK}/desk.py", "grade", "--metrics", mpath], cwd=DESK,
                       capture_output=True, text=True)
    if g.returncode != 0:
        print(f"WATCHER ERROR: grade failed rc={g.returncode}: {(g.stderr or g.stdout).strip()[:300]}")
        return 1

    try:
        closed = json.loads(g.stdout or "{}").get("closed_detail") or []
    except Exception:
        closed = []
    try:
        subprocess.run(["python3", f"{DESK}/desk.py", "portfolio"], cwd=DESK, capture_output=True, timeout=30)
    except Exception:
        pass
    for r in closed:                      # only the process that actually closed reports
        print(f"CLOSED {r['pair']} — {r['reason'].upper()} @ {r['exit']} "
              f"(entry {r['entry']}, {r['net_pct']:+.2f}% net, opened {r['opened']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
