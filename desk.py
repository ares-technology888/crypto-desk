#!/usr/bin/env python3
"""Crypto desk engine — deterministic gates, scoring, sizing, paper ledger.

The agent fetches data via the Coinbase connector and drops it in JSON files;
this script does every calculation so the maths is never eyeballed.

Subcommands
  registry --raw FILE         rebuild universe.json from a PRODUCTS_LIST dump
  prefilter --metrics FILE    apply hard gates + preliminary rank -> candidates
  score --candles FILE        full score on candidates -> report + signals
  grade --metrics FILE        mark open paper trades to TP / stop / time stop
  status                      print open paper trades and running P&L

Metrics file shape:     {"pairs": {"BTC-USDC": {"bid":1.0,"ask":1.01,"price":1.0,"vol24_base":10,"pct24":1.2}}}
Candles file shape:     {"BTC-USDC": [[t, low, high, open, close, vol], ...]}  (oldest first)
"""
import argparse
import fcntl
import json
import subprocess
import os
import statistics
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

BASE = "https://api.exchange.coinbase.com"
PACE = 0.12

DESK = os.path.dirname(os.path.abspath(__file__))
CONFIG = json.load(open(os.path.join(DESK, "config.json")))
UNIVERSE = os.path.join(DESK, "universe.json")
LOCK = "/tmp/crypto-desk-ledger.lock"
PAPER = os.path.join(DESK, "paper", "trades.jsonl")
RESULTS = os.path.join(DESK, "paper", "results.jsonl")


def today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def load_universe():
    return json.load(open(UNIVERSE))


def dump(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=2)
    return path


def sig_dir():
    d = os.path.join(DESK, "signals", today())
    os.makedirs(d, exist_ok=True)
    return d


def ema(vals, n):
    k = 2 / (n + 1)
    out = vals[0]
    for v in vals[1:]:
        out = v * k + out * (1 - k)
    return out


def atr(candles, n=14):
    trs = []
    for i in range(1, len(candles)):
        _, low, high, _, close, _ = candles[i]
        prev = candles[i - 1][4]
        trs.append(max(high - low, abs(high - prev), abs(low - prev)))
    if not trs:
        return 0.0
    return statistics.fmean(trs[-n:])


def pct_change(closes, bars):
    if len(closes) <= bars:
        return 0.0
    past = closes[-bars - 1]
    return 0.0 if not past else (closes[-1] / past - 1) * 100


def floor_to(val, inc):
    if inc <= 0:
        return val
    return round(int(val / inc) * inc, 12)


# ---------------------------------------------------------------- registry
def cmd_registry(args):
    raw = json.load(open(args.raw))
    products = raw.get("products", raw if isinstance(raw, list) else [])
    old = {p["product_id"]: p for p in load_universe().get("pairs", [])}
    pairs, new, gone = [], [], []
    for p in products:
        pid = p.get("product_id") or p.get("id")
        base = p.get("base_currency_id") or p.get("base_currency")
        if not pid or not base:
            continue
        rec = {
            "product_id": pid,
            "base": base,
            "quote": p.get("quote_currency_id") or p.get("quote_currency"),
            "base_increment": float(p["base_increment"]),
            "base_min_size": float(p.get("base_min_size") or p["base_increment"]),
            "quote_increment": float(p["quote_increment"]),
            "quote_min_size": float(p.get("quote_min_size") or p.get("min_market_funds") or 1),
            "status": p.get("status", "unknown"),
            "first_seen": old.get(pid, {}).get("first_seen", today()),
        }
        if pid not in old:
            new.append(pid)
        pairs.append(rec)
    seen = {p["product_id"] for p in pairs}
    gone = [pid for pid in old if pid not in seen]
    dump(UNIVERSE, {
        "source": "PRODUCTS_LIST(product_type=SPOT)",
        "first_built": load_universe().get("first_built", today()),
        "last_full_pull": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "pairs": pairs,
    })
    print(json.dumps({"pairs": len(pairs), "new": new, "removed": gone}, indent=2))


# ---------------------------------------------------------------- prefilter
def cmd_prefilter(args):
    uni = load_universe()
    metrics_raw = json.load(open(args.metrics))
    metrics = metrics_raw["pairs"]
    eth_usdc = float(metrics_raw.get("eth_price_usdc") or 0)
    gates = CONFIG["gates"]
    parking = set(CONFIG["parking"])
    pot_eth = CONFIG["paper_pot_eth"]
    rej = {}
    rows = []

    # dedupe to one pair per base, USDC preferred
    best = {}
    for rec in uni["pairs"]:
        cur = best.get(rec["base"])
        if cur is None or (rec["quote"] == "USDC" and cur["quote"] != "USDC"):
            best[rec["base"]] = rec
    for p in best.values():
        pid, base, quote = p["product_id"], p["base"], p["quote"]
        m = metrics.get(pid)
        if base in parking:
            rej.setdefault("parking", []).append(pid)
            continue
        if p["status"] != "online":
            rej.setdefault("not_online", []).append(pid)
            continue
        if quote not in ("USDC", "USD"):
            rej.setdefault("quote", []).append(pid)
            continue
        if not m or not m.get("price"):
            rej.setdefault("no_price", []).append(pid)
            continue
        price = float(m["price"])
        bid = float(m["bid"]) if m.get("bid") else None
        ask = float(m["ask"]) if m.get("ask") else None
        spread_pct = ((ask - bid) / ((ask + bid) / 2) * 100) if (bid and ask) else None
        quote_vol = float(m.get("vol24_base", 0)) * price

        age_days = (datetime.now(timezone.utc) - datetime.strptime(p["first_seen"], "%Y-%m-%d").replace(tzinfo=timezone.utc)).days
        exempt = age_days <= gates["new_listing_volume_exempt_days"]
        if not exempt and quote_vol < gates["min_quote_volume_usdc"]:
            rej.setdefault("low_volume", []).append(pid)
            continue
        if spread_pct is not None and spread_pct > gates["max_spread_pct"]:
            rej.setdefault("wide_spread", []).append(pid)
            continue
        notional = pot_eth * CONFIG["max_position_pct_of_pot"] * eth_usdc
        if notional:
            units = notional / price
            if units < gates["min_position_to_min_size"] * p["base_min_size"]:
                rej.setdefault("too_small", []).append(pid)
                continue

        pct24 = float(m.get("pct24") or 0)
        rows.append({
            "product_id": pid, "base": base, "quote": quote, "price": price,
            "bid": bid, "ask": ask, "spread_pct": round(spread_pct, 4) if spread_pct is not None else None,
            "quote_vol_24h": round(quote_vol, 2), "pct24": pct24,
            "new_listing": exempt,
            "prelim": 0.0,
        })

    n = max(len(rows) - 1, 1)
    for i, r in enumerate(sorted(rows, key=lambda x: x["quote_vol_24h"])):
        r["_vr"] = i / n
    for i, r in enumerate(sorted(rows, key=lambda x: min(max(x["pct24"], -50.0), 50.0))):
        r["_mr"] = i / n
    for r in rows:
        # momentum, but weighted by real depth so thin movers cannot crowd the top
        r["prelim"] = round(0.6 * r["_mr"] + 0.4 * r["_vr"], 4)
    rows.sort(key=lambda r: r["prelim"], reverse=True)
    out = rows[: CONFIG.get("ticker_candidates", 10)]
    path = dump(os.path.join(sig_dir(), "prefilter.json"), {
        "ts": datetime.now(timezone.utc).isoformat(),
        "survivors": len(rows), "rejected": rej, "eth_usdc": eth_usdc, "candidates": out,
    })
    print(json.dumps({"survivors": len(rows), "rejected": {k: len(v) for k, v in rej.items()},
                      "candidates": [c["product_id"] for c in out], "path": path}, indent=2))



# ---------------------------------------------------------------- tickers
def cmd_tickers(args):
    pre = json.load(open(os.path.join(sig_dir(), "prefilter.json")))
    tick = json.load(open(args.tickers))["pairs"]
    gates = CONFIG["gates"]
    kept, wide = [], 0
    for c in pre["candidates"]:
        t = tick.get(c["product_id"])
        if not t:
            continue
        c["bid"], c["ask"] = float(t["bid"]), float(t["ask"])
        mid = (c["bid"] + c["ask"]) / 2
        c["spread_pct"] = round((c["ask"] - c["bid"]) / mid * 100, 4)
        if c["spread_pct"] > gates["max_spread_pct"]:
            wide += 1
            continue
        kept.append(c)
    pre["candidates"] = kept[: CONFIG["candle_candidates"]]
    pre["spread_rejected"] = wide
    dump(os.path.join(sig_dir(), "prefilter.json"), pre)
    print(json.dumps({"kept": [c["product_id"] for c in pre["candidates"]], "spread_rejected": wide}))


# ---------------------------------------------------------------- score
def regime_gate():
    """Long-only dip-buying fails in a falling knife — Findings §24. Returns a reason or None."""
    try:
        cs = _get("/products/BTC-USD/candles?granularity=3600&limit=200")
        closes = [r[4] for r in reversed(cs)]
        if len(closes) <= 168:
            return None
        pct = (closes[-1] / closes[-168] - 1) * 100
    except Exception:
        return None
    limit = CONFIG.get("regime_gate_btc_7d_pct", -10.0)
    if pct <= limit:
        return f"regime gate: BTC {pct:.2f}% on 7d, longs only above {limit}%"
    return None


def cmd_score(args):
    pre = json.load(open(os.path.join(sig_dir(), "prefilter.json")))
    candles = json.load(open(args.candles))
    pot_eth = CONFIG["paper_pot_eth"]
    target = CONFIG["target_pct"]
    round_trip = CONFIG["fee_pct_per_leg"] * 2
    lo, hi = CONFIG["atr_pct_band"]
    scored = []

    for c in pre["candidates"]:
        pid = c["product_id"]
        cs = candles.get(pid) or []
        if len(cs) < 60:
            continue
        closes = [r[4] for r in cs]
        price = c["price"]
        a = atr(cs)
        atr_pct = a / price * 100
        roc3, roc7 = pct_change(closes, 72), pct_change(closes, 168)
        mom = 0.6 * roc3 + 0.4 * roc7
        e20, e50 = ema(closes[-30:], 20), ema(closes, 50)
        trend = (1 if price > e20 else 0) + (0.5 if e20 > e50 else 0)
        extension = (price - e20) / e20 * 100
        atr_ok = 1.0 if lo <= atr_pct <= hi else max(0.0, 1 - abs(atr_pct - (lo if atr_pct < lo else hi)) / hi)
        spread_q = max(0.0, 1 - (c.get("spread_pct") or 0.05) / CONFIG["gates"]["max_spread_pct"])
        vol_exp = 1.0
        scored.append({
            **c, "atr": a, "atr_pct": round(atr_pct, 3), "mom": round(mom, 3),
            "trend": trend, "ema": e20, "extension_pct": round(extension, 2),
            "atr_ok": round(atr_ok, 3), "spread_q": round(spread_q, 3),
            "vol_exp": vol_exp, "ema20": e20, "ema50": e50,
            "blockers": [],
        })

    if not scored:
        dump(os.path.join(sig_dir(), "signals.json"), {"ts": today(), "verdict": "stand_aside",
                                                       "reason": "no candidate had usable candles", "candidates": []})
        print(json.dumps({"verdict": "stand_aside", "reason": "no usable candles"}))
        return

    for s in scored:
        if s["extension_pct"] > CONFIG["max_extension_pct"]:
            s["blockers"].append(f"extended {s['extension_pct']}% > {CONFIG['max_extension_pct']}%")
        if not lo <= s["atr_pct"] <= hi:
            s["blockers"].append(f"atr {s['atr_pct']}% outside {lo}-{hi}%")


    live = [s for s in scored if not s["blockers"]] or scored
    vals = [s["mom"] for s in live]
    lo_m, hi_m = min(vals), max(vals)

    for s in live:
        mom_n = 0.5 if hi_m == lo_m else (s["mom"] - lo_m) / (hi_m - lo_m)
        w = CONFIG["weights"]
        s["score"] = round(
            w["momentum"] * mom_n + w["volume_expansion"] * s["vol_exp"] +
            w["trend"] * (s["trend"] / 1.5) + w["atr_adequacy"] * s["atr_ok"] +
            w["spread_quality"] * s["spread_q"], 4)
        pot_usdc = pot_eth * pre.get("eth_usdc", 0)
        notional = min(pot_usdc * CONFIG["max_position_pct_of_pot"], pot_usdc / CONFIG["max_positions"])
        p = next(x for x in load_universe()["pairs"] if x["product_id"] == s["product_id"])
        s["notional_usdc"] = round(notional, 2)
        s["size_units"] = floor_to(notional / s["price"], p["base_increment"])
        # entry is a resting bid at or below mean+2%, never the market — Findings §16
        cap = s["ema"] * (1 + CONFIG["entry_max_over_mean_pct"] / 100)
        s["needs_pullback"] = s["price"] > cap
        entry = floor_to(min(s["bid"], cap), p["quote_increment"])
        s["entry_limit"] = entry
        # widest of ATR-based risk and the floor: high-ATR names get room, not a 4% leash
        risk = max(CONFIG["stop_atr_mult"] * s["atr"], entry * CONFIG["stop_pct_floor"] / 100)
        risk = min(risk, entry * 0.30)          # sanity cap at 30%
        s["stop"] = round(entry - risk, 8)
        s["risk_pct"] = round((entry - s["stop"]) / entry * 100, 2)
        mult = max(CONFIG["target_mult_of_stop"], 3 * round_trip / max(s["risk_pct"], 0.01))
        s["target_mult"] = round(mult, 2)
        s["target_pct"] = round(s["risk_pct"] * mult, 2)
        s["tp1"] = round(entry * (1 + s["target_pct"] / 100), 8)
        s["rr"] = round((s["tp1"] - entry) / max(entry - s["stop"], 1e-9), 2)
        ts = datetime.now(timezone.utc) + timedelta(days=CONFIG["time_stop_days"])
        while ts.weekday() >= 5:            # never let a time stop land on a thin weekend book
            ts -= timedelta(days=1)
        s["time_stop"] = ts.strftime("%Y-%m-%d")
        if s["target_pct"] < 3 * round_trip:
            s["blockers"].append("target under 3x round-trip fee")

    live.sort(key=lambda s: s["score"], reverse=True)
    top = [s for s in live if s["score"] >= CONFIG["stand_aside_score"]][: CONFIG["max_candidates"]]
    verdict = "stand_aside" if not top else "propose"

    # weekly kill switch: realised drawdown over the trailing 7 days blocks new risk
    ks = None
    if os.path.exists(RESULTS):
        cutoff = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
        wk = [json.loads(l, strict=False) for l in open(RESULTS) if l.strip()]
        wk = [r for r in wk if r.get("closed_at", "") >= cutoff]
        if wk:
            cum = sum(r.get("net_pct", 0) for r in wk)
            if cum <= CONFIG["kill_switch_week_pct"]:
                verdict = "stand_aside"
                ks = f"kill switch: {cum:.2f}% realised over 7d (limit {CONFIG['kill_switch_week_pct']}%)"
    rg = regime_gate()
    if rg:
        verdict = "stand_aside"
        ks = f"{ks}; {rg}" if ks else rg

    if not top:
        top = live[:1]


    dump(os.path.join(sig_dir(), "signals.json"), {
        "ts": datetime.now(timezone.utc).isoformat(), "verdict": verdict,
        "kill_switch": ks, "pot_eth": pot_eth, "mode": CONFIG["mode"], "candidates": top,
    })
    print(json.dumps({"verdict": verdict, "top_score": top[0]["score"],
                      "candidates": [{"pair": s["product_id"], "score": s["score"], "rr": s["rr"],
                                      "blockers": s["blockers"]} for s in top]}, indent=2))





# ---------------------------------------------------------------- http + auto
def _get(path, timeout=10, retries=2):
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "hermes-desk/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode(), strict=False)
        except Exception:
            if i == retries:
                raise
            time.sleep(0.4 * (i + 1))


def _quote_vol_row(args):
    pid, price = args
    try:
        s = _get("/products/%s/stats" % pid)
        last = float(s["last"])
        opn = float(s["open"]) or last
        return pid, {"price": last, "vol24_base": float(s["volume"]),
                     "pct24": (last / opn - 1) * 100}
    except Exception as e:
        return pid, {"error": str(e)[:60]}


def cmd_auto(args):
    """Full local pipeline: products -> stats -> gates -> book -> candles -> score -> report."""
    raw = _get("/products")
    dump(os.path.join(DESK, "snapshots", today() + ".products.raw.json"), {"products": raw})
    cmd_registry(argparse.Namespace(raw=os.path.join(DESK, "snapshots", today() + ".products.raw.json")))

    uni = load_universe()
    parking = set(CONFIG["parking"])
    live = [p for p in uni["pairs"]
            if p["status"] == "online" and p["quote"] in ("USD", "USDC") and p["base"] not in parking]
    print(json.dumps({"universe_online": len(live)}), file=sys.stderr)

    work = [(p["product_id"], None) for p in live]
    rows = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        for pid, res in ex.map(_quote_vol_row, work):
            rows[pid] = res
            time.sleep(PACE / 6)

    eth = rows.get("ETH-USD") or {}
    metrics = {"eth_price_usdc": eth.get("price") or 0,
               "pairs": {k: v for k, v in rows.items() if "error" not in v}}
    mpath = dump(os.path.join(DESK, "snapshots", today() + ".metrics.json"), metrics)
    cmd_prefilter(argparse.Namespace(metrics=mpath))

    pre = json.load(open(os.path.join(sig_dir(), "prefilter.json")))
    tick = {"pairs": {}}
    for c in pre["candidates"]:
        try:
            book = _get("/products/%s/book?level=2" % c["product_id"])
            if book.get("bids") and book.get("asks"):
                tick["pairs"][c["product_id"]] = {"bid": float(book["bids"][0][0]),
                                                  "ask": float(book["asks"][0][0])}
        except Exception:
            pass
        time.sleep(PACE)
    tpath = dump(os.path.join(DESK, "snapshots", today() + ".tickers.json"), tick)
    cmd_tickers(argparse.Namespace(tickers=tpath))

    pre = json.load(open(os.path.join(sig_dir(), "prefilter.json")))
    start = (datetime.now(timezone.utc) - timedelta(days=9)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cand = {}
    for c in pre["candidates"]:
        try:
            cs = _get("/products/%s/candles?granularity=3600&limit=200&start=%s" % (c["product_id"], start))
            cand[c["product_id"]] = list(reversed(cs))
        except Exception:
            pass
        time.sleep(PACE)
    cpath = dump(os.path.join(DESK, "snapshots", today() + ".candles.json"), cand)
    cmd_score(argparse.Namespace(candles=cpath))

    regime = {}
    try:
        cs = _get("/products/BTC-USD/candles?granularity=3600&limit=200")
        closes = [r[4] for r in reversed(cs)]
        regime["btc_pct_7d"] = round((closes[-1] / closes[-168] - 1) * 100, 2) if len(closes) > 168 else None
        regime["btc_last"] = closes[-1]
    except Exception as e:
        regime["btc_error"] = str(e)[:60]
    try:
        fg = _get("https://api.alternative.me/fng/?limit=1") if False else None
        req = urllib.request.Request("https://api.alternative.me/fng/?limit=1",
                                     headers={"User-Agent": "hermes-desk/1.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            fg = json.loads(r.read().decode(), strict=False)
        regime["fear_greed"] = int(fg["data"][0]["value"])
        regime["fear_greed_label"] = fg["data"][0]["value_classification"]
    except Exception as e:
        regime["fear_greed_error"] = str(e)[:60]

    sg = os.path.join(sig_dir(), "signals.json")
    sig = json.load(open(sg))
    sig["regime"] = regime
    dump(sg, sig)
    cmd_report(None)


# ---------------------------------------------------------------- report
def cmd_report(_args):
    sig = json.load(open(os.path.join(sig_dir(), "signals.json")))
    rg = sig.get("regime") or {}
    regime_line = (f"Regime: BTC {rg.get('btc_pct_7d')}% on 7d at ${rg.get('btc_last')} · "
                   f"fear/greed {rg.get('fear_greed')} ({rg.get('fear_greed_label')})")
    lines = [f"# Signal {sig['ts'][:10]}", "", f"**Verdict: {sig['verdict']}**  ",
             regime_line, "",
             f"Mode: {sig.get('mode')} · pot: {sig.get('pot_eth')} ETH", ""]
    if sig["verdict"] == "stand_aside":
        lines += ["No setup cleared the bar. Cash is the position.", ""]
    for i, c in enumerate(sig.get("candidates", []), 1):
        lines += [f"## {i}. {c['product_id']} — score {c['score']} · R:R {c['rr']}",
                  "",
                  f"- entry limit **{c['entry_limit']}** · TP1 **{c['tp1']}** · stop **{c['stop']}**",
                  f"- size {c['size_units']} (~${c.get('notional_usdc')}) · time stop {c['time_stop']}",
                  f"- 24h {round(c['pct24'],2)}% · mom {c['mom']} · ATR {c['atr_pct']}% · spread {c['spread_pct']}% · ext {c['extension_pct']}%",
                  f"- thesis: _{c.get('thesis','TBD')}_",
                  f"- invalidation: _{c.get('invalidation','TBD')}_", ""]
    path = os.path.join(sig_dir(), "report.md")
    open(path, "w").write("\n".join(lines))
    print(path)



from contextlib import contextmanager


@contextmanager
def ledger_lock():
    """Serialise ledger reads/writes across the watcher and the scan jobs."""
    with open(LOCK, "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def cmd_open(args):
    sig = json.load(open(os.path.join(sig_dir(), "signals.json")))
    if os.path.exists(PAPER):
        open_pairs = {json.loads(l, strict=False)["pair"] for l in open(PAPER) if l.strip() and not json.loads(l, strict=False).get("closed")}
        if args.pair in open_pairs:
            print(json.dumps({"skipped": f"{args.pair} already open"}))
            return
    c = next(x for x in sig["candidates"] if x["product_id"] == args.pair)
    os.makedirs(os.path.dirname(PAPER), exist_ok=True)
    rec = {"pair": c["product_id"], "entry": c["entry_limit"], "tp1": c["tp1"],
           "stop": c["stop"], "size": c["size_units"], "time_stop": c["time_stop"],
           "score": c["score"], "opened": today(), "closed": False,
           "pending": True, "opened_at": datetime.now(timezone.utc).isoformat(),
           "unfunded": not c.get("reason_score"), "reason_score": c.get("reason_score")}
    with ledger_lock():
        with open(PAPER, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
    print(json.dumps(rec))


# ---------------------------------------------------------------- paper ledger
def cmd_grade(args):
    metrics = json.load(open(args.metrics))["pairs"]
    if not os.path.exists(PAPER):
        print(json.dumps({"open": 0, "closed": 0}))
        return
    closed_detail = []
    with ledger_lock():
        rows = [json.loads(l, strict=False) for l in open(PAPER) if l.strip()]
        still, closed = [], 0
        for r in rows:
            if r.get("closed"):
                still.append(r)
                continue
            m = metrics.get(r["pair"]) or {}
            price = float(m.get("price") or m.get("bid") or 0)
            reason = None
            if price and r.get("pending"):
                if price <= r["entry"]:
                    r["pending"] = False           # filled at or below the limit
                else:
                    age = datetime.now(timezone.utc) - datetime.fromisoformat(r["opened_at"])
                    if age.total_seconds() >= CONFIG.get("fill_expiry_hours", 12) * 3600:
                        reason = "no-fill"          # never came back; no capital, no P&L
                    else:
                        still.append(r)
                        continue
            if price:
                if price >= r["tp1"]:
                    reason = "tp1"
                elif price <= r["stop"]:
                    reason = "stop"
                elif today() >= r["time_stop"]:
                    reason = "time"
                elif r.get("unfunded") and today() > r.get("opened", today()):
                    reason = "unfunded-timeout"
            if reason == "no-fill":
                fill_pnl = 0.0
                with open(RESULTS, "a") as fh:
                    fh.write(json.dumps({**r, "exit": r["entry"], "reason": "no-fill",
                                         "net_pct": 0.0, "closed_at": today()}) + "\n")
                r["closed"] = True
                closed += 1
                closed_detail.append({"pair": r["pair"], "exit": r["entry"], "entry": r["entry"],
                                      "reason": "no-fill", "net_pct": 0.0, "opened": r.get("opened")})
                still.append(r)
                continue
            if reason:
                # stops and time exits pay slippage; targets fill at the limit. Paper must not flatter.
                slip = CONFIG.get("slippage_pct", 0.15) / 100 if reason in ("stop", "time") else 0.0
                fill = round(price * (1 - slip), 10)
                pnl = (fill - r["entry"]) / r["entry"] * 100 - CONFIG["fee_pct_per_leg"] * 2
                with open(RESULTS, "a") as fh:
                    fh.write(json.dumps({**r, "exit": fill, "trigger": price, "slip_pct": slip * 100,
                                         "reason": reason, "net_pct": round(pnl, 3),
                                         "closed_at": today()}) + "\n")
                r["closed"] = True
                closed += 1
                closed_detail.append({"pair": r["pair"], "exit": fill, "entry": r["entry"],
                                      "reason": reason, "net_pct": round(pnl, 3),
                                      "opened": r.get("opened")})
            still.append(r)
        with open(PAPER, "w") as fh:
            for r in still:
                fh.write(json.dumps(r) + "\n")
    open_n = [r for r in still if not r.get("closed")]
    print(json.dumps({"closed": closed, "closed_detail": closed_detail,
                      "open": len(open_n), "open_pairs": [r["pair"] for r in open_n]}))



def cmd_portfolio(_args):
    """Regenerate the vault portfolio node from the ledger + live marks. Never hand-edited."""
    V = os.path.expanduser("~/.hermes/bin/vault.py")
    rows = [json.loads(l, strict=False) for l in open(PAPER) if l.strip()] if os.path.exists(PAPER) else []
    res = [json.loads(l, strict=False) for l in open(RESULTS) if l.strip()] if os.path.exists(RESULTS) else []
    op = [r for r in rows if not r.get("closed")]
    pot_eth = CONFIG["paper_pot_eth"]
    eth = _get("/products/ETH-USD/stats")["last"]
    pot = float(pot_eth) * float(eth)
    lines = ["---", f"created: {today()}", "status: generated", "tags: [crypto, portfolio]", "---", "",
             f"# Portfolio — {today()}", "",
             "Generated by `desk.py portfolio`, rewritten on every scan and close. Do not hand-edit.",
             "Parent: [[Crypto Trading Memory]] · Status: [[Crypto/Status]] · Rules: [[Crypto/Playbook]] ·",
             "Full closed record + equity chart: [[Crypto/Trades/Log]]", "",
             f"**Paper pot ${pot:,.2f}** ({pot_eth} ETH) · slots {len(op)}/{CONFIG['max_positions']}", ""]
    if op:
        lines += ["| Pair | Entry | Stop | TP1 | Units | Cost | Mark | Open P&L | Risk | Exit by |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        deployed = risk = 0.0
        for r in op:
            m = None
            try:
                b = _get(f"/products/{r['pair'].replace('-USDC','-USD')}/book?level=1")
                m = (float(b["bids"][0][0]) + float(b["asks"][0][0])) / 2
            except Exception:
                m = r["entry"]
            cost = r["size"] * r["entry"]; val = r["size"] * m
            deployed += cost; risk += r["size"] * (r["entry"] - r["stop"])
            lines.append(f"| {r['pair']} | {r['entry']} | {r['stop']} | {r['tp1']} | {r['size']} | "
                         f"${cost:,.2f} | {m:.6g} | {(val-cost)/cost*100:+.2f}% (${val-cost:+,.2f}) | "
                         f"${r['size']*(r['entry']-r['stop']):,.2f} | {r['time_stop']} |")
        lines += ["", f"Deployed ${deployed:,.2f} ({deployed/pot*100:.0f}% of pot) · "
                      f"total open risk ${risk:,.2f} ({risk/pot*100:.1f}% of pot) · "
                      f"free ${pot-deployed:,.2f}", ""]
    else:
        lines += ["No open positions. Cash is the position.", ""]
    if res:
        net = sum(r.get("net_pct", 0) for r in res)
        wins = [r for r in res if r.get("net_pct", 0) > 0]
        lines += ["## Closed", "", "| Pair | Reason | Net | Closed |", "|---|---|---|---|"]
        for r in res[-15:]:
            lines.append(f"| {r['pair']} | {r.get('reason')} | {r.get('net_pct', 0):+.2f}% | {r.get('closed_at')} |")
        lines += ["", f"n={len(res)} · hit rate {len(wins)/len(res)*100:.0f}% · "
                      f"cumulative {net:+.2f}% net · bar {CONFIG['live_hit_rate_bar']*100:.0f}% over "
                      f"{CONFIG['min_paper_trades_before_live']} trades", "",
                  "Largest single contributor check (>40% of profit is a fail): " +
                  (f"{(max((r.get('net_pct',0) for r in res))/net*100):.0f}% from one trade"
                   if net > 0 else "n/a — cum is not positive"), ""]
    lines += ["## Rules in force", "",
              f"- frozen until {CONFIG.get('rules_frozen_until')} (bug fixes only)",
              f"- target {CONFIG['target_mult_of_stop']}x stop · stop max({CONFIG['stop_atr_mult']}xATR, {CONFIG['stop_pct_floor']}%) · hold {CONFIG['time_stop_days']}d · bar {CONFIG['stand_aside_score']}",
              f"- size {CONFIG['max_position_pct_of_pot']} of pot · slippage haircut {CONFIG.get('slippage_pct')}%",
              f"- kill switch: {CONFIG['kill_switch_week_pct']}% realised over 7d → stand aside", ""]
    subprocess.run(["python3", V, "write", "Crypto/Portfolio.md"], input="\n".join(lines),
                   capture_output=True, text=True)
    print(json.dumps({"portfolio": "Crypto/Portfolio.md", "open": len(op), "closed": len(res)}))



def cmd_close(args):
    """Manually close an open paper row at the live mid, with a stated reason."""
    with ledger_lock():
        rows = [json.loads(l, strict=False) for l in open(PAPER) if l.strip()]
        hit = [r for r in rows if r["pair"] == args.pair and not r.get("closed")]
        if not hit:
            print(json.dumps({"skipped": f"{args.pair} not open"}))
            return
        for r in hit:
            if r.get("pending"):
                with open(RESULTS, "a") as fh:
                    fh.write(json.dumps({**r, "exit": r["entry"], "reason": "no-fill (cancelled)",
                                         "net_pct": 0.0, "closed_at": today()}) + "\n")
                r["closed"] = True
                continue
            try:
                b = _get(f"/products/{r['pair'].replace('-USDC','-USD')}/book?level=1")
                px = (float(b["bids"][0][0]) + float(b["asks"][0][0])) / 2
            except Exception:
                px = r["entry"]
            slip = CONFIG.get("slippage_pct", 0.15) / 100
            fill = round(px * (1 - slip), 10)
            pnl = (fill - r["entry"]) / r["entry"] * 100 - CONFIG["fee_pct_per_leg"] * 2
            with open(RESULTS, "a") as fh:
                fh.write(json.dumps({**r, "exit": fill, "trigger": px, "slip_pct": slip * 100,
                                     "reason": args.reason, "net_pct": round(pnl, 3),
                                     "closed_at": today()}) + "\n")
            r["closed"] = True
        with open(PAPER, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
    print(json.dumps({"closed": [r["pair"] for r in hit], "reason": args.reason}))



def cmd_reason(args):
    """Attach a reason score and note to an open row (the research pass does this)."""
    with ledger_lock():
        rows = [json.loads(l, strict=False) for l in open(PAPER) if l.strip()]
        hit = [r for r in rows if r["pair"] == args.pair and not r.get("closed")]
        if not hit:
            print(json.dumps({"skipped": f"{args.pair} not open"}))
            return
        for r in hit:
            r["reason_score"] = int(args.score)
            r["reason_note"] = args.note or ""
            r["unfunded"] = False
        with open(PAPER, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
    print(json.dumps({"funded": args.pair, "reason_score": int(args.score)}))


def cmd_status(_args):
    rows = [json.loads(l, strict=False) for l in open(PAPER)] if os.path.exists(PAPER) else []
    res = [json.loads(l, strict=False) for l in open(RESULTS)] if os.path.exists(RESULTS) else []
    open_n = [r for r in rows if not r.get("closed")]
    wins = [r for r in res if r["reason"] == "tp1"]
    net = sum(r["net_pct"] for r in res)
    print(json.dumps({
        "open": [{"pair": r["pair"], "entry": r["entry"], "tp1": r["tp1"], "stop": r["stop"]} for r in open_n],
        "closed": len(res), "wins": len(wins),
        "hit_rate": round(100 * len(wins) / len(res), 1) if res else None,
        "cum_net_pct": round(net, 2),
    }, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["registry", "prefilter", "tickers", "score", "report", "open", "grade", "status", "portfolio", "close", "reason", "auto"])
    ap.add_argument("--raw")
    ap.add_argument("--metrics")
    ap.add_argument("--candles")
    ap.add_argument("--pair")
    ap.add_argument("--tickers")
    ap.add_argument("--reason")
    ap.add_argument("--score")
    ap.add_argument("--note")
    a = ap.parse_args()
    {"registry": cmd_registry, "prefilter": cmd_prefilter, "tickers": cmd_tickers, "score": cmd_score,
     "report": cmd_report, "open": cmd_open,
     "grade": cmd_grade, "status": cmd_status, "portfolio": cmd_portfolio, "close": cmd_close, "reason": cmd_reason, "auto": cmd_auto}[a.cmd](a)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.exit(0)
