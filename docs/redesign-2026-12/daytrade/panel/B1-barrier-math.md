# B1 - Barrier math for a fixed +3..5% target: breakeven, null model, required edge, sizing

Role: quantitative analyst for the exit structure. No market data was used: everything here is probability theory and Monte Carlo. Nothing in this file is evidence that any entry signal works; it states what a signal must deliver for each exit structure to be profitable, and what a backtest should check.

Files (all under `/tmp/claude-0/s/780343440421/scratchpad/redesign3/design/barrier/`):
`barrier_mc.py` (path simulator and scoring), `stop_value.py` (stop experiment), `sizing_mc.py` (equity curves), `analyze.py`, `make_tables.py`, `barrier_results_all.csv` (48,300 rows: every model x vol x drift x T x S x N x scoring mode), `tables.md` (full pivot tables for 2/3/4% vol and the complete required-edge tables), `breakeven_rows.json`.

## 0. Bottom line

1. **The exit structure cannot create an edge.** With zero drift the gross expectancy of every one of the 105 (T, S, N) combinations is zero, for normal, fat-tailed and gapping paths alike (Monte Carlo: within +-0.03% per trade, table 3.1). After costs every structure loses exactly the round-trip cost per trade. Target, stop and time limit only decide (a) the shape of the outcome distribution and (b) how much of an existing edge is captured per unit of cost.
2. **Breakeven identity.** Breakeven win rate = (L + c) / (W + L), with W the average win, L the average loss on non-target exits, c the round-trip cost. The uplift needed over the no-edge win rate is about c / (W + L): **about 2.5 to 5 percentage points at c = 0.40%** for the executable structures. That is small compared with how far the no-edge win rate moves with volatility (+4% within 3 sessions: 16.5% of trades at 2% daily vol, 32.5% at 3%, 44.3% at 4%, 52.8% at 5%). A raw win rate therefore says nothing; it must be compared with a volatility-matched placebo.
3. **Required edge in checkable units (c = 0.40%, daily vol 3-5%).** The mean *uncapped* return of the signal from the entry open to the close of day N must be at least about **0.42-0.62% for N = 2, 0.47-0.80% for N = 3, 0.56-1.21% for N = 5** (close-based -5% stop; the low end is a +5% target at 3% vol, the high end a +3% target at 5% vol; +4% at 4% vol needs 0.49 / 0.57 / 0.76%). Equivalent statements: a constant drift of 0.27-0.40%/day (N = 2), 0.18-0.31 (N = 3), 0.12-0.27 (N = 5); or a bounce of at least 0.40-0.50% inside the first session; or 0.42-0.64% over the first two sessions. At c = 0.60% multiply by 1.5, at c = 0.25% by 0.62.
4. **Same-day exit (N = 1) is structurally mismatched** below about 5% daily vol: the +4% target is reached in only 2% / 7% / 13% of trades at 2 / 3 / 4% vol, so it is an open-to-close bet that needs +0.40-0.49% average intraday drift and pays the full cost every day (about 98% of the slot's capital per year at 0.40%).
5. **Tight intraday stops (2-3%) are the worst region.** They need tick monitoring the infrastructure does not have, are stopped by noise in 41-66% of trades at 3-4% vol, raise the required drift per day by 1.5-2x (more at 5% vol), and are the only place where the conservative daily-bar convention is materially biased (-0.05 to -0.28% per trade at 4-6% vol, section 3.5).
6. **A stop decided on the daily close and sold at the next open is scored exactly by daily bars** (no intraday ordering ambiguity), so the backtest equals the executable rule. Its price: a nominal -5% close stop realises about -7.0 / -7.5 / -8.0% on stopped trades at 3 / 4 / 5% vol.
7. **Whether a stop helps depends on the edge mechanism** (section 4.4). Homogeneous edge or true mean reversion: every stop lowers expectancy, the tight ones by half or more. Mixed population (most trades bounce, a minority keeps falling): a moderate close stop (-5 to -7%) or simply a short time limit helps a little; a fixed target with no stop and a long time limit collapses to zero because winners are sold and losers are kept.
8. **Most plausible region**: stocks with 3.5-5% daily close-to-close vol (ATR about 4.5-6.5%), target +4 to +5%, time exit at the close of session 3 to 5, close-based stop -5 to -7% (or none with N <= 3), cost held at or below 0.40%. A +3% target is viable only with N = 2-3 and low cost, because cost is 13-20% of the gross target.
9. **Sizing.** With 100% gross exposure even a solid edge (+0.4% net per trade) breaches -25% drawdown in 19-65% of 2.5-year paths when losses cluster. Gross exposure of about 50% in 10 slots (5% per trade) brings that to about 2% (13% if the edge is thin); 30% gross (10 x 3%) to about 0-2%. With no edge, turnover alone costs 12% of equity per year at 30% gross and 40% at 100% gross.

## 1. Setup and conventions

- Trade: buy at the open of day 1 (market-on-open). Resting limit sell at entry x (1 + T). Time exit at the close of day N (day 1 = entry day). Returns are arithmetic, on the entry price, before costs unless stated. Costs c = 0.25 / 0.40 / 0.60% round trip are subtracted per trade (0.23% is tax plus two commissions, so 0.25% means almost no slippage, 0.40% about 0.085% per side, 0.60% about 0.185% per side).
- Target fill: at T when touched intraday; at the open when the open is above the target (day 2 onwards). This gap-through bonus is real in the opening auction and is material: the average win on a +4% target is 4.3-4.5% at 3-5% vol (section 3.3).
- Three stop mechanics, all scored on the same simulated paths:
  - **CLOSE (executable)**: if the daily close is at or below entry x (1 - S), sell at the next open. Not applied on day N (the position is closed at that close anyway). For N = 1 the stop is irrelevant.
  - **INTRA (flagged variant, needs tick monitoring)**: stop order at entry x (1 - S), filled at the stop level, or at the open when the open gaps through it. No stop slippage is charged, which flatters this variant.
  - **DAILY**: the INTRA strategy scored from daily O/H/L/C with the lead's conservative convention (gap through stop or target at the open first, then stop before target when both are inside the day's range). **DOPT** is the optimistic twin (target first), used only to bracket.
- Path model: each day has one overnight jump plus 78 five-minute steps; inside each step the running high and low are drawn from the exact Brownian-bridge law, so highs and lows are those of a continuously monitored path (no discretisation bias). Log drift is -variance/2, so the price is an exact martingale when drift is zero. 400,000 paths of 10 days per model and volatility; standard error of the mean return per trade 0.008-0.017%.
- Models: **A** normal, all variance intraday. **B** Student-t daily returns with 3 or 4 degrees of freedom (a random variance multiplier per day, scaled to the same total variance). **C** normal with 45% of the daily variance in the overnight gap. **D** t(4) plus 45% overnight variance: the reference model for all tables unless stated. Volatility always means close-to-close daily standard deviation. In model D the average true range is about 1.23 x that volatility and the average high-low range about 1.05 x (so 4% vol corresponds to an ATR of roughly 5%); in model A the ratio is 1.6. Real KOSPI/KOSDAQ ratios should be measured from data.
- Limits of the model: no intraday jumps (paths are continuous inside a session), no +-30% price limits, no halts, symmetric returns, no volatility clustering across days, fills at the simulated open without auction impact. Most of these make real tails worse than shown, not better.

## 2. Analytic results

### 2.1 Breakeven win rate

Per trade, with win probability p: E = p x W - (1 - p) x L - c. Breakeven: **p_be = (L + c) / (W + L)**.

Table 2.1: breakeven win rate (%) for a win of exactly T, as a function of the average loss on non-target exits.

| avg loss on non-target exits (L) | T=3%: c=0.25 / 0.40 / 0.60 | T=4%: c=0.25 / 0.40 / 0.60 | T=5%: c=0.25 / 0.40 / 0.60 |
|---|---|---|---|
| 0.5% | 21.4 / 25.7 / 31.4 | 16.7 / 20.0 / 24.4 | 13.6 / 16.4 / 20.0 |
| 1.0% | 31.2 / 35.0 / 40.0 | 25.0 / 28.0 / 32.0 | 20.8 / 23.3 / 26.7 |
| 1.5% | 38.9 / 42.2 / 46.7 | 31.8 / 34.5 / 38.2 | 26.9 / 29.2 / 32.3 |
| 2.0% | 45.0 / 48.0 / 52.0 | 37.5 / 40.0 / 43.3 | 32.1 / 34.3 / 37.1 |
| 3.0% | 54.2 / 56.7 / 60.0 | 46.4 / 48.6 / 51.4 | 40.6 / 42.5 / 45.0 |
| 4.0% | 60.7 / 62.9 / 65.7 | 53.1 / 55.0 / 57.5 | 47.2 / 48.9 / 51.1 |
| 5.0% | 65.6 / 67.5 / 70.0 | 58.3 / 60.0 / 62.2 | 52.5 / 54.0 / 56.0 |
| 6.0% | 69.4 / 71.1 / 73.3 | 62.5 / 64.0 / 66.0 | 56.8 / 58.2 / 60.0 |
| 7.0% | 72.5 / 74.0 / 76.0 | 65.9 / 67.3 / 69.1 | 60.4 / 61.7 / 63.3 |
| 8.0% | 75.0 / 76.4 / 78.2 | 68.8 / 70.0 / 71.7 | 63.5 / 64.6 / 66.2 |
| 10.0% | 78.8 / 80.0 / 81.5 | 73.2 / 74.3 / 75.7 | 68.3 / 69.3 / 70.7 |

Reading: with a +3% target and an average losing exit of -6% (a close-based -5% stop after gaps), the system needs 71% winners at 0.40% cost; with +5% and -3% it needs 42.5%.

### 2.2 Pure target/stop race (no time limit, no gaps)

For a driftless martingale the win probability is p0 = S / (T + S) and breakeven is (S + c) / (T + S); the gap is c / (T + S).

Table 2.2: no-edge win rate and breakeven win rates (%).

| stop S | T=3%: null / be 0.25 / 0.40 / 0.60 | T=4%: null / be 0.25 / 0.40 / 0.60 | T=5%: null / be 0.25 / 0.40 / 0.60 |
|---|---|---|---|
| -2% | 40.0 / 45.0 / 48.0 / 52.0 | 33.3 / 37.5 / 40.0 / 43.3 | 28.6 / 32.1 / 34.3 / 37.1 |
| -3% | 50.0 / 54.2 / 56.7 / 60.0 | 42.9 / 46.4 / 48.6 / 51.4 | 37.5 / 40.6 / 42.5 / 45.0 |
| -4% | 57.1 / 60.7 / 62.9 / 65.7 | 50.0 / 53.1 / 55.0 / 57.5 | 44.4 / 47.2 / 48.9 / 51.1 |
| -5% | 62.5 / 65.6 / 67.5 / 70.0 | 55.6 / 58.3 / 60.0 / 62.2 | 50.0 / 52.5 / 54.0 / 56.0 |
| -7% | 70.0 / 72.5 / 74.0 / 76.0 | 63.6 / 65.9 / 67.3 / 69.1 | 58.3 / 60.4 / 61.7 / 63.3 |
| -10% | 76.9 / 78.8 / 80.0 / 81.5 | 71.4 / 73.2 / 74.3 / 75.7 | 66.7 / 68.3 / 69.3 / 70.7 |

"Reward to risk above one" does not help: T = 5, S = 3 simply wins 37.5% of the time with zero expectancy.

### 2.3 Three identities used below

1. **Optional stopping**: with zero drift, E[gross return] = 0 for any T, S, N and any stop mechanic that fills at fair prices. So p0 x W = (1 - p0) x L in every no-edge table, and net expectancy = -c.
2. **Edge capture**: with a constant drift of mu per day, E[gross return] is approximately mu x E[holding time]. Breakeven drift = c / E[holding time]. Every rule that shortens the holding time (near target, tight stop, small N) raises the drift needed per day.
3. **No-stop touch probability** (continuous path, total variance v up to the horizon, b = ln(1 + T)): P = 1 - Phi((b + v/2) / sqrt(v)) + exp(-b) x Phi((-b + v/2) / sqrt(v)), roughly 2 x (1 - Phi(T / (vol x sqrt(time)))). The simulator reproduces it (4% target, 3% vol, model A, 400,000 paths: 18.76 / 44.18 / 66.52% simulated against 18.74 / 44.16 / 66.59% analytic for N = 1 / 3 / 10).

## 3. No-edge (null) outcomes by Monte Carlo

### 3.1 Sanity check: gross expectancy is zero everywhere on the true path

Table 3.1: mean gross return per trade (%) across all 105 (T, S, N) combinations, zero drift. "True path" and "close-stop" should be zero up to sampling error; the two daily-bar columns show the scoring bias of the intraday-stop variant.

| model | vol | true path, intraday stop: mean [min..max] | close-stop: mean [min..max] | conservative daily-bar scoring: mean [worst] | optimistic daily-bar scoring: mean [best] | max s.e. |
|---|---|---|---|---|---|---|
| A_norm | 2% | -0.003 [-0.010..+0.004] | -0.003 [-0.009..+0.004] | -0.003 [-0.010] | -0.002 [+0.006] | 0.009 |
| A_norm | 3% | +0.000 [-0.013..+0.006] | -0.000 [-0.013..+0.005] | -0.007 [-0.065] | +0.013 [+0.121] | 0.011 |
| A_norm | 4% | +0.002 [-0.006..+0.017] | +0.002 [-0.007..+0.017] | -0.043 [-0.240] | +0.068 [+0.410] | 0.013 |
| B_t3 | 2% | -0.005 [-0.018..+0.000] | -0.006 [-0.019..-0.001] | -0.038 [-0.100] | +0.027 [+0.116] | 0.008 |
| B_t3 | 3% | +0.000 [-0.006..+0.008] | +0.000 [-0.007..+0.007] | -0.082 [-0.186] | +0.078 [+0.219] | 0.011 |
| B_t3 | 4% | +0.001 [-0.008..+0.012] | +0.000 [-0.009..+0.012] | -0.150 [-0.288] | +0.139 [+0.348] | 0.013 |
| B_t4 | 2% | +0.000 [-0.007..+0.008] | +0.002 [-0.002..+0.008] | -0.019 [-0.071] | +0.020 [+0.087] | 0.008 |
| B_t4 | 3% | +0.010 [+0.002..+0.022] | +0.013 [+0.004..+0.022] | -0.051 [-0.147] | +0.072 [+0.218] | 0.011 |
| B_t4 | 4% | +0.005 [-0.002..+0.020] | +0.006 [+0.001..+0.020] | -0.127 [-0.271] | +0.135 [+0.381] | 0.013 |
| C_gap | 2% | -0.002 [-0.010..+0.004] | -0.002 [-0.010..+0.005] | -0.002 [-0.010] | -0.002 [+0.004] | 0.009 |
| C_gap | 3% | -0.001 [-0.007..+0.013] | +0.000 [-0.007..+0.009] | -0.001 [-0.013] | +0.000 [+0.013] | 0.011 |
| C_gap | 4% | -0.003 [-0.012..+0.008] | -0.005 [-0.013..+0.008] | -0.009 [-0.056] | +0.007 [+0.101] | 0.014 |
| D_t4gap | 2% | -0.006 [-0.012..-0.000] | -0.005 [-0.011..-0.000] | -0.011 [-0.027] | -0.000 [+0.018] | 0.008 |
| D_t4gap | 3% | -0.001 [-0.021..+0.005] | -0.003 [-0.021..+0.005] | -0.019 [-0.050] | +0.018 [+0.078] | 0.011 |
| D_t4gap | 4% | +0.002 [-0.004..+0.015] | +0.003 [-0.005..+0.015] | -0.040 [-0.107] | +0.048 [+0.163] | 0.014 |
| D_t4gap | 5% | +0.012 [+0.001..+0.031] | +0.013 [+0.002..+0.031] | -0.070 [-0.182] | +0.098 [+0.284] | 0.016 |
| D_t4gap | 6% | -0.005 [-0.026..+0.001] | -0.007 [-0.026..+0.002] | -0.140 [-0.285] | +0.134 [+0.414] | 0.017 |

Expectancy after costs under the null is therefore -0.25 / -0.40 / -0.60% per trade for every structure, on the true path and for the close-stop variant.

### 3.2 Win rate, exits and average loss, reference model D

Cell format: **win % / stop-exit % / time-exit % / average return of non-target exits % / breakeven win % at 0.40% cost** (breakeven computed with the null average win and loss held fixed; section 4 gives the exact breakeven under drift).

**3% daily vol, +3% target, close-based stop**

| stop | N=1 | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| -2% | 13.2 / 0 / 87 / -0.45 / **24.7** | 32.2 / 13 / 55 / -1.55 / **40.4** | 42.2 / 29 / 29 / -2.43 / **49.2** | 50.0 / 42 / 8 / -3.36 / **56.0** | 52.8 / 47 / 0 / -3.76 / **58.4** |
| -3% | 13.2 / 0 / 87 / -0.45 / **24.7** | 32.6 / 6 / 61 / -1.58 / **40.8** | 43.5 / 18 / 38 / -2.57 / **50.4** | 53.6 / 33 / 14 / -3.87 / **59.1** | 58.7 / 40 / 1 / -4.78 / **63.6** |
| -4% | 13.2 / 0 / 87 / -0.45 / **24.7** | 32.7 / 3 / 64 / -1.59 / **40.9** | 44.0 / 11 / 45 / -2.62 / **50.8** | 55.2 / 25 / 20 / -4.15 / **60.6** | 62.6 / 35 / 3 / -5.65 / **67.1** |
| -5% | 13.2 / 0 / 87 / -0.45 / **24.7** | 32.8 / 1 / 66 / -1.59 / **40.9** | 44.1 / 7 / 49 / -2.64 / **51.0** | 56.0 / 19 / 25 / -4.29 / **61.4** | 65.2 / 30 / 5 / -6.34 / **69.4** |
| -7% | 13.2 / 0 / 87 / -0.45 / **24.7** | 32.8 / 0 / 67 / -1.59 / **40.9** | 44.2 / 3 / 53 / -2.65 / **51.0** | 56.6 / 10 / 34 / -4.38 / **61.8** | 67.9 / 22 / 10 / -7.19 / **71.9** |
| -10% | 13.2 / 0 / 87 / -0.45 / **24.7** | 32.8 / 0 / 67 / -1.59 / **40.9** | 44.2 / 1 / 55 / -2.65 / **51.0** | 56.7 / 3 / 40 / -4.41 / **61.9** | 69.2 / 12 / 19 / -7.61 / **72.9** |
| none | 13.2 / 0 / 87 / -0.45 / **24.7** | 32.8 / 0 / 67 / -1.59 / **40.9** | 44.2 / 0 / 56 / -2.65 / **51.0** | 56.7 / 0 / 43 / -4.41 / **61.9** | 69.4 / 0 / 31 / -7.70 / **73.1** |

**3% daily vol, +4% target, close-based stop**

| stop | N=1 | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| -2% | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.1 / 13 / 65 / -1.14 / **28.4** | 31.1 / 30 / 39 / -1.97 / **37.5** | 41.0 / 46 / 14 / -3.05 / **46.4** | 46.0 / 53 / 1 / -3.74 / **50.9** |
| -3% | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.3 / 6 / 72 / -1.16 / **28.6** | 32.0 / 19 / 49 / -2.05 / **38.3** | 43.7 / 35 / 21 / -3.41 / **48.9** | 51.5 / 46 / 3 / -4.67 / **55.9** |
| -4% | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.4 / 3 / 76 / -1.17 / **28.6** | 32.3 / 12 / 56 / -2.09 / **38.6** | 45.0 / 26 / 29 / -3.60 / **50.1** | 55.1 / 40 / 5 / -5.42 / **59.3** |
| -5% | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.4 / 2 / 77 / -1.17 / **28.7** | 32.4 / 7 / 60 / -2.10 / **38.7** | 45.6 / 20 / 35 / -3.69 / **50.7** | 57.5 / 34 / 8 / -5.98 / **61.5** |
| -7% | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.4 / 0 / 78 / -1.17 / **28.7** | 32.5 / 3 / 65 / -2.10 / **38.8** | 46.0 / 10 / 44 / -3.74 / **51.0** | 59.9 / 24 / 16 / -6.62 / **63.7** |
| -10% | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.4 / 0 / 78 / -1.17 / **28.7** | 32.5 / 1 / 67 / -2.10 / **38.8** | 46.1 / 3 / 50 / -3.76 / **51.1** | 60.9 / 13 / 26 / -6.92 / **64.6** |
| none | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.4 / 0 / 79 / -1.17 / **28.7** | 32.5 / 0 / 67 / -2.10 / **38.8** | 46.1 / 0 / 54 / -3.76 / **51.1** | 61.1 / 0 / 39 / -6.97 / **64.8** |

**3% daily vol, +5% target, close-based stop**

| stop | N=1 | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| -2% | 3.6 / 0 / 96 / -0.18 / **11.2** | 13.6 / 14 / 73 / -0.83 / **20.1** | 22.6 / 30 / 47 / -1.57 / **28.4** | 33.2 / 47 / 20 / -2.68 / **38.2** | 40.4 / 57 / 2 / -3.67 / **44.8** |
| -3% | 3.6 / 0 / 96 / -0.18 / **11.2** | 13.8 / 6 / 80 / -0.85 / **20.3** | 23.2 / 19 / 58 / -1.62 / **28.9** | 35.2 / 36 / 29 / -2.94 / **40.1** | 45.4 / 50 / 5 / -4.50 / **49.4** |
| -4% | 3.6 / 0 / 96 / -0.18 / **11.2** | 13.9 / 3 / 83 / -0.85 / **20.3** | 23.4 / 12 / 65 / -1.64 / **29.2** | 36.2 / 27 / 37 / -3.07 / **41.0** | 48.6 / 43 / 8 / -5.13 / **52.4** |
| -5% | 3.6 / 0 / 96 / -0.18 / **11.2** | 13.9 / 2 / 85 / -0.85 / **20.3** | 23.5 / 7 / 69 / -1.65 / **29.2** | 36.6 / 20 / 43 / -3.13 / **41.4** | 50.6 / 37 / 13 / -5.57 / **54.3** |
| -7% | 3.6 / 0 / 96 / -0.18 / **11.2** | 13.9 / 1 / 86 / -0.85 / **20.3** | 23.5 / 3 / 74 / -1.65 / **29.2** | 36.9 / 10 / 53 / -3.17 / **41.6** | 52.6 / 26 / 21 / -6.05 / **56.2** |
| -10% | 3.6 / 0 / 96 / -0.18 / **11.2** | 13.9 / 0 / 86 / -0.85 / **20.3** | 23.5 / 1 / 76 / -1.65 / **29.3** | 37.0 / 4 / 59 / -3.18 / **41.7** | 53.4 / 14 / 32 / -6.26 / **57.0** |
| none | 3.6 / 0 / 96 / -0.18 / **11.2** | 13.9 / 0 / 86 / -0.85 / **20.3** | 23.5 / 0 / 76 / -1.65 / **29.2** | 37.0 / 0 / 63 / -3.18 / **41.7** | 53.6 / 0 / 46 / -6.29 / **57.2** |

**4% daily vol, +3% target, close-based stop**

| stop | N=1 | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| -2% | 22.8 / 0 / 77 / -0.89 / **33.1** | 42.9 / 19 / 38 / -2.49 / **49.8** | 50.7 / 34 / 15 / -3.46 / **56.5** | 54.8 / 43 / 2 / -4.11 / **60.1** | 55.5 / 44 / 0 / -4.24 / **60.7** |
| -3% | 22.8 / 0 / 77 / -0.89 / **33.1** | 43.9 / 11 / 45 / -2.59 / **50.6** | 53.1 / 25 / 22 / -3.81 / **58.6** | 59.2 / 36 / 5 / -4.95 / **64.0** | 60.9 / 39 / 0 / -5.32 / **65.5** |
| -4% | 22.8 / 0 / 77 / -0.89 / **33.1** | 44.2 / 6 / 50 / -2.63 / **50.9** | 54.2 / 18 / 28 / -4.00 / **59.6** | 62.0 / 30 / 8 / -5.56 / **66.4** | 65.1 / 35 / 0 / -6.36 / **69.1** |
| -5% | 22.8 / 0 / 77 / -0.89 / **33.1** | 44.4 / 3 / 52 / -2.65 / **51.0** | 54.7 / 12 / 33 / -4.08 / **60.1** | 63.6 / 24 / 12 / -5.96 / **67.8** | 68.1 / 31 / 1 / -7.32 / **71.8** |
| -7% | 22.8 / 0 / 77 / -0.89 / **33.1** | 44.4 / 1 / 54 / -2.65 / **51.1** | 55.1 / 6 / 39 / -4.14 / **60.3** | 65.1 / 15 / 19 / -6.36 / **69.1** | 72.2 / 25 / 3 / -8.89 / **75.4** |
| -10% | 22.8 / 0 / 77 / -0.89 / **33.1** | 44.5 / 0 / 55 / -2.65 / **51.1** | 55.2 / 2 / 43 / -4.16 / **60.4** | 65.6 / 7 / 27 / -6.51 / **69.6** | 74.8 / 17 / 8 / -10.21 / **77.7** |
| none | 22.8 / 0 / 77 / -0.89 / **33.1** | 44.5 / 0 / 56 / -2.65 / **51.1** | 55.2 / 0 / 45 / -4.16 / **60.4** | 65.7 / 0 / 34 / -6.55 / **69.7** | 76.0 / 0 / 24 / -10.84 / **78.7** |

**4% daily vol, +4% target, close-based stop**

| stop | N=1 | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| -2% | 13.2 / 0 / 87 / -0.61 / **21.9** | 31.7 / 19 / 49 / -2.02 / **37.9** | 40.9 / 36 / 23 / -3.06 / **46.1** | 47.2 / 48 / 5 / -3.99 / **51.9** | 48.8 / 51 / 0 / -4.27 / **53.4** |
| -3% | 13.2 / 0 / 87 / -0.61 / **21.9** | 32.3 / 11 / 57 / -2.08 / **38.5** | 42.7 / 26 / 31 / -3.30 / **47.8** | 51.2 / 40 / 9 / -4.68 / **55.5** | 54.4 / 45 / 0 / -5.33 / **58.4** |
| -4% | 13.2 / 0 / 87 / -0.61 / **21.9** | 32.6 / 6 / 61 / -2.11 / **38.7** | 43.6 / 18 / 38 / -3.42 / **48.6** | 53.5 / 33 / 14 / -5.15 / **57.6** | 58.5 / 40 / 1 / -6.33 / **62.2** |
| -5% | 13.2 / 0 / 87 / -0.61 / **21.9** | 32.7 / 4 / 64 / -2.12 / **38.8** | 44.0 / 13 / 43 / -3.47 / **48.9** | 54.9 / 27 / 18 / -5.44 / **58.9** | 61.7 / 36 / 2 / -7.20 / **65.0** |
| -7% | 13.2 / 0 / 87 / -0.61 / **21.9** | 32.7 / 1 / 66 / -2.12 / **38.8** | 44.2 / 6 / 50 / -3.51 / **49.2** | 56.1 / 17 / 27 / -5.72 / **60.0** | 65.7 / 29 / 5 / -8.57 / **68.6** |
| -10% | 13.2 / 0 / 87 / -0.61 / **21.9** | 32.8 / 0 / 67 / -2.12 / **38.8** | 44.3 / 2 / 54 / -3.52 / **49.2** | 56.6 / 8 / 36 / -5.82 / **60.4** | 68.2 / 20 / 12 / -9.63 / **71.0** |
| none | 13.2 / 0 / 87 / -0.61 / **21.9** | 32.8 / 0 / 67 / -2.12 / **38.8** | 44.3 / 0 / 56 / -3.52 / **49.3** | 56.7 / 0 / 43 / -5.85 / **60.5** | 69.3 / 0 / 31 / -10.10 / **71.9** |

**4% daily vol, +5% target, close-based stop**

| stop | N=1 | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| -2% | 7.8 / 0 / 92 / -0.42 / **15.2** | 23.1 / 20 / 57 / -1.62 / **28.8** | 32.6 / 37 / 30 / -2.65 / **37.5** | 40.7 / 51 / 9 / -3.78 / **45.0** | 43.7 / 56 / 0 / -4.29 / **47.8** |
| -3% | 7.8 / 0 / 92 / -0.42 / **15.2** | 23.6 / 11 / 65 / -1.66 / **29.2** | 34.0 / 27 / 39 / -2.81 / **38.8** | 44.1 / 42 / 14 / -4.33 / **48.1** | 49.0 / 50 / 1 / -5.31 / **52.7** |
| -4% | 7.8 / 0 / 92 / -0.42 / **15.2** | 23.8 / 6 / 70 / -1.68 / **29.4** | 34.7 / 19 / 46 / -2.90 / **39.4** | 46.0 / 35 / 19 / -4.69 / **49.9** | 53.0 / 45 / 2 / -6.24 / **56.4** |
| -5% | 7.8 / 0 / 92 / -0.42 / **15.2** | 23.9 / 4 / 73 / -1.69 / **29.5** | 35.0 / 13 / 52 / -2.94 / **39.7** | 47.2 / 28 / 25 / -4.91 / **51.0** | 56.0 / 40 / 4 / -7.03 / **59.2** |
| -7% | 7.8 / 0 / 92 / -0.42 / **15.2** | 23.9 / 1 / 75 / -1.69 / **29.5** | 35.2 / 6 / 59 / -2.96 / **39.9** | 48.2 / 18 / 34 / -5.11 / **51.9** | 59.7 / 32 / 8 / -8.20 / **62.6** |
| -10% | 7.8 / 0 / 92 / -0.42 / **15.2** | 23.9 / 0 / 76 / -1.69 / **29.5** | 35.2 / 2 / 63 / -2.97 / **39.9** | 48.5 / 8 / 43 / -5.18 / **52.2** | 62.1 / 22 / 16 / -9.04 / **64.8** |
| none | 7.8 / 0 / 92 / -0.42 / **15.2** | 23.9 / 0 / 76 / -1.69 / **29.5** | 35.2 / 0 / 65 / -2.97 / **39.9** | 48.6 / 0 / 51 / -5.20 / **52.3** | 63.0 / 0 / 37 / -9.40 / **65.6** |

**3% daily vol, +4% target, intraday stop (flagged variant)**

| stop | N=1 | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| -2% | 5.9 / 27 / 67 / -0.25 / **15.3** | 18.8 / 48 / 33 / -0.99 / **26.3** | 26.5 / 58 / 16 / -1.57 / **33.3** | 32.4 / 64 / 4 / -2.10 / **38.6** | 34.2 / 66 / 0 / -2.28 / **40.2** |
| -3% | 6.3 / 12 / 81 / -0.27 / **15.6** | 20.4 / 32 / 48 / -1.10 / **27.7** | 30.0 / 43 / 27 / -1.87 / **36.4** | 38.9 / 52 / 9 / -2.79 / **44.5** | 43.0 / 56 / 1 / -3.31 / **48.1** |
| -4% | 6.5 / 6 / 88 / -0.27 / **15.8** | 21.0 / 20 / 59 / -1.14 / **28.3** | 31.4 / 31 / 38 / -1.99 / **37.7** | 42.3 / 42 / 15 / -3.22 / **47.6** | 49.1 / 49 / 2 / -4.23 / **53.7** |
| -5% | 6.5 / 3 / 90 / -0.28 / **15.8** | 21.2 / 13 / 66 / -1.15 / **28.5** | 31.9 / 22 / 46 / -2.05 / **38.3** | 44.1 / 34 / 22 / -3.47 / **49.3** | 53.2 / 43 / 3 / -5.02 / **57.5** |
| -7% | 6.6 / 1 / 92 / -0.28 / **15.9** | 21.4 / 5 / 74 / -1.16 / **28.6** | 32.3 / 10 / 57 / -2.09 / **38.6** | 45.5 / 20 / 34 / -3.68 / **50.6** | 58.0 / 33 / 9 / -6.11 / **61.9** |
| -10% | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.4 / 1 / 77 / -1.17 / **28.7** | 32.5 / 3 / 64 / -2.10 / **38.7** | 46.0 / 8 / 46 / -3.75 / **51.0** | 60.4 / 20 / 20 / -6.77 / **64.2** |
| none | 6.6 / 0 / 93 / -0.28 / **15.9** | 21.4 / 0 / 79 / -1.17 / **28.7** | 32.5 / 0 / 67 / -2.10 / **38.8** | 46.1 / 0 / 54 / -3.76 / **51.1** | 61.1 / 0 / 39 / -6.97 / **64.8** |

**4% daily vol, +4% target, intraday stop (flagged variant)**

| stop | N=1 | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| -2% | 11.4 / 39 / 50 / -0.52 / **20.3** | 25.9 / 58 / 16 / -1.53 / **32.7** | 31.3 / 63 / 5 / -2.02 / **37.4** | 33.7 / 66 / 1 / -2.26 / **39.6** | 34.0 / 66 / 0 / -2.29 / **39.8** |
| -3% | 12.4 / 22 / 66 / -0.57 / **21.2** | 29.7 / 43 / 28 / -1.85 / **36.1** | 37.6 / 51 / 12 / -2.66 / **43.1** | 42.2 / 56 / 2 / -3.26 / **47.4** | 43.1 / 57 / 0 / -3.39 / **48.2** |
| -4% | 12.8 / 12 / 75 / -0.59 / **21.5** | 31.3 / 31 / 38 / -1.99 / **37.5** | 40.8 / 41 / 19 / -3.05 / **46.0** | 47.7 / 48 / 4 / -4.08 / **52.3** | 49.8 / 50 / 0 / -4.44 / **54.2** |
| -5% | 13.0 / 7 / 80 / -0.60 / **21.7** | 32.0 / 22 / 46 / -2.06 / **38.2** | 42.4 / 32 / 26 / -3.27 / **47.6** | 51.1 / 41 / 8 / -4.68 / **55.5** | 54.8 / 45 / 0 / -5.43 / **58.8** |
| -7% | 13.1 / 2 / 84 / -0.61 / **21.8** | 32.5 / 11 / 57 / -2.10 / **38.7** | 43.7 / 19 / 37 / -3.45 / **48.8** | 54.6 / 29 / 16 / -5.38 / **58.6** | 61.6 / 36 / 2 / -7.19 / **65.0** |
| -10% | 13.2 / 1 / 86 / -0.61 / **21.9** | 32.7 / 4 / 64 / -2.12 / **38.8** | 44.2 / 8 / 48 / -3.51 / **49.1** | 56.2 / 16 / 28 / -5.74 / **60.1** | 66.6 / 26 / 7 / -8.96 / **69.5** |
| none | 13.2 / 0 / 87 / -0.61 / **21.9** | 32.8 / 0 / 67 / -2.12 / **38.8** | 44.3 / 0 / 56 / -3.52 / **49.3** | 56.7 / 0 / 43 / -5.85 / **60.5** | 69.3 / 0 / 31 / -10.10 / **71.9** |

The 2% vol pivots, the +3% and +5% intraday pivots and every other combination are in `tables.md` and the CSV.

Observations:
- The time exit is used a lot at short horizons: at 4% vol and +4% (stop -5% or none), 87% of trades end at the close for N = 1, 64-67% for N = 2, 43-56% for N = 3. With no edge the +4% target is reached in fewer than half of the trades unless N >= 5 at 4% vol or N >= 3 at 5% vol.
- A close-based stop barely changes anything for N <= 3 (it triggers in 0-13% of trades at -5%): the time limit is already the loss control.
- Higher win rates are bought with larger average losses in exact proportion: +3% / no stop / N = 10 at 4% vol wins 76% of the time and loses 10.8% on average in the other 24%.

### 3.3 Average win (gap-through bonus), realised stop loss and tails

Table 3.3a: average realised win (%) for a close-based -5% stop, model D.

| vol | T | N=2 | N=3 | N=5 | N=10 |
|---|---|---|---|---|---|
| 3% | +3% | 3.28 | 3.33 | 3.35 | 3.37 |
| 3% | +4% | 4.30 | 4.35 | 4.38 | 4.40 |
| 3% | +5% | 5.31 | 5.36 | 5.39 | 5.41 |
| 4% | +3% | 3.32 | 3.38 | 3.42 | 3.43 |
| 4% | +4% | 4.37 | 4.44 | 4.48 | 4.49 |
| 4% | +5% | 5.39 | 5.47 | 5.51 | 5.53 |
| 5% | +3% | 3.35 | 3.42 | 3.45 | 3.46 |
| 5% | +4% | 4.43 | 4.51 | 4.55 | 4.56 |
| 5% | +5% | 5.48 | 5.56 | 5.60 | 5.62 |

Table 3.3b: realised loss on stopped trades and probability that a trade loses more than 10% (target +4%, N = 5, model D).

| vol | nominal stop | intraday stop: avg realised stop loss | close stop: avg realised stop loss | close stop: P(trade loses >10%) | intraday stop: P(trade loses >10%) |
|---|---|---|---|---|---|
| 3% | -2% | -2.28 | -3.78 | 1.22 | 0.10 |
| 3% | -3% | -3.34 | -4.86 | 1.63 | 0.17 |
| 3% | -4% | -4.36 | -5.92 | 2.07 | 0.24 |
| 3% | -5% | -5.36 | -6.96 | 2.55 | 0.34 |
| 3% | -7% | -7.36 | -9.05 | 3.61 | 0.61 |
| 3% | -10% | -10.35 | -12.27 | 4.79 | 1.75 |
| 3% | none | - | - | 4.50 | 4.50 |
| 4% | -2% | -2.29 | -4.26 | 2.71 | 0.17 |
| 4% | -3% | -3.39 | -5.34 | 3.51 | 0.31 |
| 4% | -4% | -4.44 | -6.41 | 4.41 | 0.48 |
| 4% | -5% | -5.47 | -7.46 | 5.39 | 0.70 |
| 4% | -7% | -7.48 | -9.56 | 7.49 | 1.37 |
| 4% | -10% | -10.47 | -12.69 | 9.37 | 3.85 |
| 4% | none | - | - | 8.71 | 8.71 |
| 5% | -2% | -2.26 | -4.73 | 4.47 | 0.24 |
| 5% | -3% | -3.40 | -5.83 | 5.64 | 0.45 |
| 5% | -4% | -4.49 | -6.91 | 6.91 | 0.72 |
| 5% | -5% | -5.55 | -7.98 | 8.30 | 1.06 |
| 5% | -7% | -7.59 | -10.07 | 10.94 | 2.10 |
| 5% | -10% | -10.58 | -13.14 | 13.10 | 5.56 |
| 5% | none | - | - | 11.95 | 11.95 |

- An intraday stop order realises the nominal level plus 0.3-0.6 points from overnight gaps (before any stop slippage).
- A close-based stop realises the nominal level plus about 1.8-3.1 points (overshoot at the close plus the next opening gap). A nominal -5% is a real -7 to -8%. Sizing must use the realised figure.
- With a close-based -5% stop, 2.5% / 5.4% / 8.3% of trades still lose more than 10% at 3 / 4 / 5% vol. A stop does not remove the tail in a gapping market; real limit-down sequences and halts are worse than this model.

### 3.4 Model comparison (normal, fat tails, gaps)

Cell: win % / average return of non-target exits % / probability of losing more than 10% on the trade (%).

| structure (T/S/N, mode) | vol | A normal | B t(3) | B t(4) | C normal+gap | D t(4)+gap |
|---|---|---|---|---|---|---|
| +4% / none / N=1, INTRA | 2% | 4.9 / -0.21 / 0.00 | 4.2 / -0.18 / 0.13 | 4.9 / -0.21 / 0.08 | 0.8 / -0.03 / 0.00 | 2.0 / -0.08 / 0.03 |
| +4% / none / N=1, INTRA | 3% | 18.8 / -0.92 / 0.02 | 10.7 / -0.48 / 0.39 | 13.6 / -0.62 / 0.34 | 7.6 / -0.33 / 0.00 | 6.6 / -0.28 / 0.13 |
| +4% / none / N=1, INTRA | 4% | 32.1 / -1.88 / 0.45 | 18.6 / -0.91 / 0.85 | 23.3 / -1.21 / 0.94 | 18.2 / -0.89 / 0.02 | 13.2 / -0.61 / 0.34 |
| +4% / none / N=3, INTRA | 2% | 25.2 / -1.35 / 0.13 | 17.3 / -0.84 / 0.51 | 20.9 / -1.06 / 0.43 | 20.2 / -1.06 / 0.05 | 16.5 / -0.85 / 0.34 |
| +4% / none / N=3, INTRA | 3% | 44.2 / -3.16 / 2.26 | 33.4 / -2.00 / 1.83 | 38.7 / -2.50 / 2.13 | 38.0 / -2.62 / 1.49 | 32.5 / -2.10 / 1.69 |
| +4% / none / N=3, INTRA | 4% | 56.0 / -5.09 / 6.41 | 45.5 / -3.34 / 3.91 | 50.7 / -4.10 / 5.04 | 50.0 / -4.33 / 5.10 | 44.3 / -3.52 / 4.26 |
| +4% / -5% / N=3, CLOSE | 2% | 25.2 / -1.35 / 0.01 | 17.3 / -0.84 / 0.41 | 20.9 / -1.06 / 0.29 | 20.2 / -1.06 / 0.02 | 16.5 / -0.85 / 0.27 |
| +4% / -5% / N=3, CLOSE | 3% | 44.1 / -3.15 / 0.51 | 33.3 / -1.99 / 1.25 | 38.6 / -2.49 / 1.22 | 38.0 / -2.61 / 0.85 | 32.4 / -2.10 / 1.35 |
| +4% / -5% / N=3, CLOSE | 4% | 55.3 / -4.95 / 2.22 | 45.2 / -3.30 / 2.53 | 50.2 / -4.01 / 2.84 | 49.7 / -4.27 / 3.51 | 44.0 / -3.47 / 3.37 |
| +4% / -4% / N=3, INTRA | 2% | 25.1 / -1.35 / 0.00 | 16.7 / -0.81 / 0.00 | 20.5 / -1.03 / 0.00 | 20.2 / -1.06 / 0.00 | 16.4 / -0.84 / 0.04 |
| +4% / -4% / N=3, INTRA | 3% | 42.2 / -2.92 / 0.00 | 31.2 / -1.81 / 0.00 | 36.3 / -2.26 / 0.00 | 37.2 / -2.53 / 0.00 | 31.4 / -1.99 / 0.17 |
| +4% / -4% / N=3, INTRA | 4% | 48.5 / -3.76 / 0.00 | 40.4 / -2.72 / 0.00 | 44.4 / -3.19 / 0.00 | 45.8 / -3.66 / 0.04 | 40.8 / -3.05 / 0.39 |
| +3% / -5% / N=2, CLOSE | 2% | 29.2 / -1.24 / 0.00 | 19.0 / -0.71 / 0.25 | 23.2 / -0.90 / 0.16 | 21.7 / -0.87 / 0.00 | 17.1 / -0.66 / 0.13 |
| +3% / -5% / N=2, CLOSE | 3% | 47.9 / -2.75 / 0.27 | 34.8 / -1.61 / 0.76 | 40.9 / -2.05 / 0.72 | 39.7 / -2.11 / 0.19 | 32.8 / -1.59 / 0.63 |
| +3% / -5% / N=2, CLOSE | 4% | 59.1 / -4.32 / 1.44 | 46.9 / -2.65 / 1.58 | 52.5 / -3.30 / 1.82 | 51.7 / -3.46 / 1.40 | 44.4 / -2.65 / 1.66 |
| +3% / -3% / N=5, INTRA | 2% | 45.9 / -2.55 / 0.00 | 38.0 / -1.84 / 0.00 | 41.9 / -2.17 / 0.00 | 43.4 / -2.44 / 0.00 | 38.8 / -2.09 / 0.05 |
| +3% / -3% / N=5, INTRA | 3% | 49.9 / -2.98 / 0.00 | 47.2 / -2.69 / 0.00 | 49.0 / -2.87 / 0.00 | 49.4 / -3.16 / 0.00 | 47.6 / -3.05 / 0.15 |
| +3% / -3% / N=5, INTRA | 4% | 50.1 / -3.00 / 0.00 | 49.5 / -2.94 / 0.00 | 50.0 / -2.99 / 0.00 | 49.8 / -3.22 / 0.01 | 49.5 / -3.33 / 0.27 |
| +5% / -5% / N=5, CLOSE | 2% | 26.8 / -1.84 / 0.03 | 19.8 / -1.25 / 0.74 | 23.4 / -1.53 / 0.53 | 23.3 / -1.58 / 0.11 | 20.2 / -1.34 / 0.62 |
| +5% / -5% / N=5, CLOSE | 3% | 45.0 / -4.09 / 0.85 | 36.6 / -2.88 / 2.05 | 41.1 / -3.46 / 1.98 | 41.0 / -3.66 / 2.02 | 36.6 / -3.13 / 2.67 |
| +5% / -5% / N=5, CLOSE | 4% | 54.5 / -6.00 / 3.12 | 47.8 / -4.58 / 3.86 | 51.5 / -5.31 / 4.16 | 51.0 / -5.57 / 6.03 | 47.2 / -4.91 / 5.79 |
| +5% / -3% / N=5, INTRA | 2% | 25.4 / -1.71 / 0.00 | 17.9 / -1.10 / 0.00 | 21.5 / -1.37 / 0.00 | 22.6 / -1.52 / 0.00 | 19.1 / -1.26 / 0.06 |
| +5% / -3% / N=5, INTRA | 3% | 35.8 / -2.79 / 0.00 | 29.9 / -2.13 / 0.00 | 33.1 / -2.46 / 0.00 | 34.6 / -2.80 / 0.00 | 31.5 / -2.48 / 0.18 |
| +5% / -3% / N=5, INTRA | 4% | 37.4 / -2.99 / 0.00 | 35.1 / -2.70 / 0.00 | 36.5 / -2.87 / 0.00 | 37.2 / -3.19 / 0.01 | 36.2 / -3.13 / 0.34 |
| +4% / -7% / N=5, CLOSE | 2% | 37.3 / -2.38 / 0.26 | 29.0 / -1.64 / 0.84 | 33.2 / -1.99 / 0.73 | 33.3 / -2.10 / 0.41 | 29.2 / -1.77 / 0.81 |
| +4% / -7% / N=5, CLOSE | 3% | 54.7 / -4.82 / 2.67 | 46.4 / -3.45 / 2.67 | 50.9 / -4.13 / 3.00 | 50.5 / -4.35 / 3.83 | 46.0 / -3.74 / 3.61 |
| +4% / -7% / N=5, CLOSE | 4% | 63.8 / -7.07 / 6.39 | 57.1 / -5.33 / 5.15 | 60.8 / -6.18 / 6.03 | 60.1 / -6.53 / 8.78 | 56.1 / -5.72 / 7.49 |
| +4% / -2% / N=3, INTRA | 2% | 23.1 / -1.20 / 0.00 | 14.8 / -0.70 / 0.00 | 18.2 / -0.90 / 0.00 | 19.3 / -0.99 / 0.00 | 15.2 / -0.77 / 0.03 |
| +4% / -2% / N=3, INTRA | 3% | 32.1 / -1.89 / 0.00 | 25.4 / -1.36 / 0.00 | 28.8 / -1.60 / 0.00 | 30.2 / -1.86 / 0.00 | 26.5 / -1.57 / 0.08 |
| +4% / -2% / N=3, INTRA | 4% | 33.3 / -1.99 / 0.00 | 30.4 / -1.75 / 0.00 | 32.2 / -1.89 / 0.00 | 32.9 / -2.10 / 0.00 | 31.3 / -2.02 / 0.15 |

- Fat tails and gaps lower the no-edge win rate against a normal diffusion at the same close-to-close volatility: by up to 12 points for N >= 2 and by up to 19 points for N = 1; the difference vanishes only when both barriers are close and almost always reached (for example +4% within 3 sessions at 3% vol: 44% normal, 33-39% fat-tailed, 38% gapping, 32.5% both). Two reasons: part of the variance sits in the overnight gap where the day-1 holder does not hold it, and fat tails concentrate variance in a few days. A backtest should therefore not benchmark against a normal-diffusion formula; the placebo must come from the data.
- Expectancy is unaffected (zero in every model); only the split between win rate and loss size changes.

### 3.5 How wrong is the daily-bar convention?

Table 3.5: conservative daily-bar scoring minus the true intraday path for the intraday-stop variant, N = 3, model D. Cell: difference in expectancy (% points per trade) / difference in win rate (points) [optimistic scoring minus true, expectancy].

| T | stop | vol 2% | vol 3% | vol 4% | vol 5% | vol 6% |
|---|---|---|---|---|---|---|
| +3% | -2% | -0.02 / -0.3 [+0.02] | -0.05 / -1.0 [+0.07] | -0.11 / -2.2 [+0.16] | -0.18 / -3.7 [+0.28] | -0.28 / -5.5 [+0.42] |
| +3% | -3% | -0.01 / -0.2 [+0.01] | -0.04 / -0.7 [+0.04] | -0.10 / -1.7 [+0.09] | -0.18 / -3.0 [+0.17] | -0.28 / -4.7 [+0.26] |
| +3% | -4% | -0.01 / -0.1 [+0.01] | -0.03 / -0.5 [+0.02] | -0.09 / -1.2 [+0.06] | -0.16 / -2.3 [+0.11] | -0.26 / -3.7 [+0.18] |
| +3% | -5% | -0.01 / -0.1 [+0.00] | -0.03 / -0.3 [+0.02] | -0.07 / -0.9 [+0.04] | -0.14 / -1.7 [+0.07] | -0.23 / -2.9 [+0.12] |
| +3% | -7% | -0.00 / -0.0 [+0.00] | -0.02 / -0.2 [+0.01] | -0.05 / -0.5 [+0.02] | -0.10 / -1.0 [+0.04] | -0.17 / -1.7 [+0.07] |
| +3% | -10% | -0.00 / -0.0 [+0.00] | -0.01 / -0.1 [+0.00] | -0.03 / -0.2 [+0.01] | -0.06 / -0.5 [+0.02] | -0.11 / -0.8 [+0.03] |
| +4% | -2% | -0.01 / -0.1 [+0.02] | -0.03 / -0.5 [+0.06] | -0.07 / -1.1 [+0.13] | -0.12 / -2.0 [+0.25] | -0.18 / -3.1 [+0.38] |
| +4% | -3% | -0.01 / -0.1 [+0.01] | -0.03 / -0.4 [+0.03] | -0.07 / -1.0 [+0.08] | -0.12 / -1.8 [+0.16] | -0.19 / -2.8 [+0.25] |
| +4% | -4% | -0.01 / -0.1 [+0.00] | -0.02 / -0.3 [+0.02] | -0.06 / -0.7 [+0.05] | -0.11 / -1.4 [+0.11] | -0.18 / -2.3 [+0.17] |
| +4% | -5% | -0.00 / -0.0 [+0.00] | -0.02 / -0.2 [+0.01] | -0.05 / -0.5 [+0.04] | -0.10 / -1.1 [+0.07] | -0.17 / -1.8 [+0.12] |
| +4% | -7% | -0.00 / -0.0 [+0.00] | -0.01 / -0.1 [+0.01] | -0.03 / -0.3 [+0.02] | -0.07 / -0.7 [+0.04] | -0.13 / -1.2 [+0.07] |
| +4% | -10% | -0.00 / -0.0 [+0.00] | -0.01 / -0.1 [+0.00] | -0.02 / -0.1 [+0.01] | -0.05 / -0.3 [+0.02] | -0.08 / -0.6 [+0.03] |
| +5% | -2% | -0.00 / -0.1 [+0.01] | -0.02 / -0.3 [+0.04] | -0.05 / -0.7 [+0.11] | -0.08 / -1.2 [+0.21] | -0.13 / -1.9 [+0.34] |
| +5% | -3% | -0.00 / -0.1 [+0.01] | -0.02 / -0.2 [+0.03] | -0.05 / -0.6 [+0.07] | -0.09 / -1.1 [+0.14] | -0.14 / -1.7 [+0.23] |
| +5% | -4% | -0.00 / -0.0 [+0.00] | -0.02 / -0.2 [+0.02] | -0.04 / -0.5 [+0.05] | -0.08 / -0.9 [+0.09] | -0.14 / -1.5 [+0.16] |
| +5% | -5% | -0.00 / -0.0 [+0.00] | -0.01 / -0.1 [+0.01] | -0.03 / -0.3 [+0.03] | -0.07 / -0.7 [+0.07] | -0.13 / -1.3 [+0.12] |
| +5% | -7% | -0.00 / -0.0 [+0.00] | -0.01 / -0.1 [+0.01] | -0.03 / -0.2 [+0.02] | -0.06 / -0.5 [+0.04] | -0.10 / -0.8 [+0.07] |
| +5% | -10% | -0.00 / -0.0 [+0.00] | -0.01 / -0.0 [+0.00] | -0.02 / -0.1 [+0.01] | -0.04 / -0.2 [+0.02] | -0.07 / -0.4 [+0.03] |

- For stops of -5% or wider at up to 4% vol the conservative convention understates expectancy by at most 0.07% per trade: small against a 0.40% cost.
- For tight stops on volatile stocks it is not negligible: -2% or -3% stops at 5-6% vol are understated by 0.08-0.28% per trade and the win rate by 1-5.5 points. The optimistic convention overstates by up to +0.42%. With the true answer between the two and the gap comparable to the edge being sought, tight intraday stops cannot be validated on daily bars at all.
- The bias grows with volatility and shrinks with stop distance; the number of days N hardly matters beyond 3.
- **For the close-based stop there is no bias**: the target can only fill intraday, the stop is evaluated after the close, and with a market-on-open entry the whole day-1 range comes after the entry. Daily-bar scoring is exact (up to tick effects and the minutes between the opening fill and the placement of the sell order).
- For limit-buy entries (not simulated here) the lead's "target on the entry day only if the close is at or above it" rule is conservative in the same direction; its size was not simulated here.

## 4. How much edge is needed

### 4.1 Constant drift (close-based stop, c = 0.40%)

Cell: **null win % -> win % at breakeven (uplift in points); breakeven drift in % per day; the same expressed as the mean uncapped return from the entry open to the close of day N (%)**. Drift is per close-to-close day and accrues in proportion to variance (45% overnight). The win rate at breakeven is the exact simulated value under that drift (average loss improves at the same time, which is why the uplift is smaller than c / (W + L) with the null loss).

| T | stop (close-based) | N | vol 3% | vol 4% | vol 5% |
|---|---|---|---|---|---|
| +3% | -3% | 1 | 13.2 -> **16.8** (+3.6); 0.78; 0.43 | 22.8 -> **27.4** (+4.6); 0.85; 0.46 | 31.8 -> **36.7** (+4.8); 0.88; 0.49 |
| +3% | -3% | 2 | 32.6 -> **37.4** (+4.8); 0.32; 0.50 | 43.9 -> **48.4** (+4.6); 0.37; 0.57 | 51.9 -> **56.0** (+4.1); 0.42; 0.65 |
| +3% | -3% | 3 | 43.5 -> **48.3** (+4.8); 0.24; 0.60 | 53.1 -> **57.3** (+4.3); 0.29; 0.73 | 58.8 -> **62.6** (+3.8); 0.34; 0.87 |
| +3% | -3% | 5 | 53.6 -> **58.2** (+4.7); 0.18; 0.83 | 59.2 -> **63.3** (+4.1); 0.25; 1.12 | 62.3 -> **66.0** (+3.7); 0.31; 1.41 |
| +3% | -3% | 10 | 58.7 -> **63.2** (+4.5); 0.17; 1.59 | 60.9 -> **65.0** (+4.1); 0.24; 2.26 | 62.9 -> **66.6** (+3.7); 0.31; 2.93 |
| +3% | -5% | 1 | 13.2 -> **16.8** (+3.6); 0.78; 0.43 | 22.8 -> **27.4** (+4.6); 0.85; 0.46 | 31.8 -> **36.7** (+4.8); 0.88; 0.49 |
| +3% | -5% | 2 | 32.8 -> **37.4** (+4.7); 0.31; 0.49 | 44.4 -> **48.8** (+4.4); 0.36; 0.56 | 52.9 -> **56.9** (+4.0); 0.40; 0.62 |
| +3% | -5% | 3 | 44.1 -> **48.7** (+4.6); 0.22; 0.57 | 54.7 -> **58.7** (+3.9); 0.26; 0.67 | 61.5 -> **65.1** (+3.5); 0.31; 0.80 |
| +3% | -5% | 5 | 56.0 -> **60.3** (+4.2); 0.16; 0.74 | 63.6 -> **67.2** (+3.6); 0.20; 0.93 | 67.7 -> **71.0** (+3.3); 0.27; 1.21 |
| +3% | -5% | 10 | 65.2 -> **69.1** (+3.9); 0.13; 1.28 | 68.1 -> **71.6** (+3.4); 0.18; 1.75 | 69.7 -> **72.9** (+3.2); 0.25; 2.41 |
| +3% | -7% | 1 | 13.2 -> **16.8** (+3.6); 0.78; 0.43 | 22.8 -> **27.4** (+4.6); 0.85; 0.46 | 31.8 -> **36.7** (+4.8); 0.88; 0.49 |
| +3% | -7% | 2 | 32.8 -> **37.4** (+4.7); 0.31; 0.49 | 44.4 -> **48.8** (+4.4); 0.36; 0.55 | 53.1 -> **57.0** (+3.9); 0.39; 0.61 |
| +3% | -7% | 3 | 44.2 -> **48.7** (+4.5); 0.22; 0.56 | 55.1 -> **58.9** (+3.8); 0.26; 0.65 | 62.3 -> **65.7** (+3.4); 0.30; 0.76 |
| +3% | -7% | 5 | 56.6 -> **60.5** (+4.0); 0.15; 0.70 | 65.1 -> **68.4** (+3.3); 0.19; 0.85 | 70.0 -> **73.0** (+3.0); 0.24; 1.08 |
| +3% | -7% | 10 | 67.9 -> **71.4** (+3.5); 0.12; 1.11 | 72.2 -> **75.1** (+3.0); 0.16; 1.49 | 74.0 -> **76.8** (+2.8); 0.21; 2.03 |
| +3% | none | 1 | 13.2 -> **16.8** (+3.6); 0.78; 0.43 | 22.8 -> **27.4** (+4.6); 0.85; 0.46 | 31.8 -> **36.7** (+4.8); 0.88; 0.49 |
| +3% | none | 2 | 32.8 -> **37.4** (+4.7); 0.31; 0.48 | 44.5 -> **48.8** (+4.4); 0.35; 0.55 | 53.1 -> **57.0** (+3.9); 0.39; 0.60 |
| +3% | none | 3 | 44.2 -> **48.7** (+4.4); 0.22; 0.55 | 55.2 -> **58.9** (+3.7); 0.25; 0.64 | 62.6 -> **65.8** (+3.2); 0.28; 0.73 |
| +3% | none | 5 | 56.7 -> **60.5** (+3.8); 0.15; 0.66 | 65.7 -> **68.7** (+2.9); 0.17; 0.77 | 71.5 -> **74.0** (+2.5); 0.20; 0.89 |
| +3% | none | 10 | 69.4 -> **72.2** (+2.8); 0.09; 0.90 | 76.0 -> **78.1** (+2.1); 0.11; 1.03 | 80.0 -> **81.8** (+1.8); 0.13; 1.26 |
| +4% | -3% | 1 | 6.6 -> **8.3** (+1.6); 0.75; 0.41 | 13.2 -> **15.8** (+2.6); 0.79; 0.43 | 20.6 -> **23.7** (+3.1); 0.80; 0.44 |
| +4% | -3% | 2 | 21.3 -> **24.7** (+3.4); 0.29; 0.45 | 32.3 -> **35.9** (+3.6); 0.32; 0.50 | 40.9 -> **44.4** (+3.4); 0.36; 0.55 |
| +4% | -3% | 3 | 32.0 -> **35.8** (+3.8); 0.21; 0.53 | 42.7 -> **46.3** (+3.6); 0.24; 0.61 | 49.6 -> **53.0** (+3.3); 0.28; 0.71 |
| +4% | -3% | 5 | 43.7 -> **47.7** (+4.0); 0.15; 0.70 | 51.2 -> **54.8** (+3.6); 0.20; 0.90 | 55.1 -> **58.4** (+3.3); 0.24; 1.11 |
| +4% | -3% | 10 | 51.5 -> **55.6** (+4.0); 0.13; 1.26 | 54.4 -> **58.0** (+3.6); 0.18; 1.76 | 56.4 -> **59.6** (+3.2); 0.24; 2.26 |
| +4% | -5% | 1 | 6.6 -> **8.3** (+1.6); 0.75; 0.41 | 13.2 -> **15.8** (+2.6); 0.79; 0.43 | 20.6 -> **23.7** (+3.1); 0.80; 0.44 |
| +4% | -5% | 2 | 21.4 -> **24.7** (+3.3); 0.29; 0.44 | 32.7 -> **36.2** (+3.5); 0.31; 0.49 | 41.7 -> **45.0** (+3.3); 0.34; 0.53 |
| +4% | -5% | 3 | 32.4 -> **36.1** (+3.6); 0.20; 0.50 | 44.0 -> **47.3** (+3.4); 0.22; 0.57 | 51.9 -> **55.0** (+3.1); 0.26; 0.65 |
| +4% | -5% | 5 | 45.6 -> **49.2** (+3.6); 0.14; 0.63 | 54.9 -> **58.1** (+3.2); 0.17; 0.76 | 60.1 -> **63.1** (+3.0); 0.21; 0.95 |
| +4% | -5% | 10 | 57.5 -> **61.1** (+3.6); 0.11; 1.03 | 61.7 -> **64.8** (+3.1); 0.14; 1.37 | 63.6 -> **66.5** (+2.9); 0.19; 1.84 |
| +4% | -7% | 1 | 6.6 -> **8.3** (+1.6); 0.75; 0.41 | 13.2 -> **15.8** (+2.6); 0.79; 0.43 | 20.6 -> **23.7** (+3.1); 0.80; 0.44 |
| +4% | -7% | 2 | 21.4 -> **24.7** (+3.3); 0.29; 0.44 | 32.7 -> **36.2** (+3.4); 0.31; 0.48 | 41.8 -> **45.1** (+3.3); 0.34; 0.53 |
| +4% | -7% | 3 | 32.5 -> **36.1** (+3.6); 0.19; 0.49 | 44.2 -> **47.5** (+3.3); 0.22; 0.55 | 52.5 -> **55.5** (+3.0); 0.25; 0.63 |
| +4% | -7% | 5 | 46.0 -> **49.4** (+3.4); 0.13; 0.59 | 56.1 -> **59.1** (+3.0); 0.15; 0.70 | 62.3 -> **65.0** (+2.7); 0.19; 0.85 |
| +4% | -7% | 10 | 59.9 -> **63.1** (+3.2); 0.09; 0.90 | 65.7 -> **68.4** (+2.7); 0.12; 1.16 | 68.1 -> **70.7** (+2.5); 0.16; 1.55 |
| +4% | none | 1 | 6.6 -> **8.3** (+1.6); 0.75; 0.41 | 13.2 -> **15.8** (+2.6); 0.79; 0.43 | 20.6 -> **23.7** (+3.1); 0.80; 0.44 |
| +4% | none | 2 | 21.4 -> **24.7** (+3.3); 0.29; 0.44 | 32.8 -> **36.2** (+3.4); 0.31; 0.48 | 41.9 -> **45.1** (+3.2); 0.34; 0.52 |
| +4% | none | 3 | 32.5 -> **36.0** (+3.5); 0.19; 0.49 | 44.3 -> **47.5** (+3.2); 0.21; 0.54 | 52.8 -> **55.6** (+2.9); 0.24; 0.60 |
| +4% | none | 5 | 46.1 -> **49.4** (+3.3); 0.13; 0.57 | 56.7 -> **59.4** (+2.7); 0.14; 0.64 | 63.7 -> **66.0** (+2.3); 0.16; 0.72 |
| +4% | none | 10 | 61.1 -> **63.8** (+2.7); 0.08; 0.75 | 69.3 -> **71.3** (+2.0); 0.09; 0.84 | 74.3 -> **76.0** (+1.7); 0.10; 0.98 |
| +5% | -3% | 1 | 3.6 -> **4.4** (+0.8); 0.74; 0.40 | 7.8 -> **9.3** (+1.5); 0.76; 0.42 | 13.4 -> **15.3** (+2.0); 0.76; 0.42 |
| +5% | -3% | 2 | 13.8 -> **16.1** (+2.3); 0.28; 0.43 | 23.6 -> **26.4** (+2.8); 0.30; 0.47 | 32.2 -> **35.0** (+2.8); 0.32; 0.50 |
| +5% | -3% | 3 | 23.2 -> **26.1** (+2.9); 0.19; 0.49 | 34.0 -> **37.1** (+3.1); 0.22; 0.55 | 41.8 -> **44.7** (+2.9); 0.24; 0.61 |
| +5% | -3% | 5 | 35.2 -> **38.7** (+3.4); 0.14; 0.62 | 44.1 -> **47.3** (+3.3); 0.17; 0.78 | 49.0 -> **51.9** (+2.9); 0.20; 0.93 |
| +5% | -3% | 10 | 45.4 -> **49.0** (+3.6); 0.11; 1.06 | 49.0 -> **52.4** (+3.3); 0.15; 1.48 | 51.2 -> **54.2** (+2.9); 0.19; 1.86 |
| +5% | -5% | 1 | 3.6 -> **4.4** (+0.8); 0.74; 0.40 | 7.8 -> **9.3** (+1.5); 0.76; 0.42 | 13.4 -> **15.3** (+2.0); 0.76; 0.42 |
| +5% | -5% | 2 | 13.9 -> **16.1** (+2.2); 0.27; 0.42 | 23.9 -> **26.5** (+2.7); 0.29; 0.45 | 32.7 -> **35.4** (+2.7); 0.31; 0.48 |
| +5% | -5% | 3 | 23.5 -> **26.3** (+2.8); 0.18; 0.47 | 35.0 -> **37.8** (+2.9); 0.20; 0.51 | 43.7 -> **46.3** (+2.7); 0.22; 0.57 |
| +5% | -5% | 5 | 36.6 -> **39.8** (+3.1); 0.12; 0.56 | 47.2 -> **50.1** (+2.9); 0.15; 0.67 | 53.5 -> **56.2** (+2.7); 0.18; 0.81 |
| +5% | -5% | 10 | 50.6 -> **53.8** (+3.2); 0.09; 0.88 | 56.0 -> **58.9** (+2.9); 0.12; 1.16 | 58.5 -> **61.1** (+2.6); 0.16; 1.51 |
| +5% | -7% | 1 | 3.6 -> **4.4** (+0.8); 0.74; 0.40 | 7.8 -> **9.3** (+1.5); 0.76; 0.42 | 13.4 -> **15.3** (+2.0); 0.76; 0.42 |
| +5% | -7% | 2 | 13.9 -> **16.1** (+2.2); 0.27; 0.42 | 23.9 -> **26.6** (+2.7); 0.29; 0.45 | 32.8 -> **35.5** (+2.7); 0.31; 0.48 |
| +5% | -7% | 3 | 23.5 -> **26.3** (+2.8); 0.18; 0.46 | 35.2 -> **38.0** (+2.8); 0.20; 0.50 | 44.2 -> **46.7** (+2.6); 0.21; 0.55 |
| +5% | -7% | 5 | 36.9 -> **39.9** (+3.0); 0.12; 0.53 | 48.2 -> **50.9** (+2.7); 0.14; 0.62 | 55.4 -> **57.8** (+2.5); 0.16; 0.73 |
| +5% | -7% | 10 | 52.6 -> **55.5** (+2.9); 0.08; 0.78 | 59.7 -> **62.3** (+2.6); 0.10; 0.99 | 63.0 -> **65.4** (+2.3); 0.13; 1.28 |
| +5% | none | 1 | 3.6 -> **4.4** (+0.8); 0.74; 0.40 | 7.8 -> **9.3** (+1.5); 0.76; 0.42 | 13.4 -> **15.3** (+2.0); 0.76; 0.42 |
| +5% | none | 2 | 13.9 -> **16.1** (+2.2); 0.27; 0.42 | 23.9 -> **26.6** (+2.7); 0.29; 0.45 | 32.9 -> **35.5** (+2.7); 0.30; 0.47 |
| +5% | none | 3 | 23.5 -> **26.3** (+2.7); 0.18; 0.45 | 35.2 -> **38.0** (+2.7); 0.19; 0.49 | 44.4 -> **46.8** (+2.5); 0.21; 0.53 |
| +5% | none | 5 | 37.0 -> **39.8** (+2.8); 0.11; 0.51 | 48.6 -> **51.1** (+2.5); 0.13; 0.57 | 56.6 -> **58.7** (+2.1); 0.14; 0.62 |
| +5% | none | 10 | 53.6 -> **56.1** (+2.5); 0.07; 0.66 | 63.0 -> **64.9** (+2.0); 0.08; 0.74 | 69.0 -> **70.6** (+1.5); 0.09; 0.81 |

How to read one row: +4% / close stop -5% / N = 3 at 4% vol. A placebo with no edge hits the target in 44.0% of trades. The system breaks even at 0.40% cost when the hit rate is 47.3% (and the losing exits improve accordingly), which corresponds to a drift of 0.22% per day or a mean uncapped 3-session forward return of 0.57%.

### 4.2 Intraday stops (flagged variant, c = 0.40%)

Same cell format.

| T | stop (intraday) | N | vol 3% | vol 4% | vol 5% |
|---|---|---|---|---|---|
| +3% | -2% | 1 | 12.1 -> **16.2** (+4.0); 0.89; 0.49 | 20.2 -> **25.8** (+5.6); 1.06; 0.58 | 26.8 -> **33.5** (+6.7); 1.28; 0.70 |
| +3% | -2% | 2 | 28.8 -> **35.0** (+6.2); 0.43; 0.67 | 35.3 -> **42.0** (+6.7); 0.60; 0.93 | 38.1 -> **45.0** (+6.9); 0.83; 1.29 |
| +3% | -2% | 3 | 35.9 -> **42.6** (+6.7); 0.36; 0.93 | 39.1 -> **45.8** (+6.7); 0.55; 1.39 | 39.8 -> **46.6** (+6.8); 0.79; 2.02 |
| +3% | -2% | 5 | 39.8 -> **46.7** (+6.9); 0.33; 1.52 | 40.2 -> **47.0** (+6.7); 0.53; 2.42 | 40.1 -> **46.8** (+6.8); 0.79; 3.58 |
| +3% | -3% | 1 | 12.8 -> **16.5** (+3.8); 0.82; 0.45 | 21.8 -> **26.7** (+5.0); 0.93; 0.51 | 29.6 -> **35.3** (+5.7); 1.06; 0.59 |
| +3% | -3% | 2 | 31.3 -> **36.7** (+5.4); 0.37; 0.57 | 40.4 -> **46.1** (+5.7); 0.48; 0.75 | 45.4 -> **51.1** (+5.7); 0.62; 0.96 |
| +3% | -3% | 3 | 40.7 -> **46.5** (+5.8); 0.29; 0.74 | 46.7 -> **52.4** (+5.7); 0.41; 1.05 | 48.9 -> **54.5** (+5.6); 0.56; 1.44 |
| +3% | -3% | 5 | 47.6 -> **53.5** (+5.9); 0.25; 1.13 | 49.5 -> **55.3** (+5.7); 0.39; 1.77 | 49.9 -> **55.5** (+5.6); 0.55; 2.51 |
| +3% | -5% | 1 | 13.1 -> **16.7** (+3.6); 0.79; 0.44 | 22.6 -> **27.2** (+4.7); 0.86; 0.47 | 31.3 -> **36.4** (+5.1); 0.93; 0.51 |
| +3% | -5% | 2 | 32.5 -> **37.4** (+4.9); 0.33; 0.51 | 43.5 -> **48.4** (+4.8); 0.40; 0.61 | 51.1 -> **55.6** (+4.5); 0.46; 0.72 |
| +3% | -5% | 3 | 43.5 -> **48.5** (+5.0); 0.24; 0.62 | 52.8 -> **57.5** (+4.6); 0.31; 0.80 | 57.9 -> **62.2** (+4.3); 0.39; 1.00 |
| +3% | -5% | 5 | 54.2 -> **59.0** (+4.8); 0.19; 0.85 | 59.4 -> **63.9** (+4.5); 0.27; 1.23 | 61.3 -> **65.5** (+4.2); 0.36; 1.66 |
| +4% | -2% | 1 | 5.9 -> **7.8** (+1.8); 0.84; 0.46 | 11.4 -> **14.6** (+3.2); 0.97; 0.54 | 17.0 -> **21.2** (+4.2); 1.14; 0.63 |
| +4% | -2% | 2 | 18.8 -> **23.1** (+4.3); 0.39; 0.60 | 25.9 -> **31.1** (+5.2); 0.51; 0.79 | 29.9 -> **35.3** (+5.4); 0.68; 1.05 |
| +4% | -2% | 3 | 26.5 -> **31.8** (+5.3); 0.31; 0.79 | 31.3 -> **36.9** (+5.5); 0.44; 1.12 | 32.8 -> **38.4** (+5.6); 0.62; 1.58 |
| +4% | -2% | 5 | 32.4 -> **38.2** (+5.7); 0.27; 1.22 | 33.7 -> **39.4** (+5.7); 0.42; 1.90 | 33.6 -> **39.2** (+5.6); 0.61; 2.77 |
| +4% | -3% | 1 | 6.3 -> **8.0** (+1.7); 0.78; 0.43 | 12.4 -> **15.3** (+2.9); 0.86; 0.47 | 18.9 -> **22.5** (+3.6); 0.96; 0.53 |
| +4% | -3% | 2 | 20.4 -> **24.2** (+3.8); 0.33; 0.51 | 29.7 -> **34.1** (+4.4); 0.41; 0.64 | 35.7 -> **40.3** (+4.6); 0.51; 0.80 |
| +4% | -3% | 3 | 30.0 -> **34.5** (+4.6); 0.25; 0.64 | 37.6 -> **42.3** (+4.8); 0.34; 0.86 | 40.9 -> **45.6** (+4.7); 0.45; 1.14 |
| +4% | -3% | 5 | 38.9 -> **43.8** (+4.9); 0.20; 0.92 | 42.2 -> **47.1** (+4.9); 0.31; 1.39 | 42.9 -> **47.7** (+4.7); 0.43; 1.95 |
| +4% | -5% | 1 | 6.5 -> **8.2** (+1.7); 0.76; 0.42 | 13.0 -> **15.7** (+2.7); 0.80; 0.44 | 20.1 -> **23.4** (+3.3); 0.84; 0.46 |
| +4% | -5% | 2 | 21.2 -> **24.6** (+3.4); 0.30; 0.46 | 32.0 -> **35.8** (+3.8); 0.35; 0.54 | 40.2 -> **43.9** (+3.7); 0.40; 0.61 |
| +4% | -5% | 3 | 31.9 -> **35.9** (+3.9); 0.21; 0.54 | 42.4 -> **46.4** (+3.9); 0.26; 0.66 | 48.7 -> **52.4** (+3.7); 0.32; 0.82 |
| +4% | -5% | 5 | 44.1 -> **48.2** (+4.1); 0.16; 0.72 | 51.1 -> **55.1** (+4.0); 0.22; 0.98 | 53.9 -> **57.6** (+3.7); 0.29; 1.30 |
| +5% | -2% | 1 | 3.1 -> **4.0** (+0.9); 0.83; 0.46 | 6.6 -> **8.4** (+1.8); 0.94; 0.52 | 10.8 -> **13.4** (+2.6); 1.07; 0.59 |
| +5% | -2% | 2 | 12.1 -> **15.0** (+2.9); 0.37; 0.57 | 18.9 -> **22.9** (+3.9); 0.46; 0.72 | 23.4 -> **27.8** (+4.4); 0.59; 0.92 |
| +5% | -2% | 3 | 19.3 -> **23.3** (+4.1); 0.28; 0.72 | 25.1 -> **29.7** (+4.6); 0.38; 0.97 | 27.5 -> **32.2** (+4.7); 0.52; 1.33 |
| +5% | -2% | 5 | 26.4 -> **31.2** (+4.8); 0.23; 1.06 | 28.8 -> **33.7** (+4.9); 0.35; 1.59 | 29.1 -> **33.9** (+4.8); 0.50; 2.28 |
| +5% | -3% | 1 | 3.3 -> **4.2** (+0.8); 0.77; 0.42 | 7.2 -> **8.9** (+1.6); 0.83; 0.46 | 12.0 -> **14.4** (+2.3); 0.90; 0.50 |
| +5% | -3% | 2 | 13.2 -> **15.7** (+2.5); 0.32; 0.49 | 21.6 -> **25.0** (+3.4); 0.38; 0.59 | 28.0 -> **31.7** (+3.7); 0.45; 0.70 |
| +5% | -3% | 3 | 21.7 -> **25.2** (+3.5); 0.23; 0.59 | 30.0 -> **34.0** (+4.0); 0.30; 0.76 | 34.4 -> **38.4** (+4.0); 0.38; 0.96 |
| +5% | -3% | 5 | 31.5 -> **35.7** (+4.2); 0.18; 0.81 | 36.2 -> **40.6** (+4.4); 0.26; 1.18 | 37.6 -> **41.7** (+4.1); 0.35; 1.60 |
| +5% | -5% | 1 | 3.5 -> **4.3** (+0.8); 0.74; 0.41 | 7.7 -> **9.2** (+1.5); 0.78; 0.43 | 13.0 -> **15.1** (+2.1); 0.80; 0.44 |
| +5% | -5% | 2 | 13.7 -> **16.0** (+2.3); 0.28; 0.44 | 23.3 -> **26.3** (+2.9); 0.32; 0.50 | 31.5 -> **34.5** (+3.0); 0.35; 0.55 |
| +5% | -5% | 3 | 23.1 -> **26.1** (+3.0); 0.20; 0.50 | 33.7 -> **37.1** (+3.3); 0.23; 0.60 | 40.9 -> **44.1** (+3.2); 0.27; 0.70 |
| +5% | -5% | 5 | 35.5 -> **39.0** (+3.5); 0.14; 0.64 | 43.9 -> **47.5** (+3.5); 0.19; 0.85 | 47.7 -> **51.1** (+3.3); 0.24; 1.08 |

A -2% intraday stop at 4-5% vol needs 0.35-0.83% drift per day for N >= 2: about 1.6 to 3 times the close-stop requirement, because the average trade lasts about one session and the cost is paid on every one of them.

### 4.3 Cost sensitivity and front-loaded bounces

Table 4.3a: win rate needed (%) and breakeven drift (% per day) at the three cost levels.

| structure | vol | c=0.25: win needed; drift %/day | c=0.40 | c=0.60 |
|---|---|---|---|---|
| +3% / -5% close / N=2 (null 32.8) | 3% | 35.6; 0.19 | 37.4; 0.31 | 40.0; 0.48 |
| +3% / -5% close / N=2 (null 44.4) | 4% | 47.1; 0.22 | 48.8; 0.36 | 51.2; 0.55 |
| +3% / -5% close / N=2 (null 52.9) | 5% | 55.3; 0.24 | 56.9; 0.40 | 59.0; 0.62 |
| +3% / -5% close / N=3 (null 44.1) | 3% | 47.0; 0.14 | 48.7; 0.22 | 51.2; 0.34 |
| +3% / -5% close / N=3 (null 54.7) | 4% | 57.1; 0.16 | 58.7; 0.26 | 60.7; 0.40 |
| +3% / -5% close / N=3 (null 61.5) | 5% | 63.7; 0.19 | 65.1; 0.31 | 66.9; 0.48 |
| +4% / -5% close / N=2 (null 21.4) | 3% | 23.4; 0.18 | 24.7; 0.29 | 26.6; 0.43 |
| +4% / -5% close / N=2 (null 32.7) | 4% | 34.8; 0.19 | 36.2; 0.31 | 38.1; 0.48 |
| +4% / -5% close / N=2 (null 41.7) | 5% | 43.7; 0.21 | 45.0; 0.34 | 46.8; 0.53 |
| +4% / -5% close / N=3 (null 32.4) | 3% | 34.7; 0.12 | 36.1; 0.20 | 38.1; 0.30 |
| +4% / -5% close / N=3 (null 44.0) | 4% | 46.0; 0.14 | 47.3; 0.22 | 49.2; 0.34 |
| +4% / -5% close / N=3 (null 51.9) | 5% | 53.8; 0.16 | 55.0; 0.26 | 56.7; 0.39 |
| +4% / -5% close / N=5 (null 45.6) | 3% | 47.9; 0.09 | 49.2; 0.14 | 51.1; 0.21 |
| +4% / -5% close / N=5 (null 54.9) | 4% | 56.9; 0.10 | 58.1; 0.17 | 59.8; 0.26 |
| +4% / -5% close / N=5 (null 60.1) | 5% | 62.0; 0.13 | 63.1; 0.21 | 64.6; 0.32 |
| +5% / -5% close / N=3 (null 23.5) | 3% | 25.2; 0.11 | 26.3; 0.18 | 27.8; 0.28 |
| +5% / -5% close / N=3 (null 35.0) | 4% | 36.7; 0.12 | 37.8; 0.20 | 39.4; 0.31 |
| +5% / -5% close / N=3 (null 43.7) | 5% | 45.3; 0.14 | 46.3; 0.22 | 47.8; 0.34 |
| +5% / -5% close / N=5 (null 36.6) | 3% | 38.6; 0.08 | 39.8; 0.12 | 41.4; 0.19 |
| +5% / -5% close / N=5 (null 47.2) | 4% | 48.9; 0.09 | 50.1; 0.15 | 51.6; 0.22 |
| +5% / -5% close / N=5 (null 53.5) | 5% | 55.1; 0.11 | 56.2; 0.18 | 57.6; 0.27 |
| +4% / none close / N=1 (null 6.6) | 3% | 7.6; 0.47 | 8.3; 0.75 | 9.3; 1.13 |
| +4% / none close / N=1 (null 13.2) | 4% | 14.8; 0.49 | 15.8; 0.79 | 17.4; 1.19 |
| +4% / none close / N=1 (null 20.6) | 5% | 22.5; 0.49 | 23.7; 0.80 | 25.5; 1.22 |
| +4% / -3% intraday / N=3 (null 30.0) | 3% | 32.8; 0.16 | 34.5; 0.25 | 36.9; 0.38 |
| +4% / -3% intraday / N=3 (null 37.6) | 4% | 40.5; 0.21 | 42.3; 0.34 | 44.8; 0.51 |
| +4% / -3% intraday / N=3 (null 40.9) | 5% | 43.8; 0.28 | 45.6; 0.45 | 48.1; 0.68 |

Required drift is almost exactly proportional to cost. A 0.20-point difference in round-trip cost moves the required hit rate by about 2 points, which is as large as a typical edge. Because the target exit is a passive limit sell (no spread paid) while stop and time exits are market or auction orders, winners plausibly cost less than losers; the backtest should charge slippage per exit type rather than one flat number, and should verify the 0.40% assumption against the tick size of the actual universe (one tick is roughly 0.05-0.25% of price on KRX depending on the price band; this is from memory and should be checked).

Table 4.3b: size of a bounce (% expected return, c = 0.40%) that makes the structure break even when the whole bounce arrives in session 1 / is spread evenly over sessions 1-2.

| T | stop (close) | N | vol 3%: one-session / two-session bounce | vol 4% | vol 5% |
|---|---|---|---|---|---|
| +3% | -5% | 1 | 0.43 / 1.22 | 0.46 / 1.31 | 0.49 / 1.37 |
| +3% | -5% | 2 | 0.43 / 0.49 | 0.46 / 0.56 | 0.49 / 0.62 |
| +3% | -5% | 3 | 0.43 / 0.50 | 0.46 / 0.56 | 0.50 / 0.63 |
| +3% | -5% | 5 | 0.43 / 0.50 | 0.46 / 0.55 | 0.50 / 0.64 |
| +3% | none | 1 | 0.43 / 1.22 | 0.46 / 1.31 | 0.49 / 1.37 |
| +3% | none | 2 | 0.43 / 0.48 | 0.46 / 0.55 | 0.49 / 0.60 |
| +3% | none | 3 | 0.43 / 0.49 | 0.46 / 0.55 | 0.49 / 0.61 |
| +3% | none | 5 | 0.43 / 0.49 | 0.45 / 0.54 | 0.49 / 0.61 |
| +4% | -5% | 1 | 0.41 / 1.17 | 0.43 / 1.22 | 0.44 / 1.24 |
| +4% | -5% | 2 | 0.41 / 0.44 | 0.43 / 0.49 | 0.44 / 0.53 |
| +4% | -5% | 3 | 0.42 / 0.46 | 0.43 / 0.49 | 0.45 / 0.54 |
| +4% | -5% | 5 | 0.42 / 0.46 | 0.42 / 0.48 | 0.45 / 0.54 |
| +4% | none | 1 | 0.41 / 1.17 | 0.43 / 1.22 | 0.44 / 1.24 |
| +4% | none | 2 | 0.41 / 0.44 | 0.43 / 0.48 | 0.44 / 0.52 |
| +4% | none | 3 | 0.42 / 0.45 | 0.43 / 0.48 | 0.44 / 0.52 |
| +4% | none | 5 | 0.42 / 0.45 | 0.42 / 0.48 | 0.43 / 0.51 |
| +5% | -5% | 1 | 0.40 / 1.14 | 0.42 / 1.18 | 0.42 / 1.17 |
| +5% | -5% | 2 | 0.40 / 0.42 | 0.41 / 0.45 | 0.42 / 0.48 |
| +5% | -5% | 3 | 0.41 / 0.43 | 0.41 / 0.45 | 0.42 / 0.48 |
| +5% | -5% | 5 | 0.42 / 0.44 | 0.41 / 0.45 | 0.42 / 0.49 |
| +5% | none | 1 | 0.40 / 1.14 | 0.42 / 1.18 | 0.42 / 1.17 |
| +5% | none | 2 | 0.40 / 0.42 | 0.41 / 0.45 | 0.42 / 0.47 |
| +5% | none | 3 | 0.41 / 0.43 | 0.41 / 0.45 | 0.41 / 0.47 |
| +5% | none | 5 | 0.41 / 0.43 | 0.41 / 0.45 | 0.41 / 0.46 |

- If the edge is a first-session bounce, it must average at least 0.40-0.50% (open to close, uncapped) to pay a 0.40% cost. Holding longer adds nothing in that case, and N only decides how much noise is carried.
- If the bounce takes two sessions, a same-day exit captures about a third of it (needs 1.1-1.4%), while N >= 2 needs 0.42-0.64%.
- In autocorrelation terms: a bounce of 0.45% after a one-day drop of D% is an autocorrelation of -0.45 / D on that subset. After a 5% drop that is -0.09, after a 10% drop -0.045. For N = 3 with a persistent pull (the constant-drift table) the cumulative reversal over three sessions must be about 0.5-0.65%, i.e. roughly 6-13% of a 5-8% prior drop must be given back on average.

Backtest-checkable statements, all for c = 0.40% and to be measured against a matched placebo (same stocks or same volatility bucket, same calendar days, no signal):
1. P(touch +4% within 3 sessions) must exceed the placebo by at least about 3.1-3.6 points (for example 47.3% against 44.0% at 4% vol, 36.1% against 32.4% at 3% vol), *and* the average return of non-target exits must not be worse than the placebo's.
2. P(touch +3% within 2 sessions): at least +4.0-4.7 points over placebo (48.8% against 44.4% at 4% vol).
3. P(touch +5% within 5 sessions): at least +2.7-3.1 points over placebo (50.1% against 47.2% at 4% vol).
4. The mean uncapped forward return from the entry open to the close of day N must exceed 0.49% (N = 2), 0.57% (N = 3), 0.76% (N = 5) for the +4% / -5% structure at 4% vol; the full grid is in table 4.1.
5. Simplest of all: mean net return per trade above zero with a t-statistic that survives clustering. The standard deviation of one trade is 4-6% (for example 5.1% for +4% / -5% close / N = 3 at 4% vol), so detecting a net edge of +0.20% per trade at two standard errors needs about 2,500 independent trades, and +0.40% about 650. Trades on the same day are not independent, so the effective requirement is higher. A handful of trades cannot validate any of these structures.

### 4.4 Does a stop add value? It depends on where the edge comes from

Gross expectancy per trade (%), +4% target, 4% daily vol, model D, 200,000 paths per mechanism. Three ways of having an edge: a constant drift for every trade; true mean reversion (log price pulled towards a fair value 2% above entry with a 3-day half-life); a mixed population where 75% of trades drift +0.45% per day and 25% drift -0.90% per day.

| edge mechanism | stop | intraday stop: N=2 / 3 / 5 / 10 | close stop: N=2 / 3 / 5 / 10 |
|---|---|---|---|
| homogeneous drift +0.25%/day | -2% | +0.20 / +0.23 / +0.24 / +0.25 | +0.29 / +0.38 / +0.44 / +0.45 |
| homogeneous drift +0.25%/day | -3% | +0.24 / +0.30 / +0.33 / +0.34 | +0.30 / +0.41 / +0.48 / +0.52 |
| homogeneous drift +0.25%/day | -5% | +0.29 / +0.38 / +0.46 / +0.50 | +0.31 / +0.44 / +0.56 / +0.64 |
| homogeneous drift +0.25%/day | -7% | +0.31 / +0.42 / +0.54 / +0.62 | +0.31 / +0.45 / +0.61 / +0.75 |
| homogeneous drift +0.25%/day | -10% | +0.31 / +0.45 / +0.61 / +0.79 | +0.32 / +0.46 / +0.65 / +0.87 |
| homogeneous drift +0.25%/day | none | +0.32 / +0.46 / +0.67 / +1.02 | +0.32 / +0.46 / +0.67 / +1.02 |
| mean reversion to +2% (half-life 3d) | -2% | +0.27 / +0.30 / +0.31 / +0.32 | +0.62 / +0.85 / +1.02 / +1.08 |
| mean reversion to +2% (half-life 3d) | -3% | +0.39 / +0.47 / +0.52 / +0.53 | +0.66 / +0.95 / +1.21 / +1.34 |
| mean reversion to +2% (half-life 3d) | -5% | +0.55 / +0.76 / +0.95 / +1.06 | +0.70 / +1.07 / +1.53 / +1.90 |
| mean reversion to +2% (half-life 3d) | -7% | +0.64 / +0.95 / +1.32 / +1.63 | +0.71 / +1.13 / +1.74 / +2.38 |
| mean reversion to +2% (half-life 3d) | -10% | +0.69 / +1.09 / +1.68 / +2.38 | +0.72 / +1.17 / +1.89 / +2.86 |
| mean reversion to +2% (half-life 3d) | none | +0.72 / +1.19 / +2.01 / +3.34 | +0.72 / +1.19 / +2.01 / +3.34 |
| 75% bounce (+0.45%/d) / 25% broken (-0.90%/d) | -2% | +0.09 / +0.11 / +0.12 / +0.13 | +0.12 / +0.16 / +0.18 / +0.19 |
| 75% bounce (+0.45%/d) / 25% broken (-0.90%/d) | -3% | +0.11 / +0.15 / +0.16 / +0.17 | +0.12 / +0.16 / +0.19 / +0.21 |
| 75% bounce (+0.45%/d) / 25% broken (-0.90%/d) | -5% | +0.12 / +0.17 / +0.20 / +0.22 | +0.12 / +0.15 / +0.19 / +0.22 |
| 75% bounce (+0.45%/d) / 25% broken (-0.90%/d) | -7% | +0.12 / +0.16 / +0.20 / +0.23 | +0.12 / +0.15 / +0.17 / +0.21 |
| 75% bounce (+0.45%/d) / 25% broken (-0.90%/d) | -10% | +0.12 / +0.15 / +0.19 / +0.23 | +0.12 / +0.15 / +0.16 / +0.17 |
| 75% bounce (+0.45%/d) / 25% broken (-0.90%/d) | none | +0.12 / +0.15 / +0.14 / +0.01 | +0.12 / +0.15 / +0.14 / +0.01 |

- Homogeneous drift and mean reversion: every stop lowers expectancy. A -2% intraday stop keeps only 15-50% of the no-stop edge at N = 3-5; a -5% close stop keeps 76-96%. Under mean reversion the stop sells exactly the positions with the highest expected return.
- Mixed population: stops help modestly once N >= 5, the best level is moderate (about -3 to -7% close-based), and with N <= 3 the time exit already does the job (the rows are flat).
- A fixed target with no stop and N = 10 in a mixed population earns nothing (+0.01%) although the average drift is positive: the target removes the winners early and the capital stays in the losers. A capped upside requires a bounded holding time.
- The diagnostic a backtest can run: among trades whose close on day k is below entry by X%, is the mean return from the next open to the planned exit negative (a stop helps) or positive (a stop hurts)? That one conditional mean decides the stop question; the level of the stop should not be tuned on anything else.

## 5. Which regions are hopeless, which are plausible

### 5.1 Target versus daily range

Table 5.1 (model D, c = 0.40%, close-based -5% stop for the last four columns): no-edge win rate, sessions held, breakeven drift, the same drift divided by daily vol (the standardised edge needed per day), and the win-rate uplift at breakeven.

| vol | T | N | null win (no stop) | null win (close stop -5%) | sessions held | req. drift %/day c=0.40 | req. drift / vol | req. win uplift pp |
|---|---|---|---|---|---|---|---|---|
| 2% | +3% | 1 | 4.7 | 4.7 | 1.00 | 0.75 | 0.374 | 1.8 |
| 3% | +3% | 1 | 13.2 | 13.2 | 1.00 | 0.78 | 0.261 | 3.6 |
| 4% | +3% | 1 | 22.8 | 22.8 | 1.00 | 0.85 | 0.211 | 4.6 |
| 5% | +3% | 1 | 31.8 | 31.8 | 1.00 | 0.88 | 0.177 | 4.8 |
| 6% | +3% | 1 | 39.3 | 39.3 | 1.00 | 0.99 | 0.166 | 5.0 |
| 2% | +3% | 2 | 17.1 | 17.1 | 1.95 | 0.29 | 0.143 | 4.3 |
| 3% | +3% | 2 | 32.8 | 32.8 | 1.87 | 0.31 | 0.105 | 4.7 |
| 4% | +3% | 2 | 44.5 | 44.4 | 1.77 | 0.36 | 0.090 | 4.4 |
| 5% | +3% | 2 | 53.1 | 52.9 | 1.68 | 0.40 | 0.080 | 4.0 |
| 6% | +3% | 2 | 59.4 | 58.9 | 1.61 | 0.47 | 0.078 | 3.7 |
| 2% | +3% | 3 | 27.5 | 27.5 | 2.78 | 0.19 | 0.094 | 4.9 |
| 3% | +3% | 3 | 44.2 | 44.1 | 2.53 | 0.22 | 0.074 | 4.6 |
| 4% | +3% | 3 | 55.2 | 54.7 | 2.29 | 0.26 | 0.066 | 3.9 |
| 5% | +3% | 3 | 62.6 | 61.5 | 2.10 | 0.31 | 0.062 | 3.5 |
| 6% | +3% | 3 | 67.8 | 65.8 | 1.94 | 0.38 | 0.063 | 3.3 |
| 2% | +3% | 5 | 41.3 | 41.2 | 4.07 | 0.12 | 0.062 | 4.9 |
| 3% | +3% | 5 | 56.7 | 56.0 | 3.37 | 0.16 | 0.054 | 4.2 |
| 4% | +3% | 5 | 65.7 | 63.6 | 2.83 | 0.20 | 0.051 | 3.6 |
| 5% | +3% | 5 | 71.5 | 67.7 | 2.43 | 0.27 | 0.053 | 3.3 |
| 6% | +3% | 5 | 75.5 | 69.9 | 2.15 | 0.34 | 0.057 | 3.1 |
| 2% | +4% | 1 | 2.0 | 2.0 | 1.00 | 0.74 | 0.368 | 0.7 |
| 3% | +4% | 1 | 6.6 | 6.6 | 1.00 | 0.75 | 0.250 | 1.6 |
| 4% | +4% | 1 | 13.2 | 13.2 | 1.00 | 0.79 | 0.196 | 2.6 |
| 5% | +4% | 1 | 20.6 | 20.6 | 1.00 | 0.80 | 0.160 | 3.1 |
| 6% | +4% | 1 | 27.4 | 27.4 | 1.00 | 0.88 | 0.147 | 3.5 |
| 2% | +4% | 2 | 8.9 | 8.9 | 1.98 | 0.27 | 0.136 | 2.3 |
| 3% | +4% | 2 | 21.4 | 21.4 | 1.93 | 0.29 | 0.096 | 3.3 |
| 4% | +4% | 2 | 32.8 | 32.7 | 1.87 | 0.31 | 0.079 | 3.5 |
| 5% | +4% | 2 | 41.9 | 41.7 | 1.79 | 0.34 | 0.069 | 3.3 |
| 6% | +4% | 2 | 49.0 | 48.6 | 1.73 | 0.39 | 0.066 | 3.2 |
| 2% | +4% | 3 | 16.5 | 16.5 | 2.89 | 0.17 | 0.087 | 3.2 |
| 3% | +4% | 3 | 32.5 | 32.4 | 2.70 | 0.20 | 0.066 | 3.6 |
| 4% | +4% | 3 | 44.3 | 44.0 | 2.51 | 0.22 | 0.056 | 3.4 |
| 5% | +4% | 3 | 52.8 | 51.9 | 2.32 | 0.26 | 0.051 | 3.1 |
| 6% | +4% | 3 | 58.9 | 57.2 | 2.16 | 0.31 | 0.051 | 3.0 |
| 2% | +4% | 5 | 29.2 | 29.2 | 4.41 | 0.11 | 0.055 | 3.8 |
| 3% | +4% | 5 | 46.1 | 45.6 | 3.77 | 0.14 | 0.046 | 3.6 |
| 4% | +4% | 5 | 56.7 | 54.9 | 3.22 | 0.17 | 0.042 | 3.2 |
| 5% | +4% | 5 | 63.7 | 60.1 | 2.79 | 0.21 | 0.042 | 3.0 |
| 6% | +4% | 5 | 68.6 | 63.1 | 2.47 | 0.26 | 0.044 | 2.8 |
| 2% | +5% | 1 | 0.9 | 0.9 | 1.00 | 0.73 | 0.366 | 0.3 |
| 3% | +5% | 1 | 3.6 | 3.6 | 1.00 | 0.74 | 0.245 | 0.8 |
| 4% | +5% | 1 | 7.8 | 7.8 | 1.00 | 0.76 | 0.189 | 1.5 |
| 5% | +5% | 1 | 13.4 | 13.4 | 1.00 | 0.76 | 0.151 | 2.0 |
| 6% | +5% | 1 | 19.0 | 19.0 | 1.00 | 0.82 | 0.137 | 2.4 |
| 2% | +5% | 2 | 4.7 | 4.7 | 1.99 | 0.27 | 0.133 | 1.1 |
| 3% | +5% | 2 | 13.9 | 13.9 | 1.96 | 0.27 | 0.091 | 2.2 |
| 4% | +5% | 2 | 23.9 | 23.9 | 1.92 | 0.29 | 0.073 | 2.7 |
| 5% | +5% | 2 | 32.9 | 32.7 | 1.87 | 0.31 | 0.062 | 2.7 |
| 6% | +5% | 2 | 40.2 | 39.8 | 1.81 | 0.35 | 0.058 | 2.7 |
| 2% | +5% | 3 | 9.9 | 9.9 | 2.94 | 0.17 | 0.084 | 2.0 |
| 3% | +5% | 3 | 23.5 | 23.5 | 2.81 | 0.18 | 0.061 | 2.8 |
| 4% | +5% | 3 | 35.2 | 35.0 | 2.65 | 0.20 | 0.050 | 2.9 |
| 5% | +5% | 3 | 44.4 | 43.7 | 2.48 | 0.22 | 0.045 | 2.7 |
| 6% | +5% | 3 | 51.1 | 49.6 | 2.32 | 0.27 | 0.045 | 2.7 |
| 2% | +5% | 5 | 20.2 | 20.2 | 4.61 | 0.10 | 0.051 | 2.8 |
| 3% | +5% | 5 | 37.0 | 36.6 | 4.05 | 0.12 | 0.041 | 3.1 |
| 4% | +5% | 5 | 48.6 | 47.2 | 3.52 | 0.15 | 0.037 | 2.9 |
| 5% | +5% | 5 | 56.6 | 53.5 | 3.09 | 0.18 | 0.035 | 2.7 |
| 6% | +5% | 5 | 62.2 | 57.2 | 2.74 | 0.22 | 0.037 | 2.6 |

- **A +4% target on a 2% vol stock** is touched within 3 sessions in 16.5% of no-edge trades and within 5 sessions in 29%. Four trades in five (N = 3) end at the time exit with an average result of -0.85%: the rule is a 3-day hold with a rarely used cap. The standardised edge needed (drift / vol) is 0.087 per day.
- **The same target on a 4-5% vol stock** is touched in 44-53% (N = 3) and 57-64% (N = 5) of no-edge trades, the trade lasts 2.3-2.5 sessions, and the standardised edge needed falls to 0.051-0.056 per day. In absolute terms the faster turnover raises the drift needed per day (0.22-0.26% against 0.17%), but edges from overreaction scale with volatility, so the high-volatility stock is the easier case. At 6% vol the gain stops (drift / vol flattens at about 0.05 and tails, limit moves and slippage grow).
- Rule of thumb from the grid: the no-edge hit rate is about 40% when **T is about 0.7 x daily vol x sqrt(N - 0.45)**, i.e. T roughly 0.9 x ATR for N = 3 in this model. +3% suits 2.7% vol (N = 3) or 3.6% (N = 2); +4% suits 3.6% (N = 3) or 2.6% (N = 5); +5% suits 4.5% (N = 3) or 3.3% (N = 5). Below those volatilities the target is decorative; far above them (hit rate above 60% with no edge) the trade is over in a session and cost per day explodes.
- Consequence for design: either restrict the universe to a volatility band that fits the chosen target, or let the target scale inside the allowed 3-5% band with the stock's volatility (for example 3% below about 3.1% vol, 4% for 3.1-4.0%, 5% above). The second option keeps the hit rate and holding time comparable across stocks; it is a structural choice, not a fitted parameter.

### 5.2 Structurally hopeless or dominated

1. **N = 1 (buy at the open, out by the close)** for vol below about 5%. Target hit rate 2-13% for +4% and 5-23% for +3% at 2-4% vol; needs +0.40-0.49% average open-to-close drift at c = 0.40% (0.60-0.74% at c = 0.60%); 245 round trips per slot per year.
2. **Low-volatility stocks (2% or less) with any target in the band and N <= 5.** Hit rates 1-41%; the highest standardised edge requirement in the grid.
3. **Intraday stops of -2% or -3% at vol of 3% or more.** Stopped in 41-66% of trades with no edge; need 1.5-3x the drift per day of the close-stop version; not executable without tick monitoring; cannot be validated on daily bars (section 3.5); real stop orders add slippage this study did not charge.
4. **"Reward bigger than risk" as an edge source** (for example +5% / -3%). The no-edge win rate drops to 31-38%; expectancy stays at minus cost.
5. **High win rate by construction**: +3% target, wide or no stop, N = 10. No-edge win rate 68-76% at 3-4% vol, average loss on the rest 7.2-10.8%, more than one trade in ten losing over 10% at 5% vol, expectancy still minus cost, and under a mixed population the expectancy collapses (section 4.4). It also ties capital up for 4-5 sessions per trade and is no longer short-term.
6. **+3% target with 0.60% cost.** Cost is a fifth of the gross target; the required hit-rate uplift reaches 6 points (60.7% against 54.7% for N = 3 at 4% vol).

### 5.3 Plausible region

- Volatility 3.5-5% daily (ATR about 4.5-6.5% in this model; calibrate on data), which also means liquid mid-caps rather than the lowest-priced names if slippage is to stay near 0.40%.
- Target +4% (about 3.1-4.0% vol) or +5% (above about 4.0% vol); +3% only for the lower-volatility end with N = 2-3 and cost at or below 0.40%.
- Time exit at the close of session 3 (shorter if the signal's forward-return curve flattens earlier, up to 5 if it keeps rising). N should be set from the placebo-adjusted cumulative forward-return curve of the signal, not optimised on realised P&L.
- Stop: close-based -5 to -7% sold at the next open, or none when N <= 3. Decide with the conditional-mean diagnostic of section 4.4. Do not use an intraday stop as the primary design.
- What the signal must then show: about +3 points of hit rate over a matched placebo and 0.5-0.75% mean uncapped forward return over the window, stable across the train and validation periods.

## 6. Position sizing

### 6.1 Arithmetic first

- Cost drag per year = (trades per year) x weight x c. With about 2 sessions per trade and slots refilled on 70% of free days, one slot makes about 100 round trips a year: **0.40% x 100 = 40% of the slot's capital per year**. At 100% gross exposure the signal must earn 40% of equity per year gross just to break even; at 50% gross, 20%.
- One trade's loss in equity terms = weight x loss. With a realised stop loss of about 7.5% and a tail event of -25%: a 20% weight loses 1.5% and 5% of equity; a 5% weight loses 0.38% and 1.25%.
- Losses cluster: positions opened on the same day in the same market fall together. The number of slots only diversifies the idiosyncratic part.

### 6.2 Equity-curve Monte Carlo

Assumptions: K slots, each trade sized at a fixed fraction w of current equity, empty slots refilled with probability 0.7 per day, trades last 1-3 sessions, c = 0.40%. Outcomes: win (+T), ordinary loss (gamma-distributed, mean L), tail loss (1% of trades, uniform -12% to -30%). Clustering: a market stress regime 20% of the time (mean spell 15 days) in which the win probability is lower by 15 points (mild: 8) and tail losses are 3x (mild: 2x) as frequent, plus a common factor among trades opened on the same day (correlation 0.30; mild 0.15). 4,000 paths of 2.5 years and 1,500 paths of 10 years per cell. The clustering parameters are assumptions, not estimates; they should be replaced by the backtest's own trade list (block bootstrap by calendar week) once it exists.

Columns 3-8 are for 2.5 years with strong clustering.

| profile (net EV per trade) | slots x weight (gross) | trades/yr | cost paid/yr (% of equity) | median CAGR | P(end below start) | median MDD | 5%-worst MDD | P(MDD <= -25%) in 2.5y: none / mild / strong clustering | P(MDD <= -25%) in 10y, strong |
|---|---|---|---|---|---|---|---|---|---|
| no edge: T4, p=0.47, L3.5 (-0.54%) | 3 x 33% (100%) | 303 | 40 | -45% | 100% | -79% | -92% | 100 / 100 / 100 | 100 |
| no edge: T4, p=0.47, L3.5 (-0.55%) | 5 x 20% (100%) | 505 | 40 | -44% | 100% | -78% | -90% | 100 / 100 / 100 | 100 |
| no edge: T4, p=0.47, L3.5 (-0.55%) | 10 x 10% (100%) | 1010 | 40 | -44% | 100% | -77% | -89% | 100 / 100 / 100 | 100 |
| no edge: T4, p=0.47, L3.5 (-0.55%) | 20 x 5% (100%) | 2020 | 40 | -43% | 100% | -76% | -88% | 100 / 100 / 100 | 100 |
| no edge: T4, p=0.47, L3.5 (-0.55%) | 5 x 10% (50%) | 505 | 20 | -25% | 100% | -53% | -68% | 100 / 99 / 99 | 100 |
| no edge: T4, p=0.47, L3.5 (-0.55%) | 10 x 5% (50%) | 1010 | 20 | -24% | 100% | -51% | -66% | 100 / 100 / 99 | 100 |
| no edge: T4, p=0.47, L3.5 (-0.55%) | 5 x 6% (30%) | 505 | 12 | -15% | 100% | -36% | -49% | 94 / 92 / 89 | 100 |
| no edge: T4, p=0.47, L3.5 (-0.55%) | 10 x 3% (30%) | 1010 | 12 | -15% | 100% | -35% | -47% | 98 / 95 / 90 | 100 |
| thin: T4, p=0.56, L3.5 (+0.13%) | 3 x 33% (100%) | 303 | 40 | +10% | 34% | -39% | -65% | 78 / 83 / 87 | 100 |
| thin: T4, p=0.56, L3.5 (+0.13%) | 5 x 20% (100%) | 505 | 40 | +11% | 30% | -34% | -59% | 48 / 61 / 77 | 100 |
| thin: T4, p=0.56, L3.5 (+0.12%) | 10 x 10% (100%) | 1010 | 40 | +12% | 26% | -29% | -53% | 11 / 34 / 62 | 99 |
| thin: T4, p=0.56, L3.5 (+0.12%) | 20 x 5% (100%) | 2020 | 40 | +13% | 23% | -26% | -50% | 0 / 18 / 52 | 96 |
| thin: T4, p=0.56, L3.5 (+0.12%) | 5 x 10% (50%) | 505 | 20 | +6% | 28% | -18% | -36% | 3 / 9 / 24 | 71 |
| thin: T4, p=0.56, L3.5 (+0.13%) | 10 x 5% (50%) | 1010 | 20 | +6% | 24% | -15% | -31% | 0 / 2 / 13 | 56 |
| thin: T4, p=0.56, L3.5 (+0.12%) | 5 x 6% (30%) | 505 | 12 | +4% | 26% | -11% | -22% | 0 / 0 / 3 | 24 |
| thin: T4, p=0.56, L3.5 (+0.12%) | 10 x 3% (30%) | 1010 | 12 | +4% | 24% | -9% | -20% | 0 / 0 / 2 | 12 |
| solid: T4, p=0.60, L3.5 (+0.43%) | 3 x 33% (100%) | 303 | 40 | +48% | 4% | -29% | -51% | 40 / 50 / 65 | 99 |
| solid: T4, p=0.60, L3.5 (+0.43%) | 5 x 20% (100%) | 505 | 40 | +50% | 2% | -24% | -44% | 8 / 21 / 47 | 94 |
| solid: T4, p=0.60, L3.5 (+0.42%) | 10 x 10% (100%) | 1010 | 40 | +52% | 1% | -20% | -38% | 0 / 4 / 28 | 76 |
| solid: T4, p=0.60, L3.5 (+0.43%) | 20 x 5% (100%) | 2020 | 40 | +52% | 1% | -18% | -34% | 0 / 1 / 19 | 62 |
| solid: T4, p=0.60, L3.5 (+0.42%) | 5 x 10% (50%) | 505 | 20 | +23% | 2% | -13% | -25% | 0 / 0 / 5 | 21 |
| solid: T4, p=0.60, L3.5 (+0.43%) | 10 x 5% (50%) | 1010 | 20 | +24% | 1% | -10% | -21% | 0 / 0 / 2 | 8 |
| solid: T4, p=0.60, L3.5 (+0.43%) | 5 x 6% (30%) | 505 | 12 | +14% | 2% | -8% | -15% | 0 / 0 / 0 | 1 |
| solid: T4, p=0.60, L3.5 (+0.43%) | 10 x 3% (30%) | 1010 | 12 | +14% | 1% | -6% | -13% | 0 / 0 / 0 | 0 |
| high-win thin: T3, p=0.74, L5.5 (+0.23%) | 3 x 33% (100%) | 303 | 40 | +22% | 19% | -36% | -63% | 70 / 77 / 85 | 100 |
| high-win thin: T3, p=0.74, L5.5 (+0.24%) | 5 x 20% (100%) | 505 | 40 | +24% | 14% | -31% | -56% | 34 / 48 / 69 | 100 |
| high-win thin: T3, p=0.74, L5.5 (+0.23%) | 10 x 10% (100%) | 1010 | 40 | +25% | 11% | -26% | -49% | 3 / 22 / 54 | 97 |
| high-win thin: T3, p=0.74, L5.5 (+0.24%) | 20 x 5% (100%) | 2020 | 40 | +26% | 9% | -23% | -45% | 0 / 8 / 43 | 91 |
| high-win thin: T3, p=0.74, L5.5 (+0.24%) | 5 x 10% (50%) | 505 | 20 | +12% | 13% | -16% | -33% | 1 / 4 / 16 | 58 |
| high-win thin: T3, p=0.74, L5.5 (+0.24%) | 10 x 5% (50%) | 1010 | 20 | +13% | 10% | -14% | -28% | 0 / 1 / 8 | 37 |
| high-win thin: T3, p=0.74, L5.5 (+0.24%) | 5 x 6% (30%) | 505 | 12 | +7% | 12% | -10% | -21% | 0 / 0 / 2 | 12 |
| high-win thin: T3, p=0.74, L5.5 (+0.23%) | 10 x 3% (30%) | 1010 | 12 | +8% | 9% | -8% | -18% | 0 / 0 / 0 | 5 |
| high-win solid: T3, p=0.78, L5.5 (+0.58%) | 3 x 33% (100%) | 303 | 40 | +73% | 1% | -28% | -49% | 28 / 40 / 60 | 98 |
| high-win solid: T3, p=0.78, L5.5 (+0.58%) | 5 x 20% (100%) | 505 | 40 | +76% | 1% | -22% | -42% | 3 / 13 / 39 | 88 |
| high-win solid: T3, p=0.78, L5.5 (+0.58%) | 10 x 10% (100%) | 1010 | 40 | +77% | 0% | -18% | -35% | 0 / 2 / 23 | 65 |
| high-win solid: T3, p=0.78, L5.5 (+0.57%) | 20 x 5% (100%) | 2019 | 40 | +77% | 0% | -16% | -31% | 0 / 0 / 15 | 48 |
| high-win solid: T3, p=0.78, L5.5 (+0.57%) | 5 x 10% (50%) | 505 | 20 | +33% | 0% | -12% | -23% | 0 / 0 / 3 | 14 |
| high-win solid: T3, p=0.78, L5.5 (+0.58%) | 10 x 5% (50%) | 1010 | 20 | +34% | 0% | -10% | -19% | 0 / 0 / 1 | 4 |
| high-win solid: T3, p=0.78, L5.5 (+0.57%) | 5 x 6% (30%) | 505 | 12 | +19% | 0% | -7% | -15% | 0 / 0 / 0 | 0 |
| high-win solid: T3, p=0.78, L5.5 (+0.57%) | 10 x 3% (30%) | 1010 | 12 | +19% | 0% | -6% | -12% | 0 / 0 / 0 | 0 |
| low-win thin: T5, p=0.48, L3 (+0.26%) | 3 x 33% (100%) | 303 | 40 | +24% | 17% | -36% | -61% | 66 / 74 / 82 | 100 |
| low-win thin: T5, p=0.48, L3 (+0.26%) | 5 x 20% (100%) | 505 | 40 | +27% | 12% | -30% | -54% | 28 / 47 / 68 | 99 |
| low-win thin: T5, p=0.48, L3 (+0.26%) | 10 x 10% (100%) | 1010 | 40 | +28% | 9% | -25% | -47% | 2 / 18 / 51 | 95 |
| low-win thin: T5, p=0.48, L3 (+0.26%) | 20 x 5% (100%) | 2020 | 40 | +28% | 7% | -23% | -44% | 0 / 6 / 41 | 89 |
| low-win thin: T5, p=0.48, L3 (+0.26%) | 5 x 10% (50%) | 505 | 20 | +13% | 12% | -16% | -31% | 1 / 3 / 15 | 55 |
| low-win thin: T5, p=0.48, L3 (+0.26%) | 10 x 5% (50%) | 1009 | 20 | +14% | 7% | -13% | -27% | 0 / 0 / 7 | 30 |
| low-win thin: T5, p=0.48, L3 (+0.27%) | 5 x 6% (30%) | 505 | 12 | +8% | 10% | -10% | -20% | 0 / 0 / 1 | 8 |
| low-win thin: T5, p=0.48, L3 (+0.26%) | 10 x 3% (30%) | 1010 | 12 | +8% | 8% | -8% | -17% | 0 / 0 / 0 | 3 |

Reading the table:
- **No edge** (-0.55% per trade): every sizing loses; the only question is how fast. 30% gross loses about 15% a year, 100% gross about 44%. A portfolio-level kill rule is needed because the strategy cannot tell "no edge" from "bad month" quickly (not simulated here: for example suspend new entries after a -10 to -12% drawdown from the equity peak and review).
- **Thin edge** (+0.13% per trade): 100% gross breaches -25% in 52-87% of 2.5-year paths; 50% gross in 10 slots in 13%; 30% gross in 10 slots in 2%. Over 10 years even 50% gross breaches in more than half the paths.
- **Solid edge** (+0.43% per trade): 100% gross in 5 slots 47%, in 20 slots 19%; 50% gross in 10 slots 2%; 30% gross about 0%.
- More slots help only when clustering is weak: going from 5 to 20 slots at 100% gross cuts the breach probability from 8% to 0% without clustering but only from 47% to 19% with strong clustering. Gross exposure is the lever that matters.
- High-win/large-loss and low-win/small-loss profiles with the same expectancy have similar drawdown risk; the skew matters less than exposure and clustering.

### 6.3 Sizing rule that follows

- Per trade 5% of equity (3% while the edge is unproven), at least 8-10 slots, **gross exposure capped at about 50%** (30% in the first live phase). With a realised stop loss of 7.5% this is a risk of about 0.4% of equity per ordinary losing trade and about 1.25% in a -25% tail event; ten simultaneous -7.5% losses cost 3.75%.
- A market filter that removes the stress regime is worth more than any stop level: in the simulation the difference between "none" and "strong" clustering moves the breach probability by 20-50 points at full exposure.
- No more than a fixed number of new entries per day (for example 3-4), so that one bad signal day cannot fill every slot.
- These settings target a probability of a -25% drawdown of a few percent over 2.5 years *if the edge is real*. If the realised trade count is far below 100 per slot per year, returns and drawdowns both scale down roughly in proportion.

## 7. What the backtest should report for any candidate rule set

1. The matched-placebo hit rate next to the strategy hit rate, by volatility bucket (the uplift must be about 3 points or more at c = 0.40%; table 4.1 gives the exact number per structure).
2. Mean uncapped forward return from the entry open to each close from day 1 to day 10, signal minus placebo (sets N; must clear the thresholds of table 4.1).
3. Average win including gap-through fills, average loss on non-target exits split into stop exits and time exits, and the share of each exit type; then check the identity p x W - (1 - p) x L - c.
4. The conditional continuation return after a losing close (decides stop or no stop).
5. Results under c = 0.25 / 0.40 / 0.60% and with the target requiring one tick above the limit price.
6. Close-based stop as the primary variant (scored exactly by daily bars). Any intraday-stop variant must be shown under both the conservative and the optimistic convention; if the conclusion changes between the two, it is not established.
7. Trade-list block bootstrap for the drawdown distribution at the chosen sizing, replacing the assumed clustering in section 6.

## 8. Caveats

- All probabilities come from stylised models. Real KOSPI/KOSDAQ stocks have price limits, halts, opening-auction impact, volatility clustering and asymmetric tails. The no-edge hit rates in this file are for orientation only; the placebo measured on the actual data is the reference.
- The intraday-stop variant is flattered (no stop slippage, continuous paths). The close-stop variant is charged the simulated next-open gap but not auction impact.
- The gap-through bonus on targets assumes the sell order is in the opening auction on day 2 onwards and that the auction prints at the daily open.
- Drift was applied in proportion to variance (45% overnight). If a real edge accrues only intraday or only overnight, the N = 1 and N = 2 numbers move; the forward-return check in section 7 handles that directly.
- The stop experiment (4.4) and the sizing simulation (6.2) use illustrative parameters chosen by me, not estimates.
