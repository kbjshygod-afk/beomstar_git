# 외부 모델 교차검증 2단계: Claude 설계안 비판 (붙여넣기용)

**사용법:** 1단계 답을 받은 **같은 대화**에 아래 가로줄 다음부터 끝까지 붙여넣으세요.

---

Below are two redesign proposals written independently by two Claude models (Sonnet and Fable) from the same brief you received. They did not see each other's work or yours. Your job is to cross-check them adversarially. **Answer in Korean, under about 1,200 words.**

1. For each proposal: the 3 most serious flaws. Check especially for look-ahead or survivorship bias, rules that cannot be implemented on daily bars or in a Korean retail account, hidden degrees of freedom, cost and liquidity realism (KOSDAQ small caps, sell tax 0.20%), and claims about published evidence that may be wrong.
2. Score each proposal and your own step-1 design from 0 to 10 on: (a) robustness of the mechanism out of sample, (b) implementability, (c) overfitting risk (10 = lowest risk), (d) drawdown control, (e) quality of the validation design. Give a total for each.
3. Where all three designs (A, B and yours) agree, say whether that agreement is evidence or shared bias.
4. The final pre-registered set: pick at most 5 hypotheses from all three designs (rewrite them if needed), each with its fixed rule, fixed parameters and falsification criterion, and the single pass/fail rule for going to paper trading.
5. Would you change your own step-1 design after reading these? What and why.

## Proposal A (Claude Sonnet)

### 1. Diagnosis
(a) The entry is a low-hit-rate bet on a rare event, taken at the worst moment. Breakout plus 8/8 template plus 1.4x volume fires in clusters at market tops (28 of 39 paper entries in October). A 7-10% stop on daily-volatile Korean small caps gets hit in 4-7 bars. Win rate 26%, PF 1.2 is a thin positive expectancy that is wiped out by regime, costs (0.25%/side is about 0.5% round trip, roughly 1/15 of a 7% stop) and clustering. The only benefit is the trend-following tail, and the data show it is regime-dependent (KOSPI half 2 -8.6%).

(b) Exposure is controlled only through a binary index filter, which is late (200-day MA) and has no portfolio-level limits. Total open risk, position count and drawdown are unconstrained, so correlated stops all hit together. KOSDAQ v2's gain being only in half 2 shows the filter is not robustly informative.

(c) Evidence is thin: about 25 hypotheses on one decade, a 4/10 edge score, and a universe (index top-N) that is small and concentrated. Selection by breakout adds a timing condition that has not been shown to add value over simply holding the strongest trend stocks.

### 2. Design (Korean stocks only for real money; KOSDAQ plus KOSPI combined, one portfolio)
- **Universe** (point in time, from KRX all-stock file, rebuilt monthly on the last trading day, used from next day): KOSPI+KOSDAQ common stocks with 60-day median traded value >= 1.0bn KRW (KOSDAQ) / 3.0bn KRW (KOSPI), listed >= 250 trading days, market cap >= 100bn KRW, not flagged halted in the last 20 bars (zero-volume or zero-range bars > 3 in 20 bars -> excluded). This is the whole liquid market, not index top-N.
- **Signal** (computed at the close, orders at the next open, once a month on the rebalance day plus weekly replacement of exits): rank by 12-1 momentum (return from t-252 to t-21), divided by 126-day daily-return volatility (risk-adjusted momentum). Candidate must also have close > 200-day MA and close within 20% of its 252-day high. Pick top 15 by rank. No breakout or volume gate.
- **Entry:** buy at the next open on the rebalance day, equal risk weighting: weight_i = (0.5% equity risk / (2.5 x ATR20/close)), capped at 8% of equity per name and at 10% of the stock's 20-day median traded value.
- **Exit** (no profit target): (i) disaster stop at 2.5 x ATR20 below entry, floored at 12% and capped at 20%, filled at min(open, stop); (ii) at each monthly rebalance sell any holding whose rank falls below 40 or whose close < 150-day MA. Holding is otherwise untouched, so turnover is about 25-30%/month and costs are bounded. No 50-day MA exit (it produced the 4-7 bar churn).
- **Portfolio-level limits:** (1) exposure scale E = clip(breadth/0.6, 0, 1), where breadth = share of liquid-universe stocks above their 100-day MA, measured on the rebalance day and applied to gross target (new positions scaled; existing ones are not force-sold between rebalances except by stops). (2) Max 15 positions, max total open risk (sum of position-to-stop distance x weight) 8% of equity. (3) Max 35% gross in one sector-proxy: no more than 5 names from the same 2-digit KRX industry. (4) Drawdown halt: if equity falls 15% from its high-water mark, go to cash for the next rebalance and re-enter only when the index is above its 100-day MA; the rule is applied mechanically, not discretionary. (5) Cash earns 0.
- **Corporate actions:** the universe is evaluated on traded bars only. Pending entry expires after 3 sessions or if the symbol has no bar on the next session (cancel, record CANCELLED_NO_BAR). Any signal symbol with a daily range of exactly zero for 5 consecutive bars, or one of the last 10 bars being at a price within 0.5% of its 20-bar median while volume < 5% of normal, is classed "pinned" and excluded (deal-price pinning). Held position that stops trading (halt > 3 sessions) is carried at last close, excluded from sizing, and flagged for manual handling; delisting with no bars -> mark at last close less 100% haircut on KOSDAQ delist-for-cause (KRX file shows reason) and last close for cash-merger. Split/rights adjustments: use KRX adjusted close for signals; stops use the unadjusted price series adjusted by the factor on ex-date (any ratio change > 40% in one bar with unchanged market cap is a split and the stop and entry are rescaled).

### 3. Hypotheses (ranked)
- **H1 (structural):** risk-adjusted 12-1 momentum rotation on the broad liquid KRX universe beats the current breakout system. Rule as above. Mechanism: cross-sectional momentum is a documented, persistent anomaly (Jegadeesh-Titman, also in Korea) that does not depend on a timing event; a wide universe raises breadth of opportunity; monthly turnover limits costs. Fixed: lookback 252/21, vol window 126, top 15, exit rank 40. Falsified if net CAGR (0.25%/side) < 8% or max DD worse than -35% in the final validation block, or if beating KOSDAQ v1 by under 3pp CAGR in both halves.
- **H2:** breadth scaling (E) reduces drawdown without cutting return. Rule: breadth100 / 0.6 clipped. Mechanism: breadth deteriorates before indices break in distribution tops, and a continuous scale avoids a threshold knife-edge (v2's threshold 40 vs 50 was not robust). Falsified if max DD improvement < 5pp in either half versus E=1, or CAGR loss > 2pp.
- **H3:** the volatility-scaled risk sizing and 20% ATR disaster stop beats a 7-10% fixed stop. Mechanism: stops proportional to stock volatility rarely trigger on noise; 30 of 39 full-stop losses came after 4-7 bars. Falsified if the stop-hit share in the first 10 bars is not below 35%, or PF does not rise.
- **H4:** drawdown halt cuts tail loss. Falsified if it triggers in fewer than 2 episodes in the sample or lowers final equity > 10% relative.
- **H5 (alternative):** add the existing breakout as an entry filter on the momentum list (timing). Expect no gain; included as a control. Falsified (i.e. breakout adds nothing) if net CAGR gain < 1pp.

### 4. Validation
Split: design/tuning none (all parameters fixed above). Blocks: 2016-2019, 2020-2022, 2023-2026-09 evaluated separately; 2026-09-29..12-08 reported as seen. Pre-register criteria in the repo before the run: each hypothesis tested once with the above values; Holm correction across H1-H5 at alpha 0.1 on paired block-bootstrap (block 21 days, 5,000 draws) of daily return difference versus the baseline; also discount for the ~25 earlier tests by requiring the effect in all 3 blocks (not just pooled). Path noise: run 20 variants shifting the rebalance day by 0-20 days (monthly offset); the median result must pass, 80% of offsets must show positive net excess. Cost sensitivity: 0.25%, 0.5%, 0.75%/side; pass requires CAGR > 0 at 0.5%. Add a one-day execution lag (open+1) and 1-sector random universe drop (10% of names removed) as robustness. Real-money pass: all of the above plus 3 months of paper trading with live open-auction fills and a measured slippage no worse than 0.15%/side, no engine defects, max open risk limit never breached, and approval at the 12-29-type verdict after the full period; start with 25% of the intended capital.

### 5. What I would not do
- No further tuning of the breakout/template or exit variants: 25 tests used up the sample.
- No profit targets or tight stops (brief evidence shows no gain) and no 20-day MA exits (failed half 1).
- No US/crypto real money: survivorship bias and no Korean access.
- No shorts, leverage or inverse ETFs: no data and no account access; inverse ETF hedging is untestable now.
- No parameter search on the momentum design: the values are fixed; any change forces a fresh holdout.
- No reliance on the Oct-Dec 2026 bear market as evidence either way.

## Proposal B (Claude Fable)

### 1. Diagnosis

1. **The entry buys the reversal point.** A 20-bar high on 1.4x volume, bought at the next open, is the day of peak attention plus the overnight gap. Korean stops hit after a median 4-7 bars and 30 of 39 exits were full stops. The edge was always thin: PF 1.20, 26% wins, profit from about 9% of trades, and KOSPI half 2 at -8.6%. After ~25 tests on one decade that cannot be told from zero.
2. **Trades are one bet, not many.** 28 of 39 entries came in October. One win in 42 at p=0.26 is about a 1-in-20,000 event if trades were independent, so they are not. Per-trade 0.75% risk with no portfolio limit gave 75% exposure and -41% drawdown.
3. **Event-triggered signals put exposure where breakouts are densest, at tops.** The 200-day regime is late and KOSDAQ v1 has none. Filters on the same trigger (10 rejected) and exits (10 rejected) cannot fix a selection problem.

### 2. Design: weekly rank rotation ("KR-ROT")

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

### 3. Hypotheses (ranked; parameters as above, each run once)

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

### 4. Validation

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

### 5. What I would not do

- Add more filters or exits to the breakout trigger. Twenty rejections say the trigger is the problem.
- Tune anything on September to December 2026, or pick thresholds from grids.
- Count US or crypto results as evidence (survivorship bias, 30 coins).
- Use inverse ETFs, leverage or intraday rules. None can be tested on the data we have.
- Add profit targets. They were already rejected and they cut the tail that pays.
- Judge by win rate over weeks.
- Allow discretionary overrides, or go live on a backtest alone.

**Caveat:** published work on Korea has historically found weak 12-1 momentum. H1 may fail, and the random-pick test exists to show that plainly.
