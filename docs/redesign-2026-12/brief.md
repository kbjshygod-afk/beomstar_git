# Redesign brief (2026-12-09) - read fully before answering

You are one of three independent designers (Claude, Codex/ChatGPT, Antigravity/Gemini) asked by the
owner to improve a swing-trading system so that it makes money in future markets. Nobody can
guarantee profit; the goal is the best robust, evidence-backed rule set for the NEXT paper-trading
period. Be bold: you are NOT bound to the current rules. But every idea must be testable on the data
we have and must survive an out-of-sample check. Answer independently; you will see the others'
answers only in the next round.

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

## What to return (plain text, under ~900 words)
1. Diagnosis: the 2-3 most important weaknesses of the current design, with your reasoning.
2. Up to 5 hypotheses, ranked. For each: (a) the exact rule, implementable on daily bars without
   look-ahead; (b) the mechanism - why it should work beyond this sample; (c) free parameters and
   the value you would fix BEFORE testing; (d) the result that would falsify it.
   At least one may be a structural change (different signal family, portfolio-level exposure
   control, a different universe), not a tweak.
3. Validation design: how to avoid fooling ourselves given ~20 hypotheses already tested on the
   same 10 years (split, criteria, multiple-testing guard).
4. What you would NOT do, and why.
