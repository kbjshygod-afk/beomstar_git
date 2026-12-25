# Round 1 - Claude (written before reading the other two answers, 2026-12-09)

## 1. Diagnosis
1. **The losses are failed breakouts, and the rules wait too long to admit a failure.** 30 of 39 paper
   exits were full stops after a median 4-7 bars in Korea. A breakout that falls back below its pivot
   within days has already failed; holding it to -10% turns a small, quick loss into the maximum loss.
   The November exit study changed profit-taking and trailing lines, never this "failure" exit.
2. **The market filter is binary and slow.** The 200-day MA turns off weeks after a top; breadth >= 50%
   helped but its threshold is fragile (40 vs 50 flips). Exposure is either full (0.75% risk per
   trade) or zero, with nothing in between.
3. **The market gives a direct signal we ignore: whether breakouts are working right now.** When most
   recent breakouts across the universe fail, momentum is off regardless of where the index sits.

## 2. Hypotheses (ranked)
**H1 Failed-breakout exit.** If, within the first 5 bars after entry, the close is below the pivot
(the prior-20-bar high that was broken), sell at the next open. Other exits unchanged.
Mechanism: Minervini/O'Neil - a valid breakout should not return into the base; returning signals
supply above. Caps the typical loss near the pivot gap (~2-5%) instead of the full stop.
Parameters: window 5 bars (fixed). Falsified if PF or CAGR is not better in both 5-year halves on
KOSDAQ, or if win rate falls and average loss does not shrink (it would then just add whipsaw).

**H2 Breakout follow-through regime (market feedback).** Over the last 20 trading days, take every
pivot-breakout signal in the universe (whether or not we traded it). A breakout "works" if its close
5 bars later is above its pivot. New entries only while the share that works is >= its own expanding
median (computed only from earlier data). Mechanism: measures directly whether momentum is paying;
reacts within weeks, needs no index MA. Parameters: 20, 5, expanding median (fixed). Falsified if it
does not beat v1 in both halves or if it is worse than the breadth regime on CAGR and DD.

**H3 Graded exposure.** Risk per trade = 0.75% x f, f = 1 when breadth >= 50%, 0.5 when 35-50%,
0 below 35%. Mechanism: diversify the regime decision instead of a cliff at one threshold; addresses
the 40-vs-50 fragility. Parameters: 35/50 and 0.5 (fixed). Falsified if not better than binary
breadth-50 on PF and DD, or worse in either half.

**H4 Faster trend gate (index > 50-day MA) on top of breadth.** Mechanism: 50-day turns weeks before
200-day. Parameters: 50 (fixed). Falsified if exposure drops by more than CAGR improves (CAGR down)
or in either half.

**H5 Structural: pullback entry instead of breakout.** Same trend template and RS; buy at the next
open after a close that touches the 20-day MA while the 50-day MA is rising and the close is back
above the 20-day MA; stop at the lower of the 20-day low and 8%. Mechanism: lower-risk entry point
inside an established trend; failed breakouts are the main loss source. Parameters: 20, 8% (fixed).
Falsified if PF < v1 PF or DD worse.

## 3. Validation
- Point-in-time universe with delisted names, 2016-09-26 to 2026-09-28, then the unseen
  2026-09-29 to 2026-12-08 bear as a sanity check (too short to decide anything alone).
- Decision market KOSDAQ; must not hurt KOSPI by more than 3pp of excess.
- Pass only if better than the v1 AND v2 baselines in BOTH 5-year halves, PF up, DD not worse,
  and in >= 80% of the 40 paired path-noise runs. With ~25 hypotheses tried on these 10 years, a
  single full-period improvement is not evidence.
- Combine at most two passing hypotheses, and only if each passed alone.

## 4. What I would not do
- Profit targets or partial sales (tested, they cut the winners that pay for everything).
- Tune thresholds after seeing results (the 40/50 breadth lesson).
- Leverage, shorting, inverse ETFs: not in the data and not in the owner's account rules.
- New filters built from one or two paper trades.
