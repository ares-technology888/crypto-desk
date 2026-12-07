#!/usr/bin/env python3
"""Crypto desk daily — script-only run (no LLM in the path).

Pulls the public Coinbase market-data endpoints, runs the gates/score engine, writes
the vault notes and prints the report. Exit non-zero on failure so the cron job's
status is honest.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

DESK = os.environ.get("DESK_DIR") or "/Users/TJ/.hermes/crypto-desk"
VAULT = "/Users/TJ/.hermes/bin/vault.py"
NOTES = os.environ.get("NOTES_DIR") or ""      # set on CI: plain files instead of the iCloud vault
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _path(note):
    return os.path.join(NOTES, note) if NOTES else None


def vault_read(note):
    path = _path(note)
    if path:
        return open(path).read() if os.path.exists(path) else ""
    r = subprocess.run(["python3", VAULT, "read", note], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def vault_write(note, text):
    path = _path(note)
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write(text)
        return
    subprocess.run(["python3", VAULT, "write", note], input=text, text=True)


def main():
    run = subprocess.run(["python3", f"{DESK}/desk.py", "auto"],
                         capture_output=True, text=True, cwd=DESK)
    if run.returncode != 0:
        vault_write(f"Crypto/Signals/{TODAY}.md",
                    f"---\ncreated: {TODAY}\nstatus: failed\ntags: [crypto, signal]\n---\n\n"
                    f"# Signal {TODAY}\n\nEngine failed, nothing scored.\n\n```\n{(run.stderr or '')[-800:]}\n```\n")
        print(f"DESK FAILED\n\n{(run.stderr or run.stdout or '')[-800:]}")
        return 1

    sig = json.load(open(f"{DESK}/signals/{TODAY}/signals.json"))
    report = open(f"{DESK}/signals/{TODAY}/report.md").read()

    lines = ["---", f"created: {TODAY}", "status: unresearch_ed",
             "tags: [crypto, signal]", "---", "",
             f"# Signal {TODAY}", "",
             "Series: [[Crypto/Signals/_index]] · Parent: [[Crypto Trading Memory]] · Playbook: [[Crypto/Playbook]]", "",
             f"**Verdict: {sig['verdict']}**", "",
             "_Numbers only: the 08:20 research pass adds the thesis and invalidation per name._", "",
             report]
    vault_write(f"Crypto/Signals/{TODAY}.md", "\n".join(lines))

    ledger = f"{DESK}/paper/trades.jsonl"
    open_rows = [json.loads(l) for l in open(ledger)] if os.path.exists(ledger) else []
    open_pairs = {r["pair"] for r in open_rows if not r.get("closed")}
    maxpos = json.load(open(f"{DESK}/config.json"))["max_positions"]
    slots = max(0, maxpos - len(open_pairs))

    if sig.get("candidates"):
        rows = ["---", f"created: {TODAY}", "status: paper", "tags: [crypto, trade]", "---", "",
                f"# Paper trades {TODAY}", "",
                "Series: [[Crypto/Trades/_index]] · Parent: [[Crypto Trading Memory]] · Signal: [[Crypto/Signals/%s]]" % TODAY, "",
                "| pair | entry | tp1 | stop | size | time stop | state |", "|---|---|---|---|---|---|---|"]
        for c in sig["candidates"]:
            if c["product_id"] in open_pairs or slots <= 0:
                continue
            slots -= 1
            open_out = subprocess.run(["python3", f"{DESK}/desk.py", "open", "--pair", c["product_id"]],
                                      capture_output=True, text=True)
            rec = json.loads(open_out.stdout) if open_out.returncode == 0 else {}
            rows.append(f"| {c['product_id']} | {c.get('entry_limit')} | {c.get('tp1')} | "
                        f"{c.get('stop')} | {c.get('size_units')} | {c.get('time_stop')} | open |")
        vault_write(f"Crypto/Trades/{TODAY}.md", "\n".join(rows) + "\n")
        idx = f"Crypto/Trades/_index.md"
        cur = vault_read(idx) if "vault_read" in globals() else ""
        row = f"| {TODAY} | — | — | [[Crypto/Trades/{TODAY}]] |\n"
        if cur and TODAY not in cur.split("**Gap:**")[0]:
            vault_write(idx, cur.replace("\n\n**Gap:**", "\n" + row + "\n**Gap:**", 1) if "**Gap:**" in cur else cur + row)

    subprocess.run(["python3", f"{DESK}/desk.py", "portfolio"], capture_output=True, text=True)
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
