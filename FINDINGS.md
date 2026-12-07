---
created: 2026-11-18
status: living
tags: [crypto, findings, desk]
---

# Findings — what the desk has actually learned

Vault copy, referenced by the desk. Parent: [[Crypto Trading Memory]] · Playbook: [[Crypto/Playbook]]

Living file. Read before changing config or scoring. Every entry is dated and, where it
came from a run, points at the artifact. Do not delete entries that turn out wrong — mark
them superseded and say why, so the same conclusion isn't re-derived later.

Rules live in `config.json`. Reasoning lives here. Numbers proved here get promoted into
config, not into vibes.

---


- 1. The fee floor decides the target (established 2026-11-18)
- 2. A fixed stop fights the instrument (established 2026-11-18)
- 3. 4.1× overcommitment (bug, found 2026-11-18)
- 4. Wider universe = thinner books (2026-11-18)
- 5. Volume gate is unproven (open)
- 6. Regime matters more than score (2026-11-18)
- 7. Provider reliability shapes architecture (2026-11-17)
- 8. Scaling/slippage on stop-outs (open)
- Open questions
- Superseded
- 9. Rule reset — 3%/2.5% -> 6%/ATR stop, 7-day hold (2026-11-18)
- 10. The reason test (2026-11-18)
- 11. First result, and the reason test earns its keep (2026-11-19)
- 12. Stop formula bug — floor silently replaced 2xATR (2026-11-19)
- 13. Full setup audit (2026-11-19)

## Contents

- 1. The fee floor decides the target (established 2026-11-18)
- 2. A fixed stop fights the instrument (established 2026-11-18)
- 3. 4.1× overcommitment (bug, found 2026-11-18)
- 4. Wider universe = thinner books (2026-11-18)
- 5. Volume gate is unproven (open)
- 6. Regime matters more than score (2026-11-18)
- 7. Provider reliability shapes architecture (2026-11-17)
- 8. Scaling/slippage on stop-outs (open)
- Open questions
- Superseded
- 9. Rule reset — 3%/2.5% -> 6%/ATR stop, 7-day hold (2026-11-18)
- 10. The reason test (2026-11-18)
- 11. First result, and the reason test earns its keep (2026-11-19)
- 12. Stop formula bug — floor silently replaced 2xATR (2026-11-19)
- 13. Full setup audit (2026-11-19)
- 14. ICNT entered unfunded — mechanism fixed (2026-11-19)
- 15. The reason test now binds the top of the ranking (2026-11-22, paper, rules frozen)
- 16. The entry price is a market order in disguise (2026-11-24)
- 17. The 20–21 Nov drawdown, written up properly (2026-11-24)
- 18. Late catch-up run, and the fourth same-day judgment close (2026-11-25)
- 19. Sixth same-day close, and the defect has moved (2026-11-26)

## 1. The fee floor decides the target (established 2026-11-18)

Taker fee on this account is ~0.5% per leg, ~1.0% round trip, measured on live fills
(2026-11-16 dust sweep: 0.048%-0.5% per leg). On an $876 position:

| target / stop | net win | net loss | R:R | win rate needed | fees as % of win |
|---|---|---|---|---|---|
| 3% / 2.5% | $17.52 | $30.66 | 0.57 | **63.6%** | 33% |
| 6% / 4% | $43.80 | $43.80 | 1.00 | 50.0% | 17% |
| 8% / 5% | $61.32 | $52.56 | 1.17 | 46.2% | 13% |
| 10% / 6% | $78.84 | $61.32 | 1.29 | 43.8% | 10% |

**A 3% target demands 63.6% accuracy.** A momentum score does not deliver that on hourly
noise. Widen the same trade and the hurdle halves. This is the single most important number
on this file.

## 2. A fixed stop fights the instrument (established 2026-11-18)

Same ATR/stop ratio applied to three names on one run:

| name | ATR | 2.5% stop as ATR | honest 2×ATR stop |
|---|---|---|---|
| CT-USD | 2.02% | 1.24 ATR | 4.0% |
| typical mid-cap | ~3.3% | 0.76 ATR | 6.6% |
| ICNT-USD | 7.07% | **0.35 ATR** | 14.1% |

A 0.35-ATR stop is a third of one normal hour. The rule wants to be
`stop = max(2 × ATR, 4%)`, target `1.5 × stop`, so R:R is 1.5 gross on every name
instead of 0.57 on all of them.

## 3. 4.1× overcommitment (bug, found 2026-11-18)

The daily script opened every candidate on every run and never checked `max_positions` or
whether a pair was already open. Result: 8 open rows, CT duplicated, $7,132 notional on a
$1,750 pot. Combined stop risk $245 = **14% of the account on one day's ideas**, against a
5% intent. Fixed by: respect slots, skip open pairs, half-size until funded.

## 4. Wider universe = thinner books (2026-11-18)

Moving to public endpoints grew the scan from 44 pairs to 514 online. Of the 11 names that
cleared the volume gate, **8 died on the 0.15% spread gate**. The top of a momentum ranking
on a public universe is mostly illiquid. The gate is doing necessary work, not over-filtering.

## 5. Volume gate is unproven (open)

Nothing has ever been rejected for low volume — every survivor so far is inside the 14-day
new-listing exemption. `min_quote_volume_usdc` has not yet been tested by a real rejection.

## 6. Regime matters more than score (2026-11-18)

BTC ~$64k, ETH ~$1,750-1,800, sentiment "extreme fear" (index 11-22), ETF outflows. All
three nominees rose into a red tape. Relative strength in a downtrend is still swimming
against the current and the week's paper results will show whether it's worth taking.

## 7. Provider reliability shapes architecture (2026-11-17)

Two cron runs died on model-provider stalls (streams killed at 955s and 1437s, lease lost
after 22 and 81 minutes). Market data now comes from public endpoints with **zero model
turns**; the LLM only researches the shortlist. Never put the model back in the fetch path.

## 8. Scaling/slippage on stop-outs (open)

Stop-outs are market orders. On a thin book a 7% ATR name can fill well past the stop.
Unmeasured — needs paper evidence before trusting ICNT-type sizing.

---

## Open questions

- Does a 6% target clear its 50% breakeven in this regime? Paper can answer within a week.
- Is relative strength during extreme fear a real edge or a slow bleed?
- Does the new-listing exemption let junk through once the 14 days elapse?
- What is the actual stop-out slippage on the bottom half of the volume distribution?

## Superseded

- *(none yet)*

## 9. Rule reset — 3%/2.5% -> 6%/ATR stop, 7-day hold (2026-11-18)

Supersedes the numbers in entry 1 as the *operative* rules, but keeps them as the evidence
for why. Config changed the same day:

- target = 1.5 x stop (was fixed 3%)
- stop = max(2 x ATR, 4%) (was 1.5 x ATR, 2.5% floor)
- time stop 7 days (was 3)
- score bar 0.60 (was 0.55)
- position 0.25 of pot, i.e. half size, until real ETH is deposited
- rescanned after the change; CT stop moved to the 4% floor and its target to 6%, R:R 1.5 gross

Ledger archived to `paper/archive-2026-11-18-oldrules.trades.jsonl` so the week measures the
new rules, not the condemned ones. Regime is now logged on every signal (BTC 7d change and
the fear/greed index) so results can later be conditioned on tape: today BTC -16.19% on 7d,
fear/greed 11 (extreme fear).

### What the rescan showed

Top of the new ranking was a different set: SENT (0.898), CT (0.733), ZORA (0.701). Every
name now carries a 4-8% stop instead of a 2.5% leash, and targets of 6-12%.

### New risk found in the same pass

SENT has **$5.32M of tokens unlocking inside its own 7-day time stop** - a supply event
landing while the trade is open. The frame must now check the unlock calendar against the
holding window, not just ATR. Added to open questions.

## 10. The reason test (2026-11-18)

A rank-normalised score is a queue position, not a reason — and with a two-name sample the
scores are degenerate by construction. So every candidate is now judged on seven things and
the count is recorded as `reason_score`: dated catalyst in window, structure, depth, cost
coverage, no supply event in window, token accrual, tape alignment. Minimum 5/7 with the
catalyst present, or stand aside.

First application, same day:

- CT-USD 5/7 — passes catalyst (11 Nov $10m fyUSD vault), structure, depth, cost, supply.
  **Fails token accrual** (CT holds no claim on protocol fees) and **fails tape** (BTC -16% on
  7d). Logged at half size as a declared technical trade, not a value one.
- ZORA-USD 3/7 — no dated catalyst, unverified vesting, ~$381 monthly income accruing nowhere
  near holders. Dropped.

Rule that came out of it: two fails on accrual in a row means the book is technical-only and
sizing stays small until a name with real fee capture appears.

## 11. First result, and the reason test earns its keep (2026-11-19)

CT-USD closed at TP1 +7.515% net after fees in one day (entry 0.11533 on 11-18, exit 0.12515,
`paper/results.jsonl`). n=1, so this proves nothing about the 50% breakeven in entry 9 yet — it is
one win, on a name the reason test had already flagged as a technical 5/7 with accrual and tape
failing.

The same day, the reason test rejected every fresh candidate while the tape was -13% on 7d:
PEARL 4/7, VVV 4/7, ZRO 3/7. The binding constraint was never the score — the top-ranked name
scored 0.9956. Two structural facts did the real work: **PEARL and VVV both sat above the 20-EMA**
(7.31% and 4.89%), i.e. the momentum ranking systematically surfaces extended entries, and **ZRO's
only dated catalyst (30 Nov mainnet) fell outside its own 7-day time stop** while an unlock landed
inside it. Structure and the catalyst-window check are what stopped a three-name add on a red day.

Worth measuring: if relative strength in extreme fear is genuine edge, rejecting the extended entry
will cost more winners than it saves. If it is a slow bleed, this is the pass that pays. Paper can
answer inside the week; do not tune `max_extension_pct` off today alone.

## 12. Stop formula bug — floor silently replaced 2xATR (2026-11-19)

`max(entry - 2*ATR, entry*0.96)` returns the TIGHTER of the two, so every high-ATR name got
the 4% floor and the ATR term was dead code. PEARL (ATR 7.57%) was stopped by a 4% move on a
name that moves 7.5% an hour and was 6% under water within a day.

Fixed to `stop = entry - max(2*ATR, 4% of entry)`, capped at 30%. PEARL re-based from
2.2548 to 1.993 (15.14% risk, $68 on the half-size position) instead of being closed at the
stop. The 08:00 ATR-scaling lesson stands; what failed was the arithmetic, not the intent.

Also exposed: the grader only runs at 08:00, so nothing watches the book between runs. On
paper that is survivable; live it is not. Needs resting stop orders on the venue or a much
more frequent grade.

## 13. Full setup audit (2026-11-19)

Ran an end-to-end audit. Nine findings, seven fixed in the same pass.

**Critical, fixed:**
- `kill_switch_week_pct` was in config but **never implemented** — the weekly −10% brake was
  decorative. Now sums realised percentage over the trailing 7 days and forces `stand_aside`
  when breached. Verified with a synthetic −20% row: verdict flipped, and a −11% week was
  correctly *not* enough because CT's +7.5% offsets it.
- Concurrent watchers **all announced the same close** (three identical messages) though only
  one wrote it. Grade now reports only what it closed under the lock; 4-way test gives exactly
  one announcement.
- The ledger lock only covered the read, leaving the rewrite unguarded. Whole read-modify-write
  is now inside `flock`; `cmd_open` refuses a duplicate pair.

**Moderate, fixed:**
- Watcher used `last` trade price — one odd print could trip a stop. Now book mid, last as
  fallback.
- Grader failures were swallowed (`capture_output` with exit 0), so a broken grader looked
  like a quiet market. Now prints `WATCHER ERROR` and exits non-zero.
- Paper fills were free at the trigger price. Stops and time exits now pay a 0.15% haircut;
  targets still fill at the limit.
- `tp2_trail_atr_mult` was unused config, implying a trailing exit that did not exist. Removed.

**Open, accepted:**
- 3-minute sampling cannot see a wick; the watcher dies with the Mac; mid is not a fill and no
  depth is modelled. All are reasons the live path needs venue-side stops.
- Vault hub linked only Findings — Playbook, Universe, Signals and Trades were orphans. Now mapped.
- Machine verified: `SleepDisabled 1`, `com.tj.crypto-desk-keepawake` loaded, disk 17% used,
  four jobs scheduled and last-run ok, no credentials in the desk files.


## 14. ICNT entered unfunded — mechanism fixed (2026-11-19)

A verification re-run of the 08:00 script opened ICNT-USD at 0.419 and filled the second slot.
Measured an hour later: **spread 0.4022%** against a 0.15% gate, 8.1% above the mean, +50.9% on
the week, an unlock on 20 Nov inside the window, and no catalyst or invalidation anywhere.
Two or three of seven at best — a name that had been explicitly skipped the day before for
"a stop tighter than one hourly range" now re-entered on a mechanical rerun.

Root cause is ordering, not the name: **the script opens before the research pass can judge.**
The gate that should have stopped it (spread) passed at scan time on a stale quote and was
0.40% minutes later.

Closed the same hour at 0.41725, -1.82% net, reason `unfunded`. Structurally fixed:

- `cmd_open` marks every entry `unfunded` until something reasons about it
- new `desk.py reason --pair X --score n --note ...` for the research pass to fund a row
- new `desk.py close --pair X --reason ...` for manual judgment closes
- the grader closes any row still unfunded on a later day, reason `unfunded-timeout`
- skill rule: fund every open row or close it; an unfunded position is a slot spent on nothing

Verified both directions: a fabricated unfunded row from the previous day closed on grade, and
a funded row with a same-day timestamp survived.
## 15. The reason test now binds the top of the ranking (2026-11-22, paper, rules frozen)

The booking of the tightest spread gate at 0.15% and the reason test's 0.05% depth bar are pulling
apart. Today's two top names cleared the gate and both failed the reason test on depth (DRV 0.1422%,
VVV 0.0611%), so the mechanically-opened rows were 3/7 and 4/7 rather than the 5/7 the rule wants.
At the same time cost coverage collapsed with the tighter stops: VVV's 4.31% stop produced a 6.46%
target, only 2.15x the 3% round trip (the 6%/4% baseline in §1 assumes 1.5x on a 4% floor).

Observations to carry, not to act on until the freeze lifts on 2026-11-26:

- **Depth bar sources.** DRV's 0.14% is a Coinbase-side artifact of a name whose real depth sits on
  Upbit (81.7% of volume) and Gate. Judging USD-book spread on a Korean-listed name overstates the
  cost of exit. Candidate fix: quote depth off the pair's own book only when it carries the volume.
- **Cost coverage is an emergent property, not a rule.** A name with a 4% stop can never clear 3x
  under a 1.5x multiplier. Either the multiplier rises with tight ATR names or the 3x bar has to be
  read against the achievable target, not the stated one.
- **The tape filter is carrying the book.** Six of seven closed paper trades are long momentum into
  extreme fear; two stops (-16.9%, -6.2%) account for the entire -6.84% cumulative. Hit rate 43% at
  n=7. This is the §6 question arriving with numbers, and it is the one that decides go/no-go.

Artifact: signals/2026-11-22/signals.json (reason_score per name), paper/results.jsonl.

---



## 16. The entry price is a market order in disguise (2026-11-24)

MON was opened at a limit 8.4% above its 20-mean, RE at 3.8% above. Both then fell: -3.74% and
-1.68% net, closed the same day by judgment before their stops. Together -5.4% in one session.

The cause is mechanical, not a judgment slip. `entry_limit` is derived from the current price,
so it sits wherever price already is; the "limit" adds no discipline and the desk buys extended
by construction. Every structural gate then reads as satisfied because the extension check is
measured against a stop that was itself derived from the extended price.

Worse, the score does not see it: **RE scored 0.8615, the highest on the board, and rated 1/7**
on the reason test — no forward catalyst, no token capture, 0.139% spread. Rank and quality are
only loosely related because momentum, volume, trend, ATR and spread say nothing about *why* a
name should go up, or *at what price* it should be bought.

Fixes, from 2026-11-26 when the freeze lifts (change one at a time, log each):

1. **Entry limit at or below mean +2%.** Above that, skip the name or queue it. This alone would
   have kept both MON and RE out at their bad prices.
2. **Cap cost coverage against the achievable target**, not the stated one - a 4% stop with a 1.5x
   multiplier yields 6%, which is 2x the round trip, not the 3x §1 assumes.
3. **Put catalyst, capture and supply into the score**, so 0.86 stops meaning "the best of a bad
   set" and starts meaning "a tradeable name".

Until then the reason test stays the binding filter, and it is doing more work than the score.

## 17. The 20–21 Nov drawdown, written up properly (2026-11-24)

Never documented at the time, so it goes on the record now with numbers.

**20 Nov.** PEARL, opened the day before at 2.3487 with a re-based 1.993 stop, gapped through it and
filled at **1.97538 — 0.9% beyond the stop** — for **-16.89% net**, the worst trade of the book. The
stop overshoot is the point: a 3-minute local watcher cannot protect a level on a thin book, which is
exactly why live stops belong on the venue. Same morning CT was re-entered at 0.12765 and stopped the
same day for **-6.19%** — a second bite of a leg that had already paid, 2.2% above the previous exit.

**21 Nov.** Seven-day realised hit **-16.11%** and the kill switch fired, blocking new entries. Two
names scored that morning (VVV 0.85, XPL 0.77); the pass funded neither. VVV then ran to TP1 for
**+9.19%** — the brake cost a winner, and that is the brake working as designed, not a fault.

Consequence to carry: **the kill switch starves the sample.** Correct behaviour, but the 30-trade
contract needs pace, so the pre-commit is that being behind pace at the 4 Dec checkpoint makes the
verdict `extend` rather than a squeezed go/no-go.

Also from this window: two of seven trades were closed by judgment within hours of opening (RE 1/7,
MON 4/7) after the reason test failed them. Between the stop overshoot, the double-entry and the
market-order-in-disguise limits of §16, the leak is not the thesis being wrong — it is the entry being
late and the exit being local.


## 18. Late catch-up run, and the fourth same-day judgment close (2026-11-25)

The 08:00 job did not fire — the Mac was asleep and the catch-up tick only landed at 15:07 — so the
scan ran **seven hours late** and both entries priced at the late print. Worth separating the two
effects: the lateness made bad entries worse, but it did not create them.

Engine verdict `propose` on scores 0.8739 (PROS) and 0.7061 (OPG). The reason test closed both the
same afternoon, 2/7 and 4/7, net **-1.49%** and **-0.91%**.

- **PROS** (Pharos Network — the Coinbase PROS ticker is Pharos, not the delisted Prosper): 3.75%
  over the EMA20, 0.126% spread = 2.5x the depth bar, and a **28 Nov unlock of 9.85M PROS (1% of
  supply, ~6.9% of mcap)** landing three days inside a 7-day stop. Two days of +25% with no dated
  catalyst. Four of seven failed; only cost coverage and capture passed.
- **OPG** (OpenGradient): the one structurally correct entry of the pair — 2.26% *below* the EMA20,
  4.67x cost coverage, the 21 Nov 9.13M tranche already absorbed — but CMC-AI's 25 Nov check found
  no verified catalyst at all, just a 304% volume expansion and two social lists, and the spread was
  0.131%.

**Observation to carry into the 26 Nov checkpoint:** the last four entries (RE 1/7, MON 4/7, PROS
2/7, OPG 4/7) were all opened at or after a multi-day run and all closed inside a day. The score
keeps voting for whatever has already moved, because there is no structure term in it — the
`max_extension_pct` gate is 12% while rule 9's real line is +2% over the mean, so a name at +3.8%
sails through the gate and still gets bought at the local high. Candidate change for the checkpoint:
derive `entry_limit` from the EMA20 (mean or mean + 1%), not from the current price, and let the row
sit `queued` until filled. No config edit yet — rules are frozen to 26 Nov.

Sample after this: n=13, hit rate 38.5%, expectancy **+0.23%/trade**, DRV alone 415% of the +2.98%
net. Nothing here authorises live money.


## 19. Sixth same-day close, and the defect has moved (2026-11-26, checkpoint day)

**BLUR 2/7, VVV 3/7 — both opened 08:01, both closed 08:26, -1.645% and -3.467%, -5.1% combined.**
n=15, cum **-2.13%**, hit rate 33.3% against a 34.6% breakeven, expectancy **-0.14%/trade**, DRV
alone 580% of net. Hit rate is now under breakeven for the first time in the sample.

The important finding is that **extension is no longer the failure mode**. These were the two best
entry structures since 18 Nov — 0.98% and 0.37% over the 20-EMA, both inside rule 9's +2% line and
both at the mean rather than above it — and both still lost. §16's fix 1 (derive the limit from the
mean) would have admitted both without complaint, because by the time a momentum score surfaces a
name the EMA has caught up to the run. **"Not extended against the mean" is not the same thing as
"not late."**

What was actually wrong is upstream of price: every catalyst had already fired. VVV's three (Hayes's
$40 call 17 Nov, Minds 17 Nov, HTX/CoinJar 20 Nov) were 6-10 days old and inside a +28% week; BLUR
had no catalyst at all, just a $12.8K-liquidation squeeze on $21M of open interest and a delisting
three days out. The top score on the board, 0.8585, rated 2/7 — the score is still a ranking of
what has moved, and the reason test is still the only thing reading forward.

Candidates to take into the checkpoint decision (no config edit yet):

1. **A move-age term in the score** — days since the last >15% day, or pct24 against the 7d move.
   Today both would have scored badly on it while scoring well on everything the current formula sees.
2. **Enforce the catalyst rule in code.** Two of three names had no forward-dated catalyst and both
   still reached the shortlist; the check currently only exists in this prose and in the 08:20 pass.
3. **Derive the time stop from the catalyst date, not the calendar.** PUMP's only real event (4 Dec
   Block0 fee → 50% of the take to PUMP buyback and burn) lands one day past a fixed 7-day stop, so
   the desk would expire the row the day before the thing it was bought for.

One more number worth keeping in view: of today's -5.1%, **2.3 points were pure round-trip cost** on
a book whose mid barely moved (-2.8% across both). At 1% per round trip, six same-day flips in a row
spend ~6% of capital on fees while learning nothing. The reason test is right to close them; the
entry needs to stop creating them.

Do not tune the spread bar off today: it bound on two of three names (0.1415%, 0.0941% against a
0.05% line), which reads like the filter being too tight, but every candidate was also mid-run.

## 2026-12-01 — `desk.py close` books unfilled bids as trades (bug)

Observed: the pass closed USELESS-USD while it was still `pending` (limit bid 0.08603, never reached — spot 0.0885). `cmd_close` ignores `pending` and books a round trip at the live mid plus the 0.15% slippage haircut and 2x 0.5% fee: +1.01% on the day, when a cancel with no capital deployed costs nothing.

Consequence: a cancelled bid shows up in `results.jsonl` as a win. With a memecoin bid that never fills, the record books +1% of phantom profit and the hit rate improves without any trade having happened. Both directions are wrong — a pending row that gets cancelled on a strong tape books a fake gain, and one cancelled on a weak tape books a real-looking loss.

Fix wanted (not applied — rules frozen, bug fix needs its own change): in `cmd_close`, if `r.get("pending")` is true, write `exit = entry`, `net_pct = 0.0`, `slip_pct = 0`, reason prefix `cancel:`, and skip the fee term. Keep the reason text.

Evidence: `paper/results.jsonl` 2026-12-01 USELESS row — pending true, exit 0.08776 vs entry 0.08603, net +1.009%. Trades 2026-12-01 note carries the caveat.

## 2026-12-02 — a dated catalyst does not survive an extended entry

MON had the cleanest forward event the desk has seen in a week (Binance spot listing, 10:00 UTC, announced 07:54 the same morning) and still rated 3/7 and got closed. 100 minutes before the event the Coinbase mark was already 5.03% over the 20-mean because the Bybit reaction had printed +16% and surrendered half of it within 30 minutes. Rule 9 held the name out: the bid was 2.9% under market and never filled.

Consequence for the standing thesis that "the score has no catalyst term": adding one would not have saved this. The binding constraint was extension, not catalyst absence — the engine ranked MON top precisely *because* the move was already in the price. Any future catalyst term has to be paired with the extension test, or it will just promote names that are further into their move.

Recorded trade costs: MON -0.31% (bid cancelled, charged exit slippage under the known pending-row bug), TRUMP -1.89%. Both rows were under an hour old. Second-order number worth watching: nine of the last ten closes are now research-pass judgment closures averaging -1.13% each, i.e. the book's bleed is entry/exit cost on names that never deserved a slot, not stop-outs.

## 20. A catalyst can be real, dated and useless (2026-12-04, paper)

ARB rated 2/7 and was closed 5 minutes after the engine opened it. The event was genuine and
sourced: a Constitutional AIP to release 8,425.997 ETH / 74,559,805 ARB frozen after the Binance
hack cleared its 150m ARB quorum on 2 Dec with 160.6m in favour. It also closed the same day as the
scan. Nothing about it was fabricated, and every article covering the name was bullish on it.

The reason it was still untradeable: **the proposal's own execution path puts the payoff outside
the holding window.** Arbitrum constitutional proposals pass through an 8-day L2 timelock, a ~1-week
L2->L1 message delay and a 3-day L1 timelock — ~18 days before anyone can execute, earliest ~22 Dec
— and an ADGM injunction listing both balances against the Foundation has to be lifted first. The
desk's stop is 11 Dec. The buy would have expired eight days before the thing it was bought for,
plus 74.6m ARB returning to Binance is not a supply reduction.

**Rule: date the catalyst by when the cash moves, not when the vote/announcement/listing happens.**
Rule 1 asks for a dated catalyst inside the window and the 08:20 pass has been reading the headline
date. Timelocks, governance delays, court dates, TGE-to-listing gaps and "Q1" delivery windows all
sit between the announcement and the effect. If the execution path is longer than the time stop, the
catalyst fails on rule 1 — no matter how clean the structure (this one was 0.84% *under* the mean,
the best entry geometry in a week).

Supporting numbers, since they point the same way: spread 0.1424% (2.8x bar), target 8.19% = 2.7x
round-trip cost (under the 3x line), ARB governance-only with no fee switch, and BTC -19.93% on 7d
with the CMC fear/greed at 4 and Glassnode's largest capitulation day on record (Decrypt, CNBC,
CoinDesk 4 Dec). 2/7, closed -1.56% including the 1% round trip.

**Second-order number that is now the story.** Three research-pass closes in one day (INJ -1.25%,
TRUMP -1.13%, ARB -1.56%) = -2.94% to hold nothing across a 20-hour window. n=24, money-positive
rate 25.0%, cum -10.43%, expectancy -0.434%/trade, breakeven 30.0%. Thirteen of the last fourteen
closes are judgment closures averaging -1.24%. The engine's open step is generating more cost than
the stop-out distribution is, and the fix is upstream: nothing should reach `open` on a day when the
reason test is already known to be short of 5/7 at 08:00. Options for the 9 Dec checkpoint, no edit
yet — (a) run the reason test's mechanical subset (depth, cost coverage, extension) as a code gate
before `open`; (b) make a `queued` state that sizes nothing until the pass funds it; (c) charge the
pending-row bug's missing zero to make the churn visible in the record.
