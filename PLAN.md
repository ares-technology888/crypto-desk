# Crypto desk — daily screening + paper/live trading pipeline

Status: DRAFT — awaiting go-ahead
Owner: TJ · Built by: Hermes (Daisy)
Account: Coinbase, portfolio `54415d7d-7f3b-5915-be70-9f193c055638` ("Default")

## 1. Objective

Standing daily screening of **every tradeable asset on Coinbase UK**, producing a
ranked, sized shortlist for **long-only spot scalps targeting 3–5% gross per trade**,
with a weekly diff that catches newly listed assets. TJ approves each trade; nothing
auto-executes.

## 2. The arithmetic this has to survive

Observed taker fee on this account: **~0.5% per leg** (0.048% on the SKY leg, 0.5% on
the ETH leg, measured on live fills). Round trip ≈ **1.0%**.

| Target | Gross per trade | Net after fees | Fee take |
|---|---|---|---|
| +3% | £41 on 1 ETH @ £1,380 | ~£28 | 33% of target |
| +5% | £69 | ~£55 | 20% of target |

Rules that follow, non-negotiable in the scoring model:

- Minimum target distance must be **≥3× round-trip cost (≥3%)** or the trade is
  fee-negative even when it's right.
- **Limit entries, never market entries.** Post-only limit at or inside the bid for
  the entry leg; market only on stop-outs. Half the fee problem is slippage.
- At 3% target / 1.5× ATR stop the win:loss ratio has to stay above 1.2 or the model
  loses in chop regardless of hit rate.

## 3. Honest constraint: the account

Current balance is 0.00005 ETH (£0.07). **Stage 1 runs in paper mode** until TJ
deposits. Paper mode uses live prices and real fees, logs hypothetical fills, and
grades the model — one full week minimum before any real ETH moves.

## 4. Universe

44 spot pairs, ~24 unique assets, all USD/USDC plus EUR/GBP stable pairs. Verified
via `PRODUCTS_LIST(product_type=SPOT)` — no pagination, single call, ~44 records.

- Deduped to **one pair per asset, USDC preferred** (sells land in USDC; the buy leg
  can spend it).
- Stablecoins (USDC, USDT, USDS, EURC, DAI) go to a **parking** bucket — not ranked
  as candidates.
- `universe.json` is the registry: pair, base, quote, base_increment, base_min_size,
  quote_increment, status, first_seen, last_seen.

## 5. Pipeline

### 5.1 Daily screen — 08:00 UK (before London open)

Hard gates, applied before any research spend:

| Gate | Rule |
|---|---|
| Volume | 24h quote volume ≥ $500k |
| Spread | best_ask/best_bid spread ≤ 0.15% |
| Tradeability | position size ≥ 20× base_min_size |
| Status | `online` only |

Scored survivors, rank 0–1 each, weighted:

- **Momentum** (3d/7d/30d ROC, ranked) — 30%
- **Volume expansion** (24h vol ÷ 20d avg) — 20%
- **Trend** (price vs 20/50 EMA) — 20%
- **Volatility adequacy** (ATR% between 1.5 and 12 at 1h) — 15%
- **Spread quality** — 15%

Extension guard: reject if >12% above the 20-period mean (no buying blow-offs).

Output: **top 5** by score, with entry trigger, TP band, stop, size — nothing else.

### 5.2 Research — shortlist only

Per survivor: news, X chatter, fund/ETF flows, and scheduled catalysts (unlocks,
upgrades, delistings). Each candidate carries a one-line thesis, a confidence, and an
**explicit invalidation level**. No invalidation, no candidate.

### 5.3 Decision

Ranked card in the vault + chat. TJ replies go / no / resize. On go: preview → confirm
fee and fill → place limit entry → place TP and stop on fill.

### 5.4 Weekly listing diff — Monday 08:05

Re-pull universe, diff `universe.json`, flag every new base currency with a
first-seen date. New listings get research the same day and are exempt from the 20-day
volume sensor for their first 14 days (they have no history yet). New listings are the
only real edge a small account has: thin book, early float, attention.

## 6. Risk rules (hard-coded, not advice)

- Max **2 concurrent positions**
- Max **0.5 ETH per position**; 1 ETH pot = 2 tranches, never all-in
- Stop: 1.5× ATR(14) at 1h, or −2.5%, whichever is tighter
- TP: scale 50% at +3%, trail the rest at 1× ATR
- Time stop: 3 days flat → close, the thesis failed
- Portfolio kill switch: −10% in a week → no new entries, review only
- No entry within 30 minutes of a listing going live
- Cash is a position: if the top score < 0.55, the report says "stand aside"

## 7. Storage & output

Workspace: `~/.hermes/crypto-desk/`

```
universe.json                 registry + first_seen
snapshots/YYYY-MM-DD.json     raw metrics per run
signals/YYYY-MM-DD.json       scores, gates, survivors
paper/trades.jsonl            hypothetical fills, graded
PLAN.md                       this file
```

Vault (via `vault.py`, never by direct path):

| Note | Purpose |
|---|---|
| `Crypto Trading Memory.md` | hub — strategy, rules, lessons, links to all trades |
| `Crypto/Universe.md` | current registry, regenerated weekly |
| `Crypto/Signals/YYYY-MM-DD.md` | daily shortlist + reasoning |
| `Crypto/Trades/YYYY-MM-DD.md` | approved trades, fills, outcomes |
| `Crypto/Playbook.md` | what worked / what didn't, edited after review |

Frontmatter on every note (`created`, `status`, `tags`); each new note wikilinked from
the hub.

## 8. Scheduling & failure modes

Two cron jobs: daily 08:00 UK, Monday diff 08:05 UK. Both read-only — a broken run
costs nothing.

- Dead-man: if a run fails, the vault note says `status: failed` and the next run names
  the gap rather than silently resuming.
- Rate limits: one ticker + candles call per survivor only, universe pull cached 24h.
- Data honesty: if a price source disagrees with Coinbase's own ticker by >2%, trust
  Coinbase and say so in the note.

## 9. Build order

1. `universe.json` builder + first full snapshot *(today)*
2. Screen + scoring + gate engine, paper mode *(today)*
3. Vault notes: hub, playbook, universe *(today)*
4. Cron jobs, 08:00 / Monday 08:05 *(today)*
5. Paper week — 7 runs, graded, no money *(starts tomorrow 08:00)*
6. Review hit rate + fee drag, tune gates, then flip to live on TJ's deposit

## 10. Open items

- Deposit amount and timing (paper mode covers the gap, no rush)
- Whether to allow a 3rd concurrent position when the pot exceeds ~3 ETH
- CGT record-keeping: every fill already logs; a year-end export is a later add
