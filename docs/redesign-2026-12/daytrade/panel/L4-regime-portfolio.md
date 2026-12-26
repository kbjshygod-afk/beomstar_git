# L4 - WHEN to trade and HOW MUCH: regime gates and portfolio construction for a +3..5% target danta book

Panel member lens: market-regime / breadth conditioning and portfolio construction.
Blind round: written without reading other members' files or docs/redesign-2026-12/. No data was touched;
everything below comes from priors, market-structure reasoning, a driftless null model (section 1) and
published evidence (section 8). Nothing here is a backtest result.

## 0. Bottom line (read this first)

1. A fixed +3..5% limit-sell target gives a NEGATIVELY SKEWED payoff (capped wins, uncapped gap losses).
   Under a driftless price the structure loses exactly the costs (about -0.45% per trade), whatever
   the target, stop or time exit. A 50-60% "win rate" is what pure noise produces (table 1.2), so win
   rate is not evidence of edge. All edge must come from conditional drift; my lens can only (a) select
   the states where that drift is larger, (b) avoid the states where the left tail is fattest, and
   (c) convert a small per-trade edge into portfolio return without breaching -25% drawdown.
2. Return is a throughput product: annual return ~ U x e x 250 / h (U = average share of equity
   deployed, e = net expectancy per trade, h = sessions held). With U = 0.5 and h = 2.3, each 0.1% of
   net expectancy is worth about 5.4%/yr. Beating KOSPI over 2024-07..2026-12 (about +88%, i.e. ~29%/yr)
   needs e ~ +0.53% net per trade; beating a 50/50 KOSPI/KOSDAQ blend (~+38%) needs e ~ +0.25%.
   The second holdout half contains a KOSPI run from ~3,400 to 9,115. A capped-upside, <=100%-gross
   book is unlikely to out-run that half. My honest prior that ANY overlay below passes all sealed
   criteria is 5-15% each, about 17% for the combined stack; "nothing passes" is the modal outcome.
3. Five proposals, ranked by prior: H1 market-state gate (trend-or-washout-turn), H2 staggered,
   correlation-capped, residual-ranked slots, H3 volatility-matched target (3/4/5%) with equal-risk
   weights, H4 loss brakes with a shadow-equity re-entry, H5 one standalone rule: buying the opening
   auction on forced-liquidation (margin-call) mornings.
4. Each overlay is specified against ONE reference entry (RE, section 3) and ONE baseline portfolio
   (P0), so each is testable alone as "RE+P0 with overlay" versus "RE+P0 without".

## 1. Arithmetic this lens must respect

### 1.1 Break-even
Round-trip cost c = sell tax 0.20% + 2 x 0.015% commission + slippage. With zero slippage on auction
fills c = 0.23%; with 0.10% per side c = 0.43%; I use 0.45% below.
Net win at T = 4% is +3.55%. Break-even target-hit rate p* = L / (3.55 + L) where L is the average net
loss of the non-hits: L = 3% -> 46%, L = 4.5% -> 56%, L = 6% -> 63%.
Historical sell tax for the backtest (KOSPI incl. rural tax and KOSDAQ were equal in these years; from
memory, verify): 0.30% to 2019-05, 0.25% 2019-06..2020, 0.23% 2021-22, 0.20% 2023, 0.18% 2024,
0.15% 2025, 0.20% 2026. Report results with the dated schedule AND with a flat 0.20%.

### 1.2 Driftless null model (simulation, 200k paths per cell, not market data)
Entry at the open, target T as resting limit, close-based stop -7% sold at next open, time exit at the
close of session H, 30% of daily variance overnight, cost 0.45%. sigma = daily close-to-close stdev.

| sigma | T | H | hit rate, no drift | net E, no drift | avg non-hit | hit rate, +1% drift | net E, +1% drift | drift captured |
|---|---|---|---|---|---|---|---|---|
| 2% | 4% | 3 | 21% | -0.42% | -1.1% | 32% | +0.49% | 91% |
| 3% | 3% | 3 | 50% | -0.49% | -3.3% | 59% | +0.23% | 72% |
| 3% | 4% | 3 | 39% | -0.43% | -2.6% | 48% | +0.38% | 81% |
| 3% | 5% | 3 | 29% | -0.42% | -2.1% | 37% | +0.47% | 89% |
| 4% | 3% | 3 | 61% | -0.51% | -5.0% | 67% | +0.10% | 61% |
| 4% | 4% | 3 | 51% | -0.46% | -4.3% | 58% | +0.26% | 72% |
| 4% | 5% | 3 | 42% | -0.40% | -3.7% | 49% | +0.39% | 79% |
| 5% | 3% | 3 | 67% | -0.51% | -6.6% | 72% | -0.01% | 50% |
| 5% | 4% | 3 | 59% | -0.46% | -6.0% | 64% | +0.15% | 61% |
| 5% | 5% | 3 | 51% | -0.43% | -5.3% | 56% | +0.31% | 74% |
| 4% | 4% | 5 | 61% | -0.44% | -6.5% | 67% | +0.26% | 70% |

"+1% drift" = an extra +1% expected return accruing evenly over the first two sessions (a front-loaded
reversal-type edge). 1st-percentile trade outcome is -10% to -15% for sigma 3-5% even with the stop.
Consequences used below:
- The cap sells part of the edge: a 3% target on a 5%-sigma stock keeps only half of a 1% drift
  (noise hits the cap before the drift has accrued). The owner's 3..5% cap therefore makes very
  volatile names (ATR above ~7%) a structurally bad fit, and argues for T at the top of the range
  on volatile names and the bottom on quiet names (H3).
- Lengthening H from 3 to 5 sessions adds no expectancy for a front-loaded edge, raises the hit
  rate cosmetically, deepens the average loss and slows slot turnover by about a quarter. Short time exits are right.
- Any reported win rate must be compared with the null hit rate for the same sigma/T/H cell.

### 1.3 Throughput
| net e per trade | U | h | approx. annual return |
|---|---|---|---|
| 0.20% | 0.3 | 2.5 | 6% |
| 0.30% | 0.4 | 2.3 | 13% |
| 0.50% | 0.5 | 2.3 | 27% |
| 0.75% | 0.5 | 2.3 | 41% |
Idle cash and slow slots are the main drag, so the lens goal is "high utilisation in good states, zero in
bad states", not "always invested".

## 2. Common definitions (used by every hypothesis)

### 2.1 Prices and returns (KRX daily file)
- Base price B[t] = Close[t] - Changes[t] (exchange reference price). Daily return r[t] = Close[t]/B[t] - 1.
  Adjusted close A[t] = cumulative product of (1 + r). Adjusted O/H/L = raw x A[t]/Close[t].
- Corporate-action day: |B[t]/Close[t-1] - 1| > 0.1% (cash dividends do not move the base price).
- Halted day: Open = High = Low = 0. Excluded from every rolling statistic (need >= 15 valid days of 20).
- True range in same-day units: TRp[t] = (max(High[t], B[t]) - min(Low[t], B[t])) / B[t].
  ATRp20[t] = mean of TRp over the last 20 valid sessions ending t.
- Limit lock: r[t] >= +29% (>= +14.5% before 2015-06-15) with Open = High = Low = Close -> locked limit-up;
  r[t] <= -29% (-14.5%) at the close -> limit-down close.
- Index m of a stock = its own market's index (KOSPI or KOSDAQ). r_m, SMA(I, n),
  DD10_m[t] = I[t] / max(I[t-9..t]) - 1.

### 2.2 Universe U (evaluated at the close of signal day t)
1. Point-in-time proxy member of KOSPI top-200 or KOSDAQ top-150. (With the full KRX file: rank by
   60-session average Marcap inside each market on the last session of each month, top 200 / top 150,
   effective from the next session.)
2. Common stock only: code ends in "0"; Name does not contain "스팩" or "리츠"; no preferred shares.
3. Close[t] >= 2,000 KRW; listed >= 180 sessions.
4. No halted day in t-19..t; no corporate-action day in t-4..t.
5. Overheat hygiene (proxy for investment-warning / short-term-overheat designations that the data lack):
   A[t]/A[t-5] - 1 < +40% and A[t]/A[t-15] - 1 < +70%.
Liquidity thresholds are expressed as RANKS, never absolute KRW, because KRX-only volume has a
structural break when the Nextrade ATS started taking share in 2025-03 (from memory, verify).

### 2.3 Breadth set B_m (per market, wider than U)
All common stocks of market m with Close >= 1,000 KRW, listed >= 60 sessions, not halted on t, not in the
first 5 sessions after listing or relisting, and in the top 60% of market m by 20-session median Amount.
- BR20_m[t] = share of B_m with A[t] > SMA(A, 20)[t].
- ADV_m[t] = share of B_m with r[t] > 0.
Stocks in liquidation trading before delisting (no price limit) and new listings must not enter B_m;
the 60-session and liquidity-rank filters do this approximately.

### 2.4 Order mechanics (cron-compatible)
- Pre-open batch (08:30-08:55): (a) market-on-open sells for stop-flagged positions; (b) target limit
  sells for carried positions - plain limit on non-final sessions, "conditional limit" (조건부지정가:
  limit intraday, converts to market in the closing auction) on the final session; (c) entry buys.
- 09:02-09:05 batch: read fills; place the target limit sell for each new fill; cancel unfilled
  open-only buys.
- After the close: equity, regime state, signals. KRX orders are day orders: targets are re-sent daily.
- Target price = entry fill x (1 + T) rounded UP to the tick. Gap above target fills at the open
  (the order sits in the opening auction).
- A sell cannot fill on a locked limit-down bar: retry next session (assume this in the backtest).
- Live note: a KRX market buy reserves cash at the upper-limit price (+30%), so a pure market-on-open
  book can deploy only ~77% of cash in one morning. Live, send a marketable limit at Close[t] x 1.05
  (tick-rounded down) and cancel at 09:02; backtest equivalent: fill at Open iff Open <= 1.05 x Close[t].
- Cash from a same-morning market-on-open SELL is not available to that morning's buys. Slots freed by a
  stop are reusable the next session; slots freed by a target or a closing-auction exit are reusable
  the next morning.

## 3. Reference entry RE and baseline portfolio P0

RE is deliberately plain (a 3-session loser in a liquid stock). It exists so that overlays can be
measured; the entry lens belongs to other members. Each overlay should also be re-run on whatever entry
the lead finally prefers.

RE signal at the close of day t (stock in U):
- a. ATRp20[t-3] between 2.5% and 7.0% (measured before the drop so the drop does not inflate it).
- b. R3[t] = A[t]/A[t-3] - 1 <= -2.0 x ATRp20[t-3].
- c. r[t] < 0 (still falling on the signal day) and r[t] > -15%.
- d. No limit-down close in t-2..t.
- e. Not currently held; not in cooldown (5 sessions after a losing exit in the same stock; none after a
  target exit). One position per stock, never averaged down.

RE orders:
- Entry: market-on-open buy on t+1 (fill at Open[t+1] + slippage; skip if halted or locked limit-up).
- Target: limit sell at entry x 1.04, live from 09:02 on t+1. Because the entry is AT the open, the
  whole entry-day range is after the fill, so High[t+1] >= target counts on the entry day.
- Stop: if Close[d] <= entry x 0.93 on session 1 or 2, sell market-on-open on d+1.
- Time exit: closing auction of the 3rd session (t+3) via the conditional-limit order.

Baseline portfolio P0: 10 slots, 10% of prior-close equity each, shares = floor(0.10 x E[t] / Close[t]);
when signals exceed free slots take the most negative R3/ATRp20[t-3] first; no gate, no stagger, no
brakes; idle cash earns 0%.

Rough RE expectations for ~350 stocks (priors, not results): 5-9 raw signals per day on average but
heavily clustered on market-down days; P0 at capacity 700-900 trades/yr; average hold ~2.3 sessions;
target-hit rate 45-55% (null for sigma 3.5%: ~45%); net expectancy somewhere in -0.2%..+0.5%.

## 4. Hypotheses (ranked by prior)

### H1 - Market-state gate: GREEN / WASHOUT-TURN / RED  (prior 0.14)

Rule (state of market m at the close of t governs entries of market-m stocks at the open of t+1):
- GREEN: I[t] > SMA(I, 60)[t] AND DD10_m[t] > -8%.
- WASHOUT-TURN (WT):
  - washout day d: BR20_m[d] <= 15%;
  - trigger day tau: a washout day exists in tau-5..tau, r_m[tau] >= +1.0% and ADV_m[tau] >= 60%;
  - WT is active on signal days tau..tau+4 (W = 5) while I[t] > Lw, where Lw = lowest index close in
    tau-10..tau-1. A close at or below Lw cancels WT until a new trigger.
- RED: everything else. In RED no new entries are sent; open positions run to their normal exits.
- Precedence GREEN > WT > RED. Entry, exits, slots = RE + P0 unchanged.

Mechanism. Short-horizon long-only dip buys are liquidity provision plus unhedged market beta.
(i) Returns to supplying liquidity rise after large market declines and with volatility (Hameed-Kang-
Viswanathan 2010; Nagel 2012), and beaten-down high-beta names rebound hardest when a panic turns
(Daniel-Moskowitz 2016) - that is the WT leg, taken only after a broad up-close because a cron system
cannot manage a cascade intraday. (ii) In a persistent index downtrend the unhedged beta swamps the
reversal premium and the capped target cannot recoup gap losses - that is why RED is flat. (iii) In
GREEN the other side is retail and index-flow sellers of short-term losers in a market where dips are
bought. The gate should persist because it uses no forecast, only the state-dependence of a premium
whose providers (market makers, contrarian retail) withdraw exactly when their capital is impaired.

Fixed now: SMA 60, DD10 -8%, washout 15%, turn +1.0% with ADV 60%, W = 5, cancel at Lw.
Grid (4 parameters x 3): SMA length {40, 60, 120}; DD10 {-6%, -8%, -10%}; washout {10%, 15%, 20%};
W {3, 5, 10}.
Ranking: P0 ranking.

Falsifiers (train 2015-07..2021-12):
- mean net return per RE trade in RED is not lower than in GREEN+WT by at least 0.30 pp, with standard
  errors clustered by entry day (|t| < 2); or
- the sign of (GREEN+WT minus RED) differs between 2015-07..2018-09 and 2018-10..2021-12; or
- the gated book does not cut max drawdown by at least one third while keeping at least two thirds of
  P0's total profit; or
- the result needs 2020 (drop all entries of 2020-02..2020-06 and re-check the first bullet).
- If WT trades have lower expectancy than GREEN trades, drop the WT leg (the gate becomes GREEN only).
Expected: GREEN ~50-60% of sessions, WT ~3-6%, RED ~35-45%; 400-550 trades/yr; hit rate 50-56%;
hold ~2.3 sessions.

Pitfalls: SMA/breadth use closes up to t only and orders go out for t+1 (no look-ahead). BR20 must be
computed on the point-in-time listed set including later-delisted names, else washouts are understated.
The WT trigger day is by construction a strong up day: entries are at the NEXT open, often a gap-up,
so test the gap-up guard (skip if Open[t+1] > 1.05 x Close[t]). Index series: use price index closes
only. KOSPI and KOSDAQ states diverge (2026): gate each stock by its own market. Few independent
bear markets in train (2015-16, 2018, 2020): effective sample is the number of regimes, not trades.

### H2 - Staggered, correlation-capped, residual-ranked slots  (prior 0.10)

Rule (replaces P0; entry/exits = RE):
- Slots N = 10, weight 10% of prior-close equity; never more than 100% gross; no leverage.
- Stagger: at most K = 3 new entries per session.
- Ranking: beta_i = Cov(r_i, r_m)/Var(r_m) over the 120 sessions ending t-3, clipped to [0.5, 2.0];
  resid3_i = R3_i - beta_i x (I[t]/I[t-3] - 1); score_i = resid3_i / ATRp20_i[t-3]; most negative first.
- Cluster cap without sector data: rho_ij = correlation of (r_i - r_m) and (r_j - r_m') over the 60
  sessions ending t (>= 40 common valid days, else treated as 0). Walk the ranked list; accept a
  candidate only if at most ONE already-held or already-accepted position has rho >= 0.5 with it
  (max 2 names per linked group).
- Market cap: at most 6 of 10 slots in one market.
- Re-entry: 5-session cooldown after a losing exit in the same stock; no averaging down.
- Cash: idle cash stays in cash (0% in the test).

Mechanism. Dip signals arrive in bursts on market-down days and inside themes (batteries, semiconductor
equipment, biotech). Filling ten slots in one morning is one market/theme bet with ten tickets and
capped upside. Staggering buys later days of a multi-day slide at better prices and leaves slots for the
washout; the cluster cap removes same-theme duplication; residual ranking prefers stocks that fell more
than their beta explains, i.e. stock-specific liquidity shocks, where published reversal evidence is
strongest (within-industry / residual reversal: Da-Liu-Schaumburg; Blitz et al.). The counterparty is
the same as RE's; H2 only changes which of the competing signals are taken and when.

Fixed now: N 10, K 3, rho* 0.5, residual ranking, market cap 6.
Grid: N {5, 10, 20} with weight 1/N; K {2, 3, N}; rho* {0.4, 0.5, off}; ranking {raw, residual}.

Falsifiers (versus P0 at the same N and the same maximum gross):
- return / max-drawdown ratio not higher by at least 20% relative; or
- worst 5-session portfolio loss not smaller by at least 20% relative; or
- CAGR falls by more than 25% relative (the overlay is just under-investing); or
- residual-ranked picks do not out-earn raw-ranked picks per trade (then keep raw ranking).
Expected: 450-650 trades/yr without a gate, utilisation 40-60%, same hit rate as RE, drawdown and tail
days materially smaller. H2 cannot create expectancy; it passes only if RE (or the final entry) has it.

Pitfalls: correlations and betas end at t (no look-ahead) and exclude halted days. Residual correlation
is noisy at 60 sessions: the cap will sometimes block unrelated names; that is acceptable. With K < N the
order of processing matters: process strictly by score. Lot rounding at 10% weights on high-priced
stocks (>= 500,000 KRW) needs equity of roughly 50M KRW or more; below that allow weight drift.
Never count the cash of a same-morning stop sale as available.

### H3 - Volatility-matched target (3 / 4 / 5%) and equal-risk weight  (prior 0.09)

Rule (changes only target and weight of RE; P0 otherwise):
- ATRp20[t-3] in [2.5%, 3.0%) -> T = 3%; [3.0%, 4.5%) -> T = 4%; [4.5%, 7.0%] -> T = 5%;
  outside [2.5%, 7.0%] -> no trade. The target is fixed at entry and never moved.
- Weight w_i = 10% x min(1, 3.5% / ATRp20_i[t-3]) (a 7%-ATR name gets 5%).
- Stop -7% on the close, time exit session 3: unchanged.

Mechanism. Payoff engineering, not a new counterparty. From table 1.2: for a front-loaded edge the share
of the edge that survives the cap rises with T/sigma (50% at 0.6, ~72% at 1.0, ~89% at 1.7), while a
target far above what a quiet stock moves in 3 sessions is simply never hit and the owner's "3-5% per
trade" intent is lost. Matching T to ATR keeps the hit rate and the win/loss ratio similar across
names, so no volatility bucket dominates the left tail; equal-risk weights make each trade's P&L
contribution comparable, which stabilises the drawdown. The upper ATR bound is the honest consequence
of the cap: above ~7% ATR a 5% target truncates too much.

Fixed now: bands 3.0% / 4.5%, weight reference 3.5%, max ATR 7%, H = 3.
Grid: band edges {(3.0, 4.5), (3.5, 5.0), off = flat 4%}; weight reference {3.0%, 3.5%, off};
max ATR {6%, 7%, 9%}; H {2, 3, 5}.

Falsifiers: paired on the SAME trades, (a) the 5% target on the high-ATR bucket does not beat the flat
4% target in net return per slot-session; or (b) the 3% target on the low-ATR bucket does not beat 4%
per slot-session; or (c) equal-risk weights do not reduce portfolio daily-return volatility by at least
10% relative at equal CAGR. If only (a) holds, keep 4%/5% and drop the 3% band.
Expected: hit rate 45-55% in every band (flatter than flat-4%, where the null alone runs from ~25% to ~60% across the ATR range);
hold 2.2-2.5 sessions; trade count as RE.

Pitfalls: ATR must be measured before the signal window; bands create small discontinuities (a stock
at 4.49% vs 4.51%) - check that results do not hinge on the edges; the +1-tick fill variant matters
most for the 3% band (tick = up to 0.25% of price). Low-priced names just above a tick-size boundary
have the largest relative tick.

### H4 - Loss brakes with a shadow-equity re-entry  (prior 0.07)

Rule (on RE + P0; equity E marked at each close, halted positions at last close):
- Daily freeze: E[t]/E[t-1] - 1 <= -2.5% -> no new entries at t+1.
- Weekly freeze: E[t]/E[t-5] - 1 <= -5% -> no new entries for t+1..t+3.
- Drawdown tiers, DD[t] = E[t]/max(E) - 1 from the all-time peak:
  - A: DD <= -8% -> new positions at half weight until DD > -8%;
  - B: DD <= -15% -> HALT new entries (open positions run to their exits);
  - C: DD <= -20% -> kill switch: no entries for 60 sessions and a human review.
- Re-entry after B or C: keep running the unbraked strategy on paper (shadow equity S). Resume at half
  weight when at least 10 sessions have passed since the halt AND S[t] > SMA(S, 20)[t] (AND the H1
  state is not RED if H1 is in use). Full weight returns under tier A's condition.
- Exits are never blocked by a brake.

Mechanism. Without intraday monitoring a "daily loss limit" can only stop the next day's buying, which
is what matters: the damage in a capped-target book comes from re-loading into a multi-day cascade.
Stop rules add value only when strategy P&L is positively autocorrelated (Kaminski-Lo); for liquidity
provision the opposite is expected, because losses come when the premium is rising (Nagel). So my prior
is that brakes COST expectancy and are worth having only as insurance for the fixed -25% drawdown
criterion and against a broken edge. The shadow curve avoids the deadlock of a halted system that
has no P&L to "recover" with, and it re-admits the strategy only when the strategy itself works again.

Fixed now: -2.5% / -5% freezes, tiers -8% / -15% / -20%, wait 10 sessions, SMA 20.
Grid: daily freeze {-2%, -2.5%, off}; weekly freeze {-4%, -5%, off}; tier B {-12%, -15%, -18%};
wait {5, 10, 20}.

Falsifiers: (a) first measure the lag-1 autocorrelation of non-overlapping 5-session P&L of the
unbraked book in train: if it is <= 0, the freezes are predicted to hurt and are dropped unless (b)
passes; (b) braked return / max-drawdown ratio is not higher than unbraked; (c) braked max drawdown is
not at least 5 pp shallower. If (b) fails but (c) passes, keep only tiers B and C as pure insurance.
Expected: freezes trigger on 3-6% of sessions, tier B at most once every few years; CAGR cost 5-15%
relative; max drawdown bounded near -20% except for gap/limit-lock scenarios.

Pitfalls: equity must be marked with data available at the close of t; positions locked at limit-down
or halted are marked at the last close and overstate equity - mark locked positions at the limit price.
The shadow book must use identical fills and costs. Tier levels are peak-based, so the all-time peak
must never be reset after a halt (resetting allows stacked drawdowns beyond -25%). A brake cannot stop
overnight gaps: the true floor is set by gross exposure, not by the brake.

### H5 - Standalone rule: forced-liquidation opening auction (반대매매 open)  (prior 0.05)

Universe: U widened if the full KRX file is available to the top 500 common stocks by 20-session median
Amount with Close >= 2,000 (same hygiene filters); otherwise U.

Clock. Korean credit-loan accounts that fall below the maintenance ratio at the close of day D must
top up by D+1; unmet calls are sold at the OPENING AUCTION of D+2 with price-insensitive orders (and
unpaid same-day "misu" purchases at the open of D+3). Timing is from memory of standard broker terms;
verify against a broker's margin rules. The forced seller is active at exactly the time a cron-driven
account can trade.

Signal at the close of s = D+1:
- Market shock: r_m[s-1] <= -3.0% (shock day D) and r_m[s] <= +1.0% (no rebound yet that would cure
  the calls).
- Stock: A[s]/A[s-2] - 1 <= -8%; A[s] <= 0.80 x highest adjusted High of the last 60 sessions (holders
  are deep under water, so collateral shortfalls are likely); 20-session average of Volume/Stocks
  (ending s-2) in the top half of the universe (retail-active); no limit-down close on s; r[s] > -25%.
- Rank by A[s]/A[s-2] ascending; send at most 6 orders.

Entry: limit buy in the opening auction of s+1 at L = Close[s] x 0.98 (tick-rounded down), CANCELLED at
09:02 if unfilled. Backtest: fill iff Open[s+1] > 0 and Open[s+1] <= L, at Open[s+1]. Because the fill
can only be at the open, the entry-day High is after the fill and the target may count on the entry day
(this differs from the lead's generic day-limit-buy convention; a day-long resting limit is NOT used).
Sizing: 5% of equity per order, at most 30% in the event; if combined with another book, these six
half-slots come out of the same 100%.
Exit: target +4% (limit from 09:02 on the entry day; conditional-limit on the next session); time exit
at the closing auction of the 2nd session. No price stop (the next open is where the next wave of
forced selling prints, the worst place to sell); risk is bounded by the 5% weight and the 30% cap.

Mechanism. The other side is a forced, price-insensitive seller at a known time, after liquidity
providers have already lost money (Hameed-Kang-Viswanathan; Nagel). Requiring a gap-down open selects
mornings when that selling actually dominates; a market-wide shock two sessions earlier makes it
likely that the gap is flow, not stock news. It should persist while retail leverage and D+2 opening
liquidation remain the convention (2026 news shows record margin balances and opening forced sales).

Fixed now: shock -3.0%, stock drop -8%, under-water 20%, gap -2%, T 4%, H 2, 5% x 6.
Grid: shock {-2.5%, -3%, -4%}; stock 2-session drop {-6%, -8%, -12%}; gap {-1%, -2%, -4%}; H {1, 2, 3}.

Falsifiers: with n >= 60 fills in train, (a) net expectancy per trade < +0.5%; or (b) entry-day
open-to-close return of fills is not higher than that of the same candidates bought at the open of D+1
(the settlement-clock prediction is D+2/D+3 > D+1); or (c) profit excluding 2020-02..2020-04 is <= 0;
or (d) fewer than 60 fills exist in train (then it is untestable and should be shelved, not tuned).
Expected: 5-8 shock days a year per market, 15-40 fills a year, hit rate 45-55% (null ~45-50% at
sigma 5-6%), hold 1.5 sessions, contribution to portfolio return 1-4%/yr. It cannot beat the index
alone; its role is a module that is active exactly when H1 is RED.

Pitfalls: a buy on a bar that opens locked at limit-down does fill in reality (sellers are queued), and
the position can then stay locked for days - mark and exit it per section 2.4. Opens after a market-wide circuit breaker
or sidecar are normal bars. A fill at the open requires the order to be in the auction; a 09:02 cancel
must be reliable. Since 2025-03 part of the opening flow may print on the ATS pre-market (verify). Event
count is small and clustered (2020-03, 2024-08, 2026): cluster errors by event, not by trade.

## 5. How I would stack and test them

Order: (1) RE + P0 diagnostics by state (no trading rule changed) -> decide H1. (2) H2 on the gated
book. (3) H3. (4) H4 last, because brakes interact with everything. (5) H5 separately, then as an
add-on using only the idle cash. Freeze at most 3 finalists before validation. My prior for the full
stack H1+H2+H3+H4 on RE passing every sealed criterion: about 0.17.
Diagnostics that matter for this lens: standard errors clustered by entry DAY (same-day trades are
one bet); expectancy per slot-session, not only per trade; share of profit from the best 5 DAYS as
well as the best 5 stocks; utilisation by state; results with short-sale-ban periods flagged
(2020-03-16..2021-05-02 all stocks, 2023-11-06..2025-03-30 all stocks; from memory, verify) as a split
only, never as a rule.

## 6. What I would NOT do (this lens)

1. Equity-curve trading as an alpha source (trade when the strategy is "hot"). For liquidity provision
   losses precede the best periods; brakes are insurance only (H4).
2. Mechanical volatility targeting (cut exposure when index volatility is high). The reversal premium
   rises with volatility, and volatility-managed portfolios do not hold up out of sample (Cederburg et
   al.). Use trend plus stress state (H1), not volatility level.
3. Index RSI or other index oscillators as gates. Redundant with DD10 and breadth, thin evidence, and
   the classic source of threshold mining.
4. Limit-up / limit-down counts as the primary regime variable. Under +-30% limits they are dominated
   by micro-caps, relistings and delisting liquidation trading, which cannot be separated without the
   missing designation flags. Breadth on a liquid set is cleaner.
5. More than three market states, or different regime definitions per size bucket. Each extra state
   halves the already small number of independent regimes in 2015-2021.
6. Averaging down, pyramiding, or re-buying a stock during its 5-session cooldown.
7. Fewer than 5 slots, more than 10% per name, or any leverage / credit / misu. One multi-day limit-down
   lock at 20% weight consumes a quarter of the drawdown budget.
8. Parking idle cash in index exposure to "keep up" with the benchmark. It hides the strategy's own
   result and there is no ETF data; cash is 0%.
9. Absolute KRW liquidity or volume thresholds across 2025 (ATS volume break). Ranks only.
10. Any rule that needs an intraday read (intraday stop, intraday breadth, "buy if the index turns up by
    10:00"). Not executable on the cron infrastructure; an intraday -5% stop may be tested only as a
    flagged variant and will look better on daily bars than it is.
11. Tuning any gate on 2020 alone, or judging by win rate without the null hit rate of section 1.2.
12. Holiday, month-end or day-of-week timing overlays: weak priors, many implicit comparisons.

## 7. Daily-bar pitfalls common to all five

- Stop and target in the same bar: stop first (lead's convention). With RE the stop is close-based, so
  the only same-bar conflict is on the final session, where the target is checked against High and the
  remainder exits at Close.
- Halts: a position halted on its time-exit day exits at the first open after resumption; mark at last
  close meanwhile; expect a gap.
- Corporate actions inside a holding period: adjust entry, target and stop by the base-price factor.
- Opening auction fills at the print have zero spread cost but the 09:02 target placement misses a
  spike in the first two minutes: run the "+1 tick and not on the first bar" variant as robustness
  (approximation: on the entry day require Close >= target OR High >= target x 1.005).
- Survivorship: breadth, universe ranks and betas must be built from the full point-in-time listing.
- Sample independence: trades cluster by day and by theme; quote t-statistics by entry day or event.

## 8. Evidence (verified only via search-result abstracts this session unless marked)

- Nagel, "Evaporating Liquidity" (RFS 2012): short-term reversal returns proxy the return to liquidity
  provision and are strongly predicted by the VIX. https://www.nber.org/papers/w17653
- Hameed, Kang, Viswanathan, "Stock Market Declines and Liquidity" (JF 2010): economically significant
  returns to supplying liquidity after large market drops.
  https://ideas.repec.org/a/bla/jfinan/v65y2010i1p257-293.html
- Daniel, Moskowitz, "Momentum Crashes" (JFE 2016): in panic states (after declines, high volatility)
  past losers rebound sharply with the market. https://www.nber.org/papers/w20439
- Da, Liu, Schaumburg: reversal is concentrated within industries / in residual returns.
  https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr513.html
- Korea: several studies report short-term reversal in the Korean market
  (https://emerald.com/insight/content/doi/10.1108/JDQS-02-2021-0005/full/html); a 1995-2005 KRX study
  finds stronger reversal in high-turnover, illiquid stocks and that contrarian profits vanish after
  effective spreads (search summary; exact URL attribution unverified, likely
  https://s-space.snu.ac.kr/handle/10371/32298).
- Kim and Park (2015): Korean individuals trade contrarian and earn only a small short-horizon excess
  return as liquidity providers. https://ideas.repec.org/a/mes/emfitr/v51y2015is5ps1-s20.html
- KAIST thesis (2021): intraday reversal on KOSPI is larger in low-volume, illiquid, small names.
  https://koasas.kaist.ac.kr/handle/10203/294938
- KRX daily price limit +-30% since 2015-06-15.
  https://global.krx.co.kr/contents/GLB/06/0602/0602010201/GLB0602010201T5.jsp
- Volatility-managed portfolios fail out of sample: Cederburg, O'Doherty, Wang, Yan.
  https://www.lehigh.edu/~xuy219/research/COWY.pdf
- Forced liquidation is executed at market at the open after sharp falls; margin balances at records in
  2026 (news, not research). https://www.fnnews.com/news/202606241110084134 and
  https://www.newsis.com/view/NISX20260804_0003735544
- After 8 KOSPI circuit-breaker days the index averaged +4.5% over 5 sessions (brokerage statistic
  quoted in news, n = 8, unverified). https://view.asiae.co.kr/en/article/2026060910232537938
- Securities transaction tax 0.20% effective on both markets from 2026-01-01.
  https://www.taxtimes.co.kr/news/article.html?no=272624
- From memory, NOT re-verified this session: Kaminski and Lo, "When do stop-loss rules stop losses?";
  Blitz et al., "Short-term residual reversal"; D+2 opening-auction timing of credit forced sales;
  historical tax schedule; short-sale-ban dates; Nextrade launch 2025-03 and its volume share.
- Benchmark arithmetic in section 0 uses end-2024-06 index levels from memory (KOSPI ~2,798, KOSDAQ ~840)
  and the current levels given in the brief; the lead's own series overrides it.
- Speculation (no source): the stagger rule, the 0.5 residual-correlation threshold, the 15% breadth
  washout level, every numeric expectation in section 4.
