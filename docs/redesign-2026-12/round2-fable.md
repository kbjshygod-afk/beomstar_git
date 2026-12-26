# Round 2 proposal - Fable (blind, 2026-12-16)

Recorded verbatim from the designer's reply. Written without seeing the other proposals, round 1 or the log. Nothing here has been backtested. The designer read brief.md, the addendum, trading/SPEC.md, the retrospective and the tool/engine headers, and did not open round1-*.md, log.md or tools/redesign_study.py.

## 1. Diagnosis

1. **The entry buys the reversal point.** A 20-bar high on 1.4x volume, bought at the next open, is the day of peak attention plus the overnight gap. Korean stops hit after a median 4-7 bars and 30 of 39 exits were full stops. The edge was always thin: PF 1.20, 26% wins, profit from about 9% of trades, and KOSPI half 2 at -8.6%. After ~25 tests on one decade that cannot be told from zero.
2. **Trades are one bet, not many.** 28 of 39 entries came in October. One win in 42 at p=0.26 is about a 1-in-20,000 event if trades were independent, so they are not. Per-trade 0.75% risk with no portfolio limit gave 75% exposure and -41% drawdown.
3. **Event-triggered signals put exposure where breakouts are densest, at tops.** The 200-day regime is late and KOSDAQ v1 has none. Filters on the same trigger (10 rejected) and exits (10 rejected) cannot fix a selection problem.

## 2. Design: weekly rank rotation ("KR-ROT")

**Universe** (rebuilt each rebalance from that day's KRX all-stock file, KOSPI and KOSDAQ pooled):
- Common shares only (code ends in 0; no SPAC or REIT names).
- At least 240 bars in the last 252, and no zero-volume day in the last 60.
- Close at least KRW 1,000, market cap at least KRW 200bn, 60-day median value traded at least KRW 5bn.
- Not pinned: 20-day (highest high / lowest low - 1) of at least 4%. This removes cash-deal names such as TECH.

**Signal** (at the close of the week's last session, on bars adjusted with the KRX reference price):
- M = mean of the percentile ranks of close[t-21]/close[t-252] and close[t-21]/close[t-126].
- Eligible if close > own 200-day MA and 60-day daily-return volatility is not in the universe's top 20%.
- Rank eligible names by M.

**Entry** (next session's open auction):
- Buy the top-ranked names not held, up to 20 positions and at most 5 new per week.
- Skip if the open is 8% or more above the signal close.
- A pending order lives one session. No bar or zero volume that day cancels it.

**Exit:**
- Weekly, sell at the next open if the rank falls out of the top 60, the close is below the 200-day MA, or the name leaves the universe.
- Daily hard stop at entry - 3 x ATR(20), clamped to 8-20%, filled at min(open, stop). The KIS monitor stays in use.
- No re-entry for 20 sessions after a stop.
- A locked limit-down bar (high = low, down 29% or more) gives no fill; the order carries to the next session.
- No profit target.

**Sizing:** weight = min(5%, 0.75% / stop%) x E, whole shares, no leverage.

**Portfolio limits:**
- Exposure scalar E comes from universe breadth, B200 and B50 (share of names above their own 200-day and 50-day MA). E = 1 if both are at least 50%, 0.5 if one is, 0 if neither.
- E scales new buys only. Existing positions leave by their own exits.
- Total open risk, sum of (price - stop) x quantity, is capped at 10% of equity.
- Equity 12% below its 252-day high halves new sizes. At 20% below, sell everything and halt 20 sessions, resuming only when E is at least 0.5.

**Corporate actions:**
- A halted position (bar missing or zero volume) is marked at the last close, keeps its slot and risk, and is sold at the first traded open.
- A symbol absent from the file for 10 sessions is closed at the last close. The backtest stress books non-merger disappearances at -100%.
- Splits and rights adjust prices, entries and stops by the reference-price factor.

**Costs:** 0.30% per side, stress 0.50%.

**Implementation:** a new preset plus a rank mode. `portfolio.prepare_frames` already computes cross-sectional percentiles and breadth; `sizing.py` and `signal_override` are unchanged.

## 3. Hypotheses (ranked; parameters as above, each run once)

- **H1 (structural): rank rotation replaces breakout triggers.**
  - Mechanism: slow diffusion of information. The skipped month sidesteps Korea's short-term reversal, which the breakout buys into. Fixed slots remove signal clustering.
  - Falsified if CAGR is at or below the equal-weight eligible-universe benchmark (same costs) in either half, or at or below the 95th percentile of 200 random-pick portfolios run under the same exits and E.
- **H2: excluding the top-quintile volatility names.**
  - Mechanism: retail lottery demand overprices high-volatility names. This is structural in a retail-dominated market.
  - Falsified if the paired difference against no exclusion is inside path noise, or negative in either half.
- **H3: the graded breadth scalar E.**
  - Mechanism: momentum loses in broad declines and in the rebounds after them. Two speeds and three levels avoid the 40-versus-50 cliff.
  - Falsified if max drawdown falls by less than a quarter against E fixed at 1, or CAGR drops more than 2pp, in either half.
- **H4 (alternative family, a sleeve only if it passes): pullback in an uptrend.**
  - Rule: names in the top 30% by M with close > 200-day MA and a 5-day return of -8% or worse. Buy the next open; sell the open after the first close above the 5-day MA, or after 10 bars.
  - Mechanism: paid liquidity provision into retail selling.
  - Falsified if PF is below 1.3 or wins below 55% in either half at 0.30%, or PF is below 1.1 at 0.50%.
- **H5: the 3-ATR stop.**
  - Mechanism: a fixed 7-10% stop sits inside the noise of a 4-5% daily-range stock.
  - Falsified if it costs more than 1.5pp CAGR against no stop without cutting max drawdown. If so, keep only a 20% disaster stop.

## 4. Validation

- **Split:** warm-up 2014; half A 2015-01 to 2020-12; half B 2021-01 to 2026-09-25. The period 2026-09-29 to 12-08 is reported separately and never counted.
- **Registration:** rules, parameters and criteria are committed before the first run. One run per hypothesis, no re-tuning. A failed hypothesis is dropped, not repaired.
- **Multiple-testing guard:** 30 trials (25 old, 5 new).
  - Net annualized Sharpe over the full period of at least 0.85, roughly the expected best of 30 null trials over 10 years.
  - Paired comparisons use `tools/path_noise.py` with 200 repetitions. The 1st percentile of the difference must be above 0 in both perturbations (0.05 / 5).
- **Pass, all required:**
  - CAGR above both the equal-weight universe benchmark and the index in each half.
  - Max drawdown no worse than -25%.
  - Beats the 95th percentile of the random-pick portfolios.
  - Still above the benchmark at 0.50% per side.
  - Positive in the -100% delisting stress.
  - Plateau check, read-only and never used to select: positions 15/25, exit rank 40/80, volatility cut 15/25%, breadth 45/55 all keep positive excess and at least 60% of base CAGR.
- **Before real money:**
  - Backtest pass, plus at least 26 weekly rebalances of paper trading that include one change of E.
  - Paper return above the 5th percentile of same-length backtest windows.
  - Daily recompute audit clean, with no stuck pending orders.
  - Then a quarter of the intended capital for the first three months.
  - The paper yardstick is return against the equal-weight benchmark, not win rate.
- **If H1 fails:** no real money. Paper-trade the benchmark with E, if H3 passes, while a new family is designed.

## 5. What I would not do

- Add more filters or exits to the breakout trigger. Twenty rejections say the trigger is the problem.
- Tune anything on September to December 2026, or pick thresholds from grids.
- Count US or crypto results as evidence (survivorship bias, 30 coins).
- Use inverse ETFs, leverage or intraday rules. None can be tested on the data we have.
- Add profit targets. They were already rejected and they cut the tail that pays.
- Judge by win rate over weeks.
- Allow discretionary overrides, or go live on a backtest alone.

**Caveat:** published work on Korea has historically found weak 12-1 momentum. H1 may fail, and the random-pick test exists to show that plainly.
