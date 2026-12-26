# Gate statistics before exploration (lead, 2026-12-25, train panel only)

Scripts: `common.py`, `build_pool.py`, `exp_a.py`, `exp_b.py`, `exp_c.py` in this directory.
Pool: 40 random universe stocks per day, 1,586 signal days (2015-07-01 .. 2021-12-08), 63,440 cells,
simulated under BASE / C2 / E0 for four execution styles.

## A. Is the block-clustered t honest?

Null strategies: the day pattern of a real rule (days and signals per day) shifted in time by a random
circular offset and filled with random universe stocks; t' = (mean - pool mean) / SE.

- Where the test is valid (sparse day patterns, e.g. 120 days x 10 trades): sd of t' = 0.97-1.04 with
  blocks (`max(5, 4 x max_days)` rows) and 1.10 with single days for 3- and 5-row holds;
  P(t' > 2) = 2.0-3.7% (normal 2.3%), P(t' > 3) = 0.3-1.0% (normal 0.13%, 300 draws).
- Dense patterns (every day) cannot be calibrated this way (all draws share the same days), so their
  sd of 0.3-0.9 says nothing.
- Block means of the random-entry return are not autocorrelated: lag-1 = -0.12 .. -0.14, lags 2-4 within
  +-0.12 (blocks of 5 / 12 / 20 rows). Single days are: lag-1 = +0.45 (3-row holds), +0.58 (5-row holds).
- Conclusion: T3 is not inflated. The slightly heavy upper tail (up to 1% beyond t' = 3) is covered by
  the distance of the null from zero (below).

## B. False positives and power

Random entries earn -0.84% (open buy, 3 rows), -0.84% (open buy, 1 row), -0.69% (close buy, 3 rows),
-0.88% (open buy, 5 rows) per trade under BASE; C2 is 0.44-0.49 points lower, E0 0.0-0.26 lower.
Standard error of the taken-trade mean (blocks): 0.10-0.13% at about 1,600-1,900 trades, 0.065-0.08% at
4,700-6,400 trades (3-row holds); 0.03-0.07% for 1-row holds.

- A rule without edge fails every gate in every one of 104 runs (T2, T3, T4 ... all 0%). To reach
  T2 from -0.84% a rule needs +1.14 points, more than 10 standard errors: pure noise cannot pass even
  over thousands of tries. The remaining false-positive risks are regularities that exist in the train
  years only and optimism of the fill model, which is what validation, hold-out and the stress costs are for.
- Power, measured with an oracle that picks stocks with a controlled, steady edge (upper bounds for a
  real rule): the binding gates are the cost-stress ones (T4, V3, H3). C2 costs 0.44-0.49 points more per
  round trip, so the realised BASE mean must be above about 0.45% in EACH period.

| realised BASE mean in train | all T gates | all V gates (two 2.5-year windows) | all H gates |
|---|---|---|---|
| 0.20-0.30% | 0% | 0% | 0-50% |
| 0.36-0.50% | 0-88% (T4 decides) | 0-100% by window (V3 decides) | 0-100% by window |
| 0.62-0.79% | 100% | 62-100% | 67-100% |
| 0.92-1.2% | 100% | 88-100% | 88-100% |

- T2 (+0.30%) is weaker than T4 and never decides. T6, T7, T9 do not bind for a steady edge of 0.5% or more.
- V4 (beat the index over the validation window) fails for low-exposure rules whenever the window is a
  strong bull market (0-62% pass in 2019-01..2021-06 even at +0.8%), independent of the rule's quality.
- Practical reading: the protocol detects an edge of about 0.8% net per trade or more with good
  probability, 0.5-0.6% with a probability that depends on the period, and nothing below 0.45%.

## C. Random picks by class (is the T12 placebo like-for-like?)

Random-entry mean net by class ranges from -1.0% to +0.4%: close buy after a day of -10% or worse +0.39%
(n 447, t 1.0); after +10% or more +0.18%; top volatility decile -0.53%; KOSDAQ -0.73% vs KOSPI -0.65%
(close buy); the open-buy styles are negative in every class (-0.45% .. -1.0%).
T12 compares with random universe stocks on the same days, so it asks "is this class better than a
random stock on those days", which is the intended question. It is nearly implied by T2 + T3 except for
rules whose result comes from the choice of days alone. No change proposed.

## D. Panel: reopening rows (found while auditing)

437 rows reopen by auction after a halt with a price jump. Rule (a) of `panel.build` compares the share
count with the PREVIOUS ROW, but the file already carries the new share count on halted rows. In 61 of
the 238 rows treated as price moves the share count differs from the last TRADED row (capital
reductions and debt-for-equity swaps); among them are jumps of exactly 3.0 that are reduction ratios,
not gains (012170 on 2021-05-03: shares x0.32, price x3.00). A position held through such a halt would
book a fake +200%. None of the 63,000 random trades did (exits on reopening rows: 0-24 per style, their
total result is negative), but the path exists. Fix: compare with the last traded row's share count.
