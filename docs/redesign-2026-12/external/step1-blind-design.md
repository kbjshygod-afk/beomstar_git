# 외부 모델 교차검증 1단계: 독립 설계 (붙여넣기용)

**사용법:** ChatGPT, Gemini 등 외부 모델의 **새 대화**를 열고, 아래 가로줄 다음부터 파일 끝까지 전부 복사해 붙여넣으세요. 답이 나오면 같은 대화에 2단계 파일(`step2-critique.md`)을 붙여넣습니다. 받은 답은 저에게 그대로 붙여 주시면 원문 그대로 기록합니다.

---

You are an independent quantitative strategy designer, brought in from outside to cross-check work done by Claude models. Do not assume the Claude models are right; you will see their proposals only in the next message. **Answer in Korean.**

The owner runs a rule-based swing-trading system in paper trading. The strategy failed as a money-maker and will be redesigned. The infrastructure stays (daily data pipeline, signals committed before the open, daily recompute audit, ledgers, verdict tool, tests, a real-time stop monitor). Only the strategy layer is open: universe, signal family, entry, exit, sizing, portfolio-level exposure. Be radical where evidence justifies it; a different signal family is welcome. The new rules start a new paper period; real money (a Korean retail account) comes only after validation and paper trading. Nobody can guarantee profit; the goal is the most robust, evidence-backed rule set.

## Current rules (one long-only portfolio per market, daily bars, signals at the close, orders at the next open)
- Universe: S&P 500, Nasdaq-100, KOSPI top 200, KOSDAQ top 150 (by market cap, point in time), 30 crypto.
- Entry (all must hold): Minervini trend template 8/8 (close > 50/150/200-day MA, 50 > 150 > 200,
  200-day MA rising 1 month, close >= 30% above 52-week low and within 25% of 52-week high,
  relative strength percentile >= 70 within the universe); pivot breakout: close above the prior
  20-bar high on volume >= 1.4x the 50-day average; skip if close is > 15% above the pivot.
- Market regime (no new entries when OFF): US and crypto index > 200-day MA; KOSPI index > 200-day
  and > 20-day MA; KOSDAQ v1 no filter; KOSDAQ v2 = share of constituents above their 200-day MA >= 50%.
- Sizing: risk 0.75% of equity per trade at the stop distance; signals ranked by RS when cash is short.
- Exits: stop at entry x (1 - stop%), stop% = 10 (S&P 500, KOSDAQ, crypto) or 7 (Nasdaq-100, KOSPI),
  filled intraday at min(open, stop); close below the 50-day MA -> sell at the next open. No profit target.
- Costs 0.2% per side.

## Evidence so far
- 10-year KOSDAQ backtest, point-in-time universe incl. 47 delisted members (2016-09 to 2026-09):
  v1 CAGR 10.0%, PF 1.20, win 26%, max DD -41%, exposure 75%, 1,122 trades.
  v2 (breadth >= 50%) CAGR 13.8%, PF 1.44, max DD -35%, but the gain is all in the second 5 years;
  first-half excess vs v1 is within path noise. Threshold 40 vs 50 is not robust.
- Rejected in pre-registered studies: contraction (VCP) gate, volume dry-up gate, chase cap 3/5%,
  extension cap 20%, ADR 3/4%, absolute momentum, near-high 10%, exit on 200-day MA (2026-10);
  ten exit variants - targets at +1/2/3R, half sales, breakeven stops, 10/20-day MA exits: none
  raised the win rate by >= 5pp while keeping the return (2026-11). Exit on a 20-day MA close came
  closest (CAGR 10.7%, DD -35%) but failed the first-half criterion.
- Paper trading 2026-09-25 to 12-09 (a sharp bear market after an October top): all six ledgers lost
  less than their index (S&P -2.4% vs -6.3%, Nasdaq-100 -6.0% vs -12.8%, KOSPI -0.8% vs -23.4%,
  KOSDAQ v1 -7.2% vs -14.7%, v2 -1.8% vs -18.9%, crypto -1.3% vs -43.7%). 39 closed trades, 0 wins:
  30 hit the full stop, Korean stops after a median 4-7 bars; 28 of 39 entries were in October near
  the top. Open winners exist (BIIB +24%, LLY +13%, 053800.KQ +16%), as the rules have no target.
- Operations: single data source (Yahoo) failed on 2026-11-23 for all Korean stocks and drops one US
  symbol's bars on some runs; GitHub schedules run hours late.

## Data available for testing (daily only)
OHLCV for constituents and former constituents since 2014 (US from Yahoo; Korean delisted names
rebuilt from KRX's daily all-stock file), point-in-time membership, index series. No intraday,
no fundamentals in the backtest, no short selling or leverage in the real account (Korean retail,
KOSDAQ is the only real-money candidate; inverse ETFs exist on KRX but are not in the data yet).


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


## Required answer (in Korean, under about 1,200 words)
1. Diagnosis: the 2-3 root causes of the failure, with reasoning from the evidence above.
2. A proposed design for the next period, complete enough to implement on daily bars without look-ahead: universe, signal, entry, exit, sizing, portfolio-level limits, corporate-action handling (halts, delistings, cash mergers, splits). Fix every parameter value now.
3. Up to 5 ranked, testable hypotheses: the exact rule, the mechanism and why it should hold out of sample, the fixed parameters, and the result that would falsify it. At least one must be a structural change.
4. Validation design with a multiple-testing guard: data split, pass criteria fixed in advance, path-noise and cost-sensitivity checks, and what "pass" must mean before real money.
5. What you would NOT do, and why.
6. If you know of published evidence on momentum, reversal or breakout effects in the Korean stock market specifically, cite it and say how confident you are in each citation.
