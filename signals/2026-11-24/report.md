# Signal 2026-11-24

**Verdict: stand_aside**  
Regime: BTC -6.15% on 7d at $60342.19 · fear/greed 11 (Extreme Fear)

Mode: paper · pot: 1.0 ETH

No setup cleared the bar. Cash is the position.

## 1. RE-USD — score 0.8615 · R:R 1.5

- entry limit **0.2165** · TP1 **0.231655** · stop **0.2064**
- size 1961.05 (~$423.98) · time stop 2026-12-01
- 24h 7.3% · mom 3.211 · ATR 2.336% · spread 0.1385% · ext 3.64%
- thesis: _On-chain reinsurance (Re Protocol, TGE 18 Jun 2026): Nexus Mutual put $9M into reUSDe on 17 Nov, deposits passed $400M, Resilience has $165M deployed to Cover Re. Every positive is 4-7 days stale - no forward-dated event before the 1 Dec stop, and the December update lands outside it. Sharpest flaw is capture: RE is a governance token and the $9M went into reUSDe, which is where the yield accrues - buying RE buys the vote, not the revenue. Also fails depth (0.139% spread on 282k volume, thinnest name in the scan), cost coverage (7.0% target = 2.33x the 3% round trip, under the 3x bar) and structure (entry 3.8% over the 21 Nov EMA20). Passes supply only: small linear ecosystem releases (7.09M on 17 Oct, ~0.7% of supply), no cliff inside the window. 1/7._
- invalidation: _Already invalid at scan: 3.8% above EMA20 on a 2.3% ATR means a bid at 0.2165 is a bid at the local high. Re-qualifies at 0.2086 (EMA20) with the spread under 0.05% - at that entry the 7.0% target clears 3x cost. Under 0.2064 it is a mechanical stop-out by construction._

## 2. MON-USD — score 0.6484 · R:R 1.5

- entry limit **0.013552** · TP1 **0.01479472** · stop **0.01272357**
- size 31429.0 (~$423.98) · time stop 2026-12-01
- 24h 13.75% · mom 0.88 · ATR 3.071% · spread 0.0516% · ext 7.88%
- thesis: _The real event of the week: 16.61B MON (32.4% of released supply, ~1.4x market cap) unlocked 05:30 UTC today, three hours before the scan, and MON ate it - ATL 0.01152 yesterday, +13.75% 24h, 5.6M volume, now 0.01349. Next tranche is ~945M on 24 Dec, outside the 1 Dec stop, so no further supply inside the window. Capture passes (MON is Monad's gas/staking token); cost coverage passes at 9.17% vs 3% = 3.06x. Fails structure hard: the limit at 0.01355 sits 8.4% over the EMA20 of 0.01250 - a market order in disguise, on a 3.07% ATR name. Depth marginal (0.0516% vs the 0.05% bar, though volume is real). Tape fails: BTC -6.15% 7d, fear/greed 11. Insiders received tokens ~47% under the $0.025 sale price, so selling stays profitable - the cliff is absorbed, not resolved. 4/7, under the 5 bar._
- invalidation: _Stand aside at 0.01355. The idea is right and the price is wrong: bid 0.0128-0.0130 (EMA20 plus a little), 24-48h expiry, which restores structure and the 3x coverage. Abandon on a loss of 0.01152 (yesterday's ATL) - that refills the post-unlock low and proves the cliff was not absorbed. Over 0.0140 before a fill, let it go._

## 3. CAP-USD — score 0.6395 · R:R 1.5

- entry limit **0.09848** · TP1 **0.10677202** · stop **0.09295429**
- size 4286.0 (~$423.98) · time stop 2026-12-01
- 24h 6.91% · mom 0.883 · ATR 2.793% · spread 0.0609% · ext 0.52%
- thesis: _Cap, stablecoin credit protocol (cUSD/stcUSD, TGE 26 Jun 2026). Best structure in the scan - entry 0.52% over the EMA20, essentially at the mean - on 767k volume. But there is no dated catalyst: coverage says the rallies had 'no confirmed catalyst', the 10 Nov whale-withdrawal claim is unverified, TVL is falling under the price, and Cap V2 is unscheduled. Cost coverage 8.42% vs 3% = 2.8x, just under the bar; depth 0.0609% just over it. Passes capture (governance token of a protocol with real fees). 3/7._
- invalidation: _Blocked by slots as much as by score. Qualifies if a dated CAP event appears (V2 date, listing, integration) - at 0.0985 it is already correctly positioned, so no chase is needed. Under 0.09295 (the desk stop) the mean-reversion premise is dead._
