# Redesign brief addendum (2026-12-16) - read after brief.md

The owner has decided: the current strategy is a failure as a money-maker and will be redesigned.
The infrastructure stays (daily data pipeline, signals committed before the open, daily recompute
audit, ledgers, verdict tool, tests, the KIS real-time stop monitor). Only the strategy layer is
open: universe, signal family, entry, exit, sizing, portfolio-level exposure. Be radical where the
evidence justifies it; a different signal family is welcome. The new rules start a new paper period
after the 12-29 verdict; nothing changes in the running ledgers before then.

The three designers in this round are Claude models (Opus, Fable, Sonnet); Codex and Antigravity
are unavailable. Work independently. Do NOT read `docs/redesign-2026-12/round1-*.md` or
`docs/redesign-2026-12/log.md`: they hold another designer's proposal and results already seen,
and reading them would break the blind round.

## What changed since brief.md
- Baseline reproduced on point-in-time data with delisted names rebuilt from KRX's daily all-stock
  file (KOSDAQ: 74 delisted members of 767 ever; KOSPI: 41 of 440): KOSDAQ v1 1,122 trades, CAGR
  10.0%, PF 1.20, win 26.1%, max DD -41.0%, half 1 +7.6%, half 2 +8.1%. KOSPI (MA200 and MA20
  regime) 653 trades, CAGR 13.8%, PF 1.46, max DD -34.0%, half 1 +10.6%, half 2 **-8.6%**.
- Paper trading to 12-16: 42 closed trades, 1 win (S&P 500, TRV +4.3%). At the backtest win rates
  (26-38%) about 11-16 wins would be expected. Losses cluster: October entries near a top.
- An engine defect surfaced: a stock acquired and delisted (Bio-Techne, TECH, delisted 12-02 after a
  $73 cash deal) produced a breakout signal while pinned to the deal price, then a pending entry that
  never expires because the symbol has no more bars. Any design must state how it handles corporate
  actions, trading halts and delistings (pending entries, held positions, universe membership).
- An independent scorecard (three reviewers) rated strategy-edge evidence 4/10 and found no
  portfolio-level risk limits (total open risk, position count, drawdown halt).

## Data available now
- KRX daily all-stock file 2014-01-02..2026-12-08 for KOSPI and KOSDAQ, delisted names included
  (OHLCV, value traded, market cap, listed shares). This allows universes beyond the index top-N
  (for example the whole KOSDAQ market filtered by liquidity). ETFs and index futures are NOT in it.
- Point-in-time index membership for KOSPI 200 / KOSDAQ 150 proxies, index series.
- US: Yahoo daily bars for current constituents only (survivorship bias; treat US results as
  secondary). Crypto: 30 coins, daily.
- No intraday bars, no fundamentals, no short selling or leverage. Real money will be a Korean retail
  account (KOSDAQ and KOSPI stocks), orders at the open auction (08:30-09:00 KST), costs: sell tax
  0.20% plus about 0.015% commission per side plus slippage; model at least 0.25% per side for
  KOSDAQ small caps.
- About 25 hypotheses have already been tested on this same decade. The period 2026-09-29..12-08 was
  partly seen through paper trading.

## Required answer (replaces section "What to return" of brief.md; plain text, under ~1,000 words)
1. Diagnosis: the 2-3 root causes of the failure, with reasoning from the evidence above.
2. A proposed design for the next period, complete enough to implement on daily bars without
   look-ahead: universe, signal, entry, exit, sizing, portfolio-level limits, corporate-action
   handling. Fix every parameter value now.
3. Up to 5 ranked, testable hypotheses that would justify the design (or alternatives to it): the
   exact rule, the mechanism and why it should hold out of sample, the fixed parameters, and the
   result that would falsify it. At least one must be a structural change, not a tweak.
4. Validation design with a multiple-testing guard: data split, pass criteria fixed in advance,
   path-noise and cost-sensitivity checks, and what "pass" must mean before real money.
5. What you would NOT do, and why.
