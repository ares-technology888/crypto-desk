#!/usr/bin/env python3
"""Monday listing diff — script only. Prints new and removed pairs."""
import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

DESK = os.environ.get("DESK_DIR") or "."
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")


def main():
    try:
        req = urllib.request.Request("https://api.exchange.coinbase.com/products",
                                     headers={"User-Agent": "hermes-desk/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            products = json.loads(r.read().decode(), strict=False)
    except Exception as e:
        print(f"DIFF FAILED: {e}")
        return 1

    raw = f"{DESK}/snapshots/{TODAY}.products.raw.json"
    json.dump({"products": products}, open(raw, "w"))
    out = subprocess.run(["python3", "-W", "ignore", f"{DESK}/desk.py", "registry", "--raw", raw],
                         capture_output=True, text=True, cwd=DESK)
    if out.returncode != 0:
        print(f"DIFF FAILED: {(out.stderr or '')[-500:]}")
        return 1
    lines = out.stdout.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip().startswith("{")), None)
    try:
        res = json.loads("\n".join(lines[start:]))   # skip warning text printed before the JSON
    except Exception as e:
        print(f"DIFF FAILED: unparseable output ({e}): {out.stdout[-300:]}")
        return 1
    print(f"Universe diff {TODAY}: {res['pairs']} pairs, {len(res['new'])} new, {len(res['removed'])} removed")
    if res["new"]:
        print("NEW: " + ", ".join(res["new"]))
    if res["removed"]:
        print("REMOVED (unsellable if held): " + ", ".join(res["removed"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
