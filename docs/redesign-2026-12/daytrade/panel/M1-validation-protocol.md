# M1 - Backtest and validation protocol for the short-term (+3% to +5% target) redesign

Author role: validation methodologist and skeptic (panel member M1, blind round).
Status: draft for the lead to freeze as a pre-registration BEFORE any backtest result of any
candidate on any period is looked at. This document proposes no trading rule.

Reading guide: sections 1-3 define the simulator (two programmers should get identical trade
logs), section 4 the statistics, sections 5-6 the selection procedure and pass criteria with the
numbers fixed now, section 7 the ways this study can fool us, section 8 the forward test.
Appendix A lists every constant in one table, Appendix B the simulator acceptance tests,
Appendix C the facts that must be verified before coding (marked [VERIFY] in the text).

---

## 0. Scope, vocabulary, freeze rules

### 0.1 Vocabulary
- Session: a trading day of the KRX stock file calendar.
- Signal day `t`: all inputs of a decision are known after the close of `t`.
  Orders decided after the close of `t` reach the market on session `t+1` at the earliest.
- `ref_t`: the exchange reference price of session t = `Close_t - Changes_t`.
- `U_t`, `D_t`: upper and lower daily limit prices of session t (section 1.6).
- `tick(p, market, date)`: the minimum price increment (section 1.6).
- Raw price: the unadjusted price printed in the file. Adjusted price: raw price made continuous
  across corporate actions (section 1.3).
- Candidate: one fully specified rule set (universe, signal, ranking, order types, target, stop,
  time exit, slots, sizing, market filter, cool-down, every parameter value).
- Trial: one simulator run of one distinct candidate configuration on the train period.

### 0.2 Periods (a trade belongs to the period of its ENTRY date)
| Name | Entry dates | Use |
|---|---|---|
| Warm-up | 2014-01-02 .. 2015-06-30 | indicator initialisation only, no entries |
| TRAIN | 2015-07-01 .. 2021-12-30 | free exploration, every run logged |
| VALID | 2022-01-03 .. 2024-06-28 | at most 3 frozen finalists, one run each |
| HOLD | 2024-07-01 .. 2026-12-10 | one frozen strategy, one run |
| FULL | 2015-07-01 .. 2026-12-10 | one continuous run of the holdout strategy, owner criteria |
| Half 1 / Half 2 | 2015-07-01 .. 2021-03-31 / 2021-04-01 .. 2026-12-10 | owner criterion "each half" |

Period mechanics:
- Each period run starts flat (cash only). Indicators may use bars from before the period start.
- Embargo: no new entry in the last `H_max` sessions of TRAIN and of VALID, where `H_max` is the
  candidate's maximum holding period in sessions (so that no train/validation trade needs bars of
  the next period). A position still open on the last session of a period run is force-closed at
  that session's close with the market-on-close rule and flagged `exit_reason = period_end`.
- The data loader takes a hard date cap. Research code can only be given the cap 2021-12-30.
  The validation runner and the holdout runner are separate entry points that accept only a frozen
  spec hash, write an append-only log line per invocation, and refuse a second invocation for the
  same hash. Physical separation (the 2022+ rows live in a location the research environment does
  not mount) is preferred over a flag.

### 0.3 Freeze rules
1. This protocol is committed and hashed before the first trial. Any later change is appended to a
   change log with date and reason. A change made after a validation result has been seen voids
   that validation result for every affected candidate. A change after the holdout run is not
   allowed; the holdout result stands under the rules in force when it was run.
2. Every candidate that goes to validation is filed first as a spec file (template in 5.2) with
   its code commit hash and data file hash.
3. Every simulator invocation on TRAIN writes one row to the trial ledger automatically (spec hash,
   timestamp, metrics, the daily return series). Deleting ledger rows is not allowed. Runs made
   outside the logging wrapper do not exist for the purpose of selection.
4. All randomness (bootstrap, placebo, random slot selection) uses the fixed seed 20261225 and
   NumPy `default_rng`, so numbers are reproducible.

### 0.4 Known contamination, stated up front
- About 25 breakout variants were already run over 2016-2026, which includes VALID and HOLD.
  Nothing learned there (market filters that "would have helped" in 2026, which years were bad)
  may enter a candidate except through evidence visible on TRAIN.
- Everybody on the panel knows the index path through 2026-12 (the rise to 9,115 and the fall).
  The holdout is therefore sealed for results but not for regime knowledge. Consequence: a holdout
  pass is necessary, not sufficient; the forward paper period (section 8) is the only fully clean
  out-of-sample evidence, and the report must say so.

---

## 1. Data rules

### 1.1 Source, integrity, calendar
- Source: KRX daily all-stock file, yearly parquet, columns `Code, Name, Market, Date, Open, High,
  Low, Close, Volume, Amount, Changes, Marcap, Stocks`. Record the SHA-256 of every yearly file in
  the pre-registration. `Code` is a 6-character string, upper-cased, left-padded with zeros.
- Duplicates `(Date, Code)`: keep the last, log the count (expected 0).
- Calendar: the sorted set of dates with at least 500 rows. The KOSPI and KOSDAQ index series must
  have exactly this calendar inside 2014-01-02..2026-12-10; any mismatch is a hard error, never an
  inner join that silently drops days.
- Keep only `Market in {KOSPI, KOSDAQ}` (drop KONEX rows if present).

### 1.2 Row classification
| Flag | Definition |
|---|---|
| `present` | the code has a row that day |
| `tradable` | present and `Open > 0` and `High > 0` and `Low > 0` and `Volume > 0` |
| `halted` | present and not tradable (the file carries the last close in `Close`) |
| `bad_bar` | tradable and (`High < max(Open, Close)` or `Low > min(Open, Close)` or `Close <= 0`) |

- `bad_bar` rows are repaired for indicator purposes (`High = max(O,H,C)`, `Low = min(O,L,C)`),
  logged, and cannot be a signal day or an entry day. Exits are still processed on them.
- For indicators a halted row counts as a session with `O = H = L = Close` (carried) and volume 0.

### 1.3 Adjustment factor from the `Changes` column
1. `ref_t = Close_t - Changes_t` for every present row.
2. `prev_close_t` = `Close` of the previous ROW of the same code (a halted row counts).
3. `step_t = ref_t / prev_close_t` if `prev_close_t > 0`, `ref_t > 0` and
   `|ref_t / prev_close_t - 1| > 0.002`; otherwise `step_t = 1`. The first row of a code has step 1.
4. A session with `step_t != 1` is a corporate-action day (`ca_day`).
5. Forward cumulative factor `F_t = product of step_s for s <= t` (so `F` of the first row is 1).
   Adjusted price `P_adj = P_raw / F_t`; adjusted volume `V_adj = V_raw * F_t`.
   Because `F_t` only uses rows up to t, an adjusted value never changes when later data is
   appended. A backward-anchored factor (anchored on the last day of the file) is equivalent for
   scale-free indicators and may be used, but then rule 6 becomes a hard requirement.
6. Level rule: every indicator must be scale-free in the adjusted price (returns, ratios, percent
   distance from an average). Every rule that depends on a price LEVEL (price floor, tick size,
   limit prices, share quantities, order prices, market cap) uses raw same-day values. Liquidity
   rules use `Amount` (KRW), which needs no adjustment.
7. Daily return for indicators: `ret_t = Close_t / ref_t - 1` (not `Close_t / Close_{t-1} - 1`).
8. What the factor covers: splits, reverse splits, bonus issues, stock dividends, rights issues,
   capital reductions (the exchange resets the reference price). It does NOT cover cash dividends:
   Korean reference prices are not adjusted for cash dividends. The simulator therefore ignores
   dividends received (conservative for a long-only book), and the benchmark is the price index
   (plus a dividend proxy in one stricter criterion, section 6).

Acceptance checks on the factor (all logged in the data report, all before any trial):
- Sign convention: `sign(Changes_t)` must equal `sign(Close_t - prev_close_t)` on at least 99.5% of
  tradable non-CA rows with a non-zero change. If `Changes` turns out to be unsigned, stop and fix
  the loader; do not guess.
- `ref_t == prev_close_t` exactly on at least 99% of tradable rows.
- List every `ca_day` (expected: a few thousand in 12 years). Reconcile by hand the 30 largest
  `|step - 1|` and 30 random ones against known events (for example the Samsung Electronics 50:1
  split of 2018-05-04, step 0.02), and reconcile `1/step` against the change of `Stocks` within
  the following 40 sessions for splits and bonus issues. This reconciliation looks forward in time
  and is therefore an offline AUDIT only, never a trading filter.
- If the fallback split-adjusted top-200/150 file is available, the daily adjusted returns of the
  overlapping stock-days must agree within 0.1 percentage point on at least 99.5% of rows;
  every disagreement above 0.5 point is listed.
- No tradable non-CA row may have `|ret_t|` above the limit of 1.6 plus 0.5 point, except rows that
  rule 1.9 already quarantines. Each exception is listed.

Trading rules around corporate actions:
- No entry signal on a `ca_day` and on the 5 sessions after it (ex-rights and ex-bonus days have
  their own return pattern and the adjusted bar mixes two price scales).
- A position held through a `ca_day`: `shares = floor(shares / step_t)` with the fractional
  remainder paid in cash at `ref_t`; entry price, target and stop are multiplied by `step_t` and
  re-rounded (target up, stop up). This keeps the position value continuous.

### 1.4 Halted days
- A halted session cannot be an entry day, an exit day or a signal day.
- Eligibility (1.10) requires zero halted sessions in the last 20 and at most 3 in the last 60.
- A halt run of 5 or more consecutive sessions quarantines the code for 60 sessions after trading
  resumes (resumptions after long halts are capital reductions, re-listings after a split or
  liquidation trading; none of them is a normal bar).
- Holding through a halt: see 2.4.

### 1.5 The limit change of 2015-06-15
- `limit_pct = 0.15` for sessions before 2015-06-15, `0.30` from 2015-06-15.
- Entries start on 2015-07-01, so every traded bar is under the 30% regime. Indicators with a
  look-back longer than 12 sessions overlap the 15% regime until the window has rolled past
  2015-06-15 (a 250-session window until mid-2016). The report shows TRAIN with and without
  2015-H2 so that a result carried by those months is visible.

### 1.6 Limit prices and ticks
Tick table [VERIFY against the KRX business regulation before coding]:

| Price band (KRW) | From 2023-01-25, both markets | Before 2023-01-25, KOSPI | Before 2023-01-25, KOSDAQ |
|---|---|---|---|
| below 1,000 | 1 | 1 | 1 |
| 1,000 to below 2,000 | 1 | 5 | 5 |
| 2,000 to below 5,000 | 5 | 5 | 5 |
| 5,000 to below 10,000 | 10 | 10 | 10 |
| 10,000 to below 20,000 | 10 | 50 | 50 |
| 20,000 to below 50,000 | 50 | 50 | 50 |
| 50,000 to below 100,000 | 100 | 100 | 100 |
| 100,000 to below 200,000 | 100 | 500 | 100 |
| 200,000 to below 500,000 | 500 | 500 | 100 |
| 500,000 and above | 1,000 | 1,000 | 100 |

- `U_t = floor_to_tick(ref_t * (1 + limit_pct))`, `D_t = ceil_to_tick(ref_t * (1 - limit_pct))`,
  the tick being the one of the band the limit price itself falls in.
- Self-check: no tradable row of an eligible stock may have `High > U_t` or `Low < D_t`.
  Violations above 0.1% of eligible stock-days mean the table or the reference price is wrong.
- `ref_t`, `U_t` and `D_t` are published before the open, so pre-open orders may use them.
- Rounding helpers: `up(p)` = smallest valid price >= p, `down(p)` = largest valid price <= p,
  both with the tick of the session and market concerned.

### 1.7 Security types
Excluded at all times (evaluated with the name and code of day t, never the latest name):
- Preferred shares and other non-ordinary lines: last character of the code is not `0`.
- Foreign issuers listed in Korea: first character of the code is `9`.
- SPACs: name contains `스팩` or `기업인수목적` (a SPAC that merged trades on under a new name and
  becomes eligible on its name change, subject to 1.8).
- REITs and listed funds: name contains `리츠` (but not `메리츠`); infrastructure, resource and
  ship funds by an explicit, hand-reviewed list of names (`맥쿼리인프라`, `발해인프라`, names with
  `인프라펀드`, `선박투자`, `하이골드`, the oil-field funds). A bare substring such as `인프라` must not
  be used: it would drop ordinary companies. The final list is printed in the data report.
- Check that `Name` is point in time: codes known to have been renamed must show more than one
  name in the file. If the file carries only the latest name, the SPAC rule must use the listing
  history instead.

### 1.8 Listing age and history
- `listed_n(t)` = number of rows of the code up to and including t.
- Not eligible while `listed_n < 120` (about six months). Reasons: the first-day band (90% to 200%
  of the offer price for the open before 2023-06-26, 60% to 400% of the offer price from that date
  [VERIFY]), lock-up expiries at 1, 3 and 6 months, no stable liquidity estimate.
- Not eligible while `listed_n < L_max + 1`, where `L_max` is the candidate's longest look-back.
- A code that reappears under a new code after a spin-off or re-listing is a new listing.

### 1.9 Liquidation trading before delisting, and other no-limit bars
The file has no flag. Point-in-time proxies (trading filters):
- P1: after a halt run of 5 or more sessions the code is ineligible for 60 sessions (1.4).
- P2: a tradable non-CA row with `|Close_t / ref_t - 1| > limit_pct + 0.005`, or with
  `High_t > U_t` or `Low_t < D_t`, marks a no-limit session. The code is ineligible for the next
  60 sessions.
Offline audit (uses the future, never a filter): list every trade whose code has its last row in
the file within 30 sessions after the entry date. Target count: zero. Each one is looked up by
hand, and the report gives the count and the P&L of these trades.
A variant that drops entries within 10 sessions before the last row ("public-information oracle",
because the liquidation period is announced) may be shown as a sensitivity only.

### 1.10 Proxies for the missing designation flags
None of these replaces the real flag; they bound the damage. Evaluated on day t with data up to t.
- Overheat proxy (investment warning / risk, short-term overheat): the code is ineligible while
  the adjusted close is up 60% or more over 5 sessions or 100% or more over 15 sessions, and for
  10 sessions after the condition last held.
- Distress proxy (administrative issue): raw close below 1,000 KRW, or market cap below
  50 billion KRW, or quarantined by P1/P2.
- Optional improvement [VERIFY]: the KRX endpoint that produced the file also returns the section
  field (`SECT_TP_NM`), which for KOSDAQ names takes values such as
  `관리종목(소속부없음)` and `투자주의환기종목(소속부없음)`. If the per-day download cache still has it,
  add it as a `Dept` column and exclude those rows point in time. Confirm first that historical
  rows carry the value of that date and not today's.
- Because the proxies leak, the simulator's halt and delisting loss rules (2.4, 2.5) carry the
  remaining tail, the 50 worst trades are checked by hand against the exchange's disclosure
  archive, and the forward test uses the real flags from the broker API (section 8).

### 1.11 Point-in-time universe (protocol floor)
A candidate may be stricter, never looser. A stock is eligible on signal day t if ALL hold, using
rows up to and including t only:
1. Market is KOSPI or KOSDAQ, ordinary share (1.7).
2. `listed_n >= max(120, L_max + 1)` (1.8).
3. Tradable on t, not a `bad_bar`, no halted session in the last 20, at most 3 in the last 60.
4. Not quarantined by 1.3 (CA day + 5), 1.4, 1.9 or 1.10.
5. Raw `Close_t >= 1,000` KRW.
6. `Marcap_t >= 50 billion` KRW.
7. `ADV20_t >= 3 billion` KRW, where `ADV20_t` is the MEDIAN of `Amount` over sessions
   `t-19 .. t` (a halted session counts as 0). The median, not the mean, so that one event day
   does not make a thin stock look liquid.
8. Order capacity: the intended order value is at most 0.5% of `ADV20_t` (section 2.7); an order
   above the cap is cut to the cap, not skipped.

Rules for candidates that rank the universe (for example "top 300 by traded value"): the rank is
computed among stocks passing 1-6 on day t, on a trailing window ending at t.
Rules for candidates that use index membership: only the point-in-time proxy membership, lagged by
one full rebalance, and the report must state how the proxy was built (a membership list built
from end-of-period market cap is look-ahead).

Look-ahead tests that the simulator must pass (Appendix B): truncation invariance (signals for day
t computed from a file cut at t equal those computed from the full file) and shift sanity
(delaying every signal by one session changes results smoothly, not from profit to nonsense).

### 1.12 Structural breaks to report against [VERIFY dates]
| Date | Change | Why it matters here |
|---|---|---|
| 2015-06-15 | daily limit 15% -> 30% | limit logic, return distribution |
| 2016-08-01 | regular session close 15:00 -> 15:30 | closing-auction clock time |
| 2019-05-30 | sell tax 0.30% -> 0.25% | costs |
| 2020-03-16 .. 2021-05-02 | short-selling ban | short-horizon reversal behaves differently |
| 2021-01-01 / 2023-01-01 / 2024-01-01 / 2025-01-01 | sell tax 0.23% / 0.20% / 0.18% / 0.15% | costs |
| 2023-01-25 | tick table narrowed and unified | spread, fill rule in ticks |
| 2023-06-26 | first-day band for new listings widened | listing-age rule |
| 2023-11-06 .. 2025-03-30 | short-selling ban | as above, covers part of HOLD |
| 2025-03-04 | alternative venue (NXT) opens: pre-market 08:00-08:50, after-market to 20:00 | KRX-only `Volume/Amount` understate liquidity from here; price discovery before the KRX open |
| 2026-01-01 | sell tax back to 0.20% | costs |
| 2026-09-14 | KRX after-market 16:00-20:00 opens, old after-hours single-price session abolished | check that `Close`, `High`, `Low`, `Amount` of the file are still regular-session values |

Requirements that follow:
- Confirm with the data provider that the file's OHLC and `Amount` are regular-session KRX values
  on both sides of 2025-03-04 and 2026-09-14. If the `Close` after 2026-09-14 is an after-market
  price, signals "after the close" and the closing-auction fill both change meaning, and the last
  three months of HOLD must be rebuilt from regular-session data or dropped (decide before the
  holdout run, write the decision in the change log).
- Simulated orders go to KRX only. Production orders must be routed the same way (not smart
  routing), or the forward test is not a test of the backtest.
- The absolute liquidity floor is applied to KRX-only `Amount`, which is the conservative
  direction after 2025-03-04. The report shows the number of eligible stocks per year.

### 1.13 Index and benchmark data
- KOSPI and KOSDAQ price indices, daily open and close.
- Benchmark `B` of a candidate is fixed by the universe written in its spec, before validation:
  KOSPI-only universe -> KOSPI; KOSDAQ-only -> KOSDAQ; both markets -> a 50/50 blend rebalanced
  daily (`r_B = 0.5 r_KOSPI + 0.5 r_KOSDAQ`). No other benchmark may be substituted later.

### 1.14 If only the fallback file is available
Split-adjusted OHLCV of point-in-time top-200 / top-150 members has no raw prices, so:
- tick logic is replaced by a relative margin: "one tick through" becomes "0.25% through";
- limit lock: `O = H = L = C` and `ret >= +29%` (upper) or `<= -29%` (lower);
- halt: volume 0;
- the universe is the lagged membership itself; delisted members must be in the file;
- every result is labelled "fallback-grade". The holdout may be opened only on full-grade data.

---

## 2. Fill model on daily bars

### 2.0 Principles
1. Every ambiguity is resolved against the strategy.
2. A resting limit order fills at its limit price only if the market traded THROUGH it by at least
   one tick (queue position is unknown and a touch fills the best outcomes only on paper).
   Touch fills are an optimistic variant that is reported and never used for a decision. This is
   stricter than the lead's base convention; I recommend making it the base because a +3% target
   with a 0.1% to 0.25% tick is exactly the case where touch fills flatter the win rate.
3. An order can use only what was known when it was placed. A decision that needs the close of
   session t executes at the open of t+1 or later.
4. All simulated fills are clipped to `[D_t, U_t]`.
5. Execution logic runs on RAW prices; adjusted prices are for indicators only.

### 2.1 Slippage, impact, costs
Auction fills (market-on-open buy, market-on-open sell, market-on-close sell, and any limit order
that is filled by an auction at a price better than its limit) pay
`s = s0 + Y * sigma20 * sqrt(Q / ADV20)`
where `Q` is the order value in KRW, `ADV20` and `sigma20` (standard deviation of `ret` over the
last 20 sessions) are taken on the signal day.

| Cost set | `s0` per side | `Y` | Commission per side | Sell tax |
|---|---|---|---|---|
| C1 base | 0.10% | 1.0 | 0.015% [VERIFY account rate] | `max(actual, 0.20%)`, table below |
| C2 stress | 0.25% | 2.0 | 0.015% | same |
| C0 zero-slippage (diagnostic only) | 0 | 0 | 0.015% | same |

Sell tax used: 0.30% before 2019-05-30; 0.25% from 2019-05-30; 0.23% in 2021-2022; 0.20% from
2023-01-01 onward (the actual 0.18% of 2024 and 0.15% of 2025 are raised to 0.20%, the rate in
force now, so that the two cheapest years do not flatter a forward estimate) [VERIFY the dates].

Passive fills at the limit price (target sell at T, resting limit buy at L) pay no slippage; the
one-tick trade-through rule is their cost.

With the 0.5% capacity cap, a typical `sigma20` of 3% gives a worst-case base slippage of about
0.31% per side; a 0.1%-of-ADV order pays about 0.20% per side. Round trip under C1 for an auction
entry and a target exit: about 0.10-0.30% (entry) + 0.03% + 0.20% = roughly 0.35-0.55%.

### 2.2 Buy orders (entry session `e`, placed in the pre-open batch)

B-MOO, market-on-open buy:
| Condition on session e | Result |
|---|---|
| halted, `bad_bar`, or `ca_day` | no fill, order dead (no retry) |
| `Open >= U_e` and `Low >= U_e` (locked at the upper limit all day) | no fill |
| `Open >= U_e` and `Low < U_e` (opened at the limit, lock broke later) | filled at `U_e`, full size |
| otherwise | filled at `min(U_e, Open * (1 + s))` |

The third row is the adverse-selection case: a market buy queued at the upper limit is filled when
sellers finally appear, which is when the lock breaks. Missing the winners and catching the
breakers is the honest assumption.

B-LMT, limit buy at `L = down(...)`, day order, rests all session (this type also covers the
"marketable limit with a cap", for example `L = down(ref_e * 1.03)`, which is the recommended way
to send an opening buy because it bounds the gap and the cash reserve):
| Condition on session e | Result |
|---|---|
| halted, `bad_bar`, or `ca_day` | no fill |
| `Open <= L - tick` | auction fill at `min(L, Open * (1 + s))`, `entry_type = auction` |
| `Open >= U_e` and `L >= U_e` | as B-MOO rows 2-3 |
| else `Low <= L - tick` | fill at `L`, `entry_type = intraday` |
| else | no fill, order expires at the close |

`L` is capped at `U_e` and floored at `D_e` (the exchange rejects prices outside the band).
There is no "cancel if not filled at the open" order type in this protocol: the cancel would run
at 09:01-09:05 and a daily bar cannot tell whether the price came back to `L` before or after it.

### 2.3 Sell orders

S-TGT, target limit sell at `T = up(entry_fill * (1 + x))`, day order, re-placed every session:
| Situation | Result |
|---|---|
| any session, halted | no fill |
| session after the entry day, `Open >= T + tick` | fill at `max(T, Open * (1 - s))`, `exit_reason = target_gap` |
| session after the entry day, else `High >= T + tick` | fill at `T` |
| entry day, `entry_type = auction` (sell order goes in at 09:01-09:05) - BASE | fill at `T` if `High >= T + tick` |
| entry day, `entry_type = auction` - variant E0 | fill at `T` only if `Close >= T` |
| entry day, `entry_type = intraday` (sell order goes in at the 15:20 batch) | fill at `T` only if `Close >= T` |
| otherwise | no fill |

Why E0 exists: the day's high of a gap-and-fade stock is often printed in the first minutes, before
a cron-driven sell order is in the book, and a daily bar cannot show it. E0 is a mandatory stress
(section 5), and a candidate that earns more than half of its gross profit from entry-day target
fills must pass every criterion under E0, not only under the base.

S-MOO, market-on-open sell (used for the close-based stop, the time exit at the next open, the
post-halt exit and every carried exit):
| Condition | Result |
|---|---|
| halted | no fill, carried to the next session |
| `High <= D_t` (whole session at the lower limit) | no fill, carried, `limit_lock_days += 1` |
| otherwise | fill at `max(D_t, Open * (1 - s))` |

S-MOC, market-on-close sell (the unfilled target is cancelled at the 15:20 batch and replaced by a
market order in the closing auction):
| Condition | Result |
|---|---|
| the target filled earlier in the session under S-TGT | that fill stands |
| halted | carried as S-MOO |
| `Close <= D_t` (closing at the lower limit) | no fill, carried as S-MOO |
| otherwise | fill at `max(D_t, Close * (1 - s))` |

The conversion decision may depend only on the calendar (holding-day count), on data up to t-1 and
on whether the target has already filled. It may never depend on the close of session t.
If the broker API offers the exchange's conditional limit order (a limit order that the exchange
itself turns into a market order in the closing auction), the target of the time-exit session is
sent as that order type in the morning and no 15:20 batch is needed; the daily-bar rule is the same.

Close-based stop: after the close of t, if raw `Close_t <= S` with `S = up(entry_fill * (1 - y))`,
the position is sold by S-MOO on t+1 and no target order is placed on t+1. The realised loss is
whatever the next open is; the stop level is not a loss cap. Report the distribution of
`exit return - nominal stop` (gap-through).

### 2.4 Halt while holding
- The position is valued at the last close, keeps its slot and its capital, and its holding-day
  count keeps running.
- On the first tradable session after one or more halted sessions the position is sold by S-MOO
  whatever its other rules say (`exit_reason = post_halt`).
- A second NAV series ("stress NAV") values every position halted for more than 5 sessions at 50%
  of its last close until it is resolved. Both drawdowns are reported; the owner criterion uses the
  base NAV, the stricter criterion M5 uses the stress NAV.

### 2.5 Delisting while holding
If a held code has no row on session t and no later row in the file, the position is closed on t:
- value 0 if the code's last row was halted or any of its last 10 rows was a no-limit session (1.9);
- otherwise value = last close x 0.98 (merger, tender offer, transfer of listing);
- `exit_reason = delisted`. Stress variant: value 0 in every case.
A code with a gap (no row on t but rows later) is a data error to be resolved in the data audit,
not a rule.

### 2.6 Same-bar ambiguity
| Combination inside one session | Resolution |
|---|---|
| target and CLOSE-based stop, session after entry | the target fill stands (the order rested all session; the stop only looks at the close) |
| target and INTRADAY stop | stop first |
| intraday limit entry and target | target only if `Close >= T` |
| intraday limit entry and intraday stop | stop is hit if `Low <= S` (the low is at or after the fill) |
| auction entry and target on the entry day | base: `High >= T + tick`; E0: `Close >= T` |
| auction entry and intraday stop on the entry day | stop is hit if `Low <= S`; then no target fill that day |

### 2.7 Own price impact, capacity, partial fills
- Account size `K0` = the capital the owner plans to commit; if it is not given, 50,000,000 KRW.
- Order cap at order time: order value <= 0.5% of `ADV20` on the signal day (cut, not skipped).
- Ex-post participation cap: filled value <= 2% of the fill session's `Amount`. A buy above the
  cap is cut to the cap. A sell above the cap is cut and the remainder is carried to the next
  session as S-MOO. (Using the fill session's volume only to REDUCE fills is not look-ahead in the
  strategy's favour.)
- Impact: the `Y * sigma20 * sqrt(Q / ADV20)` term of 2.1.
- Otherwise fills are all-or-nothing. Queue position for resting orders is represented by the
  trade-through rule, not by partial fills.
- Capacity report: the frozen finalist is re-run at 10, 50, 100 and 300 million KRW. Integer
  shares (3.3) hurt at the small end, impact and the caps at the large end.
- The opening and closing auctions are a small share of the day's value and the file does not show
  it. The impact term is therefore an assumption, and measuring the true auction share is a forward
  test item (section 8).

### 2.8 Tick rounding
- Sell limit prices are rounded UP (`up`), buy limit prices DOWN (`down`), the stop level UP.
- With rounding, a nominal +3.00% target is a realised +3.00% to about +3.25%; this satisfies the
  owner's "+3% to +5%" requirement and makes the target slightly harder to reach, never easier.
- A candidate whose nominal target is 5% must use `x <= 0.0475` if the lead reads the upper bound
  strictly; decide this once, before the first trial.

### 2.9 Intraday stop (flagged variant only, needs live monitoring that does not exist today)
| Condition | Result |
|---|---|
| `Open <= S` | fill at `max(D_t, Open * (1 - s))` |
| else `Low <= S` and not locked at the lower limit all session | fill at `max(D_t, S * (1 - s_stop))`, `s_stop` = 0.30% (C1) or 0.60% (C2) |
| target also inside the bar | stop first |
A candidate that only passes with the intraday stop is reported as "not executable on the current
infrastructure" and cannot be the holdout strategy.

### 2.10 Fill and cost variants that every report must show
| Code | Meaning | Use |
|---|---|---|
| BASE | trade-through fills, entry-day rule base, costs C1 | all primary decisions |
| E0 | BASE but no entry-day target fill unless `Close >= T` | mandatory stress |
| C2 | BASE with stress costs | mandatory stress |
| WORST | E0 and C2 together, delisting value 0, stress NAV | reported; criterion M5 |
| TOUCH | fills on touch, costs C1 | reported as the optimistic bound only |
| C0 | BASE fills, no slippage | to compute the breakeven cost |

---

## 3. Portfolio simulation

### 3.1 Protocol bounds on what a candidate may declare
- Long only, cash account, no leverage. Cash is never negative. Idle cash earns 0%.
- `5 <= N_slots <= 20`; position notional at order time <= 20% of NAV.
- Maximum holding period `H_max <= 10` sessions (it is a short-term system; the time exit is
  mandatory so that a missed target cannot turn a trade into an investment).
- One position per code, no averaging down, no pyramiding.
- A market filter, a cool-down, a daily cap on new entries and volatility-scaled sizing are
  allowed; each numeric setting counts as a parameter (5.2).

### 3.2 Exact event order of session t
State carried from t-1: cash, positions (code, shares, entry date, entry fill, entry type, T, S,
days held, pending exit type), and the entry orders created in step G6 of t-1.

A. Pre-open (08:30-08:59). Known: everything up to the close of t-1, plus `ref_t`, `U_t`, `D_t`.
   1. Corporate actions: adjust held positions with `step_t` (1.3). Cancel entry orders whose
      entry session is a `ca_day`.
   2. Delisting: close positions under 2.5.
   3. Exit orders: positions with a pending exit get S-MOO. Every other position gets S-TGT.
   4. Entry orders (B-MOO or B-LMT) go in with the share quantities fixed in G6 of t-1.
B. Opening auction (09:00), evaluated in this order:
   1. S-MOO fills.
   2. S-TGT gap fills (`Open >= T + tick`).
   3. Entry fills in the auction (B-MOO, and B-LMT with `Open <= L - tick`).
   Proceeds of B1-B2 are NOT available to B3; the orders were sized on the cash of t-1.
C. 09:01-09:05 batch: S-TGT orders for the positions opened in B3.
D. Continuous session, evaluated in this order:
   1. Resting B-LMT fills (`Low <= L - tick`).
   2. S-TGT fills of positions held since before t.
   3. S-TGT fills of positions opened in B3 (base rule or E0).
   4. Intraday-stop variant only: stops, with precedence over D2-D3.
E. 15:20 batch: positions whose time exit is "market-on-close today" and whose target has not
   filled get S-MOC. Positions opened in D1 get S-TGT in the closing auction (fills only if
   `Close >= T`).
F. Closing auction (15:30): S-MOC fills under 2.3.
G. After the close:
   1. All unfilled day orders expire; their reserved cash is released.
   2. Mark to market at raw `Close_t` (halted: last close). `NAV_t = cash + sum(shares * Close_t)`.
   3. `days_held += 1` for every position open at the close (halted sessions count).
      The entry session is day 0.
   4. Close-based exits from `Close_t`: stop -> pending S-MOO; time exit "open of day N+1" ->
      pending S-MOO; position halted today -> pending S-MOO for the first tradable session.
   5. Universe (1.11), signals and ranking from data up to and including t.
   6. Sizing and creation of the entry orders for t+1 (3.3).

### 3.3 Sizing, cash and buying power
- Slot notional `A_t = NAV_t / N_slots` (equal weight is the default; with volatility scaling the
  candidate's formula replaces `A_t`, capped at 20% of NAV).
- `free_slots = N_slots - (positions open at the close of t)`. A position with a pending exit
  still counts: its cash does not exist yet when the pre-open orders go in.
- `cash_avail = cash_t`.
- Going down the ranked signal list while `free_slots > 0` (and under the daily cap if declared):
  1. `q = min(A_t, 0.005 * ADV20_t)`.
  2. Reference price `p_ref` = `L` for B-LMT, raw `Close_t` for B-MOO.
     Reserve price `p_res` = `L` for B-LMT, `up(Close_t * 1.30)` for B-MOO, because brokers size
     the buying power of a market order at the upper limit price [VERIFY for this account: this
     single fact changes how much of the account an opening market order can deploy; if it is
     wrong, replace `p_res` by `Close_t` before the freeze].
  3. `shares = floor(q / p_ref)`. If `shares * p_res > cash_avail`, set
     `shares = floor(cash_avail / p_res)`.
  4. If `shares == 0` or `shares * p_ref < 0.5 * q`, skip this signal and continue with the next.
  5. Otherwise create the order, `cash_avail -= shares * p_res`, `free_slots -= 1`.
- Shares are integers. The reserve of an unfilled order is released in G1; a filled order pays its
  actual cost.
- A second set of results uses fixed notional per trade (no compounding) so that the compounding
  of a high-turnover system does not hide a thin edge.

### 3.4 Ranking of competing signals
By the candidate's declared score (data up to t), best first. Ties: higher `ADV20_t` first, then
the smaller code string. The ranking variable and its direction are part of the frozen spec.

### 3.5 Re-entry
- A signal for a code that is held, or that has an entry order pending, is ignored.
- A code sold on session t can be bought again on t+1 at the earliest, and only on a new signal.
- After a stop exit the candidate's declared `cooldown_stop` (sessions, default 0) applies.
- An unfilled entry order is never retried on its own; only a new signal creates a new order.

### 3.6 Costs and trade accounting
- Buy: `cash -= shares * fill * (1 + c)`. Sell: `cash += shares * fill * (1 - c - tax_t)`.
- `net_ret = (net sell proceeds - gross buy cost) / gross buy cost`.
- `raw_ret` = the same with bar prices (no slippage, no commission, no tax);
  `c0_ret` = fills without slippage but with commission and tax.
- Breakeven extra cost of a result = the uniform additional round-trip cost (percent of notional)
  that brings the mean `net_ret` to zero = the mean `net_ret` itself.

### 3.7 Outputs (identical files from any two implementations)
Trade log, one row per trade: `trade_id, code, name_at_entry, market, signal_date, entry_date,
entry_type, order_type, entry_bar_price, entry_fill, shares, notional, rank, n_signals_that_day,
target, stop, exit_date, exit_reason, exit_bar_price, exit_fill, days_held, raw_ret, c0_ret,
net_ret, net_pnl_krw, slippage_krw, commission_krw, tax_krw, bench_ret_same_window, adv20, sigma20,
marcap, flags`.
`exit_reason` is one of `target, target_gap, stop_close, stop_intraday, time_moc, time_moo,
post_halt, delisted, period_end`; flags include `ca_while_held, limit_lock_days, halted_days,
capacity_cut, participation_cut, entry_day_target`.
Daily log: `date, nav, stress_nav, cash, exposure, n_positions, n_entries, n_exits, strategy_ret,
bench_ret`.
`bench_ret_same_window` uses the index open for fills at the open and the index close for fills
during or at the end of the session.

### 3.8 Parallel runs that every finalist needs
| Run | Definition | Purpose |
|---|---|---|
| All-signals event study | every signal becomes a unit-notional trade with the same orders and exits; no slots, no cash limit; one open trade per code | expectancy of the signal itself, free of slot luck |
| Random-slot Monte Carlo | 500 portfolio runs in which the rank is a random permutation of the same day's signals | how much of the result is the ranking, how wide the slot lottery is |
| Staggered starts | 20 portfolio runs starting on sessions 1..20 of the period | path dependence of slot occupancy |
| Placebo entries | 1,000 sets; each real trade is replaced by a random stock that passes the candidate's universe filters (not its signal) on a random session of the same calendar year; same order type and exits | does the entry signal add anything beyond the exit structure? |
| Same-date placebo | as above but on the same entry date | attribution only: selection versus timing |

---

## 4. Statistics

The return profile to expect is many small wins capped at +3% to +5% and a fat left tail (gaps
through the stop, limit-down locks, halts). Averages and win rates alone are misleading for that
shape, so the tail block (4.3) is as mandatory as the mean.

### 4.1 Trade level
- Counts: trades, distinct entry dates, distinct codes, trades per year.
- Expectancy = mean `net_ret`. Also median, standard deviation, win rate, average win, average
  loss, payoff ratio, profit factor.
- Breakeven win rate = `avg_loss / (avg_win + avg_loss)` on net returns, and the margin
  `win_rate - breakeven_win_rate`. A 70% win rate means nothing if the breakeven is 72%.
- Day-averaged expectancy: the mean over entry dates of that date's mean `net_ret` (each date
  weighs 1). If it is far below the trade-weighted mean, a few crowded days carry the result.
- Market-adjusted expectancy: mean of `net_ret - bench_ret_same_window`.
- Breakdown tables: by exit reason, holding day, market, market-cap tercile, `ADV20` tercile,
  calendar year, weekday of entry, benchmark regime (above or below its 200-session average;
  terciles of its trailing 20-session return; terciles of its 20-session realised volatility).
- Cluster-robust t-statistic. With clusters g, `n_g` trades and return sum `S_g` in cluster g,
  `m = sum(S_g) / sum(n_g)`, `e_g = S_g - m * n_g`,
  `Var(m) = G/(G-1) * sum(e_g^2) / (sum(n_g))^2`, `t = m / sqrt(Var(m))`.
  Computed twice: clusters = entry dates, and clusters = consecutive non-overlapping blocks of 5
  sessions counted from the period start (holding periods overlap across days, so the day
  clustering alone is too kind). The reported t is the SMALLER of the two.
- Cluster bootstrap confidence interval: resample clusters with replacement (as many as there
  are), 10,000 replications, statistic = `sum of returns / number of trades` in the resample.
  Report the 2.5% and 97.5% percentiles and the one-sided 5% lower bound `LCB95`. Both
  clusterings; the reported `LCB95` is the lower one.
- Design effect = `(SE_cluster / SE_iid)^2`, reported, so the reader sees how far 800 trades are
  from 800 independent observations.
- Breakeven extra round-trip cost (3.6), and the same number under C0 fills (how much total
  slippage the raw edge can absorb).

### 4.2 Portfolio level
- Daily return `r_t = NAV_t / NAV_{t-1} - 1` on every session, cash days included.
- Total return, CAGR, annualised volatility, Sharpe from daily returns (`x sqrt(252)`) and from
  calendar-month returns (`x sqrt(12)`), cash rate 0. The reported Sharpe is the smaller. Sortino.
- Exposure `w_t` = invested value / NAV at the close; mean exposure; share of sessions with a
  position; mean number of positions; slot utilisation.
- Turnover = buy notional per year / mean NAV. Cost drag per year = (slippage + commission + tax)
  per year / mean NAV. Return per unit of exposure = CAGR / mean exposure.
- Two skill series against the benchmark return `b_t`:
  `xA_t = r_t - mean(w) * b_t` (removes the average market exposure, keeps timing and selection),
  `xB_t = r_t - w_{t-1} * b_t` (removes the market exposure held each day, keeps selection only).
- Alpha regression `r_t = a + b0 * b_t + b1 * b_{t-1} + e_t`, Newey-West with 5 lags.
- Drawdown on the daily closing NAV: depth, start, trough, recovery date, longest time under
  water; the same for the stress NAV; Ulcer index; Calmar = CAGR / |max drawdown|.
- Stationary bootstrap of the daily returns (mean block 10 sessions, 10,000 replications, also 5
  and 20 as sensitivity): confidence intervals of CAGR and Sharpe, and the distribution of the
  maximum drawdown. Report the median and the 95th percentile of the bootstrap drawdown: the
  realised drawdown is one draw, the 95th percentile is what the owner should be ready for.
- Per calendar year: trades, win rate, expectancy, NAV return, benchmark return, exposure, worst
  drawdown inside the year.

### 4.3 Tail measures
- Trade level: 1st and 5th percentile of `net_ret`; CVaR5 (mean of the worst 5%); worst trade;
  share of trades below -10% and below -20%; for stop exits the distribution of
  `exit return - nominal stop`; number of limit-lock days and halted days while holding; number
  and P&L of `post_halt` and `delisted` exits; left-tail share = loss of the worst 5% of trades /
  total loss of all losing trades; tail ratio = `|CVaR5| / avg_win` (how many wins one tail trade
  eats).
- Portfolio level: skewness and excess kurtosis of daily and monthly returns; worst day, worst 5
  sessions, worst month; mean strategy return and mean exposure on the benchmark's worst 5% of
  days; largest number of stop exits on one day; longest losing streak in trades and in sessions.
- Scenario line: maximum exposure observed x (-30%) = the loss if every position opens at the
  lower limit on the same morning. It is a number the owner must have seen before going live.

### 4.4 Multiple-testing statistics
- Ledger counts: `N_total` trials, trials per family. Average pairwise correlation `rho` of the
  trials' `xA` series; effective number of trials `N_eff = rho + (1 - rho) * N_total`.
- Deflated Sharpe ratio (Bailey and Lopez de Prado, 2014) on the TRAIN `xA` series of a finalist,
  per-session (not annualised) Sharpe `SR`, `T` sessions, skewness `g3`, kurtosis `g4`,
  `V` = variance of the per-session Sharpe across all ledger trials, `gamma` = 0.5772:
  `SR0 = sqrt(V) * ((1 - gamma) * Phi^-1(1 - 1/N_eff) + gamma * Phi^-1(1 - 1/(N_eff * e)))`,
  `DSR = Phi((SR - SR0) * sqrt(T - 1) / sqrt(1 - g3 * SR + (g4 - 1)/4 * SR^2))`.
- Reality check (White, 2000, with the studentised statistic of Hansen, 2005) over all ledger
  trials of a family on TRAIN: statistic `max_k sqrt(T) * mean(xA_k) / sd(xA_k)`; null
  distribution from 5,000 stationary-bootstrap resamples (mean block 10, the same resampled dates
  for all trials) of the re-centred series; p-value = share of resamples whose maximum is at least
  the observed one.
- Probabilistic Sharpe ratio for single pre-specified tests (validation, holdout):
  the `DSR` formula with `SR0 = 0`.
- Plateau ledger: the neighbour runs of 5.3, stored separately from the trial ledger.

### 4.5 Power statement
Before the validation run and again before the holdout run, the log records, from the earlier
periods' trade distribution (standard deviation, design effect, trades per year), the probability
that a strategy passes the numeric gates of the next stage if its true expectancy is (a) the
estimate so far and (b) half of it. If (b) is below 50%, the report must say that a failure is
weak evidence against the strategy. The failure is binding all the same.

---

## 5. Selection procedure

### 5.1 Steps
0. Data audit (1.3, 1.6, 1.12) and simulator acceptance tests (Appendix B) pass. Protocol frozen.
   Null calibration: 200 random-entry runs on TRAIN must give a mean `net_ret` within 0.15 point
   of minus the modelled round-trip cost; otherwise the simulator leaks or drifts and nothing else
   may run.
1. Exploration on TRAIN only. At most 5 mechanism families, each with a written rationale filed
   before its first run. At most 300 logged trials in total. Every trial is in the ledger.
2. Train gate: a configuration must meet every T-criterion of 5.4.
3. Nomination: at most 3 finalists, at most one per family (two from one family only if fewer than
   three families have a passer). If more pass, keep those with the highest 5th percentile of the
   bootstrap distribution of the C2 annualised return on TRAIN. Spec files (5.2), plateau grids
   (5.3) and the power statement are filed. From here on no parameter may change.
4. Validation: each finalist is run once on VALID. Gate: every V-criterion of 5.4.
5. Choice: among the finalists that pass, the one with the highest 5th percentile of the bootstrap
   distribution of the C2 annualised return on VALID goes to the holdout. Finalists within one
   percentage point of each other: fewer numeric parameters wins, then lower turnover.
   If no finalist passes, the study stops with "nothing passes" and the holdout STAYS SEALED.
   An unused holdout is worth more than a look at a strategy that already failed.
6. Holdout: the chosen strategy is run once on HOLD and once continuously on FULL.
   Gate: every H-criterion of 5.4 and every criterion of section 6.
7. Verdict, mechanically: PASS (all gates), FAIL (any gate), INCONCLUSIVE (fewer trades than the
   minimum; treated as not passed). There are no near misses and no rounding in favour.
8. After the holdout: no modified version of the same family may be re-tested on HOLD. A different
   family that never reached the holdout may use it once more, labelled "second look", with the
   holdout t-threshold raised from 1.65 to 2.0. A third look is not allowed; from then on only
   forward data counts.

### 5.2 Candidate spec file (filed before validation)
Universe filters beyond the protocol floor; signal definition; ranking variable; order type and
price formula; target `x` (3% to 5%); stop type and level; time exit and its variant; `N_slots`,
sizing formula, daily entry cap; market filter; cool-down; the full list of numeric parameters with
values (at most 8, the target, stop, holding period and slot count included); the neighbour grid of
each parameter; the declared benchmark; a paragraph on why the edge should exist and who is on the
other side of the trade; the regimes in which it is expected to lose; code commit and data hashes.

### 5.3 Parameter plateau
- Neighbours: each numeric parameter moved one step down and one step up with the others fixed.
  A step is 20% of the value for continuous parameters (rounded to the natural grid), 1 session
  for day counts up to 5, 20% rounded for longer look-backs, 1 slot for `N_slots` up to 10 (2
  above). The target is always evaluated at 3%, 4% and 5%, whatever its frozen value.
- Neighbour runs go to the plateau ledger and do not count as trials. Moving the centre to a
  better neighbour is a new trial and, after nomination, is forbidden.
- Requirements on TRAIN (BASE fills, C1 costs):
  P1. at least 80% of the neighbours have a positive expectancy and a positive total return;
  P2. the median neighbour expectancy is at least 60% of the centre's;
  P3. no neighbour has an expectancy below -0.10% per trade (no cliff next to the chosen value);
  P4. the expectancy is positive at all three targets 3%, 4%, 5%;
  P5. the centre is not an isolated peak: for at most half of the parameters may both neighbours
      lose more than 30% of the centre's expectancy.
- On VALID the same neighbours are run once for the pass/fail of V6 only.

### 5.4 Numeric gates (fixed now)

TRAIN gate (all required; BASE fills and C1 costs unless stated):
| Id | Criterion |
|---|---|
| T1 | at least 400 trades; at least 30 in each calendar year 2016-2021; at least 200 distinct entry dates |
| T2 | expectancy at least +0.30% per trade |
| T3 | cluster-robust t (the smaller of the two clusterings) at least 3.0 if the ledger holds at most 100 trials, at least 3.5 if it holds 101-300 |
| T4 | under C2: expectancy above 0 and total return above 0 |
| T5 | under E0: expectancy above 0 (all criteria under E0 if more than half of the gross profit comes from entry-day target fills) |
| T6 | NAV return positive in at least 5 of the 6 calendar years 2016-2021; no calendar year below -10%; 2015-H2 reported separately |
| T7 | maximum drawdown no worse than -20% (tighter than the owner's -25% to leave room for out-of-sample decay) |
| T8 | total return above the declared benchmark; cumulative `xB` not negative |
| T9 | net profit positive without the 5 most profitable stocks; positive without the 5 most profitable entry dates; no calendar month above 25% of the total net profit; if both markets are traded, each market's net profit is not negative |
| T10 | plateau P1-P5 |
| T11 | deflated Sharpe ratio at least 0.90; reality-check p-value of its family at most 0.10 |
| T12 | expectancy above the 95th percentile of the placebo-entry distribution (3.8) |
| T13 | all 20 staggered starts end with a positive total return; the all-signals event study has a positive expectancy, or, if it does not, the ranking cut-off is declared a parameter and passes the plateau |
| T14 | at most 8 numeric parameters; no intraday stop |
| T15 | skip-day stress (3% of sessions without any order batch, 200 draws): the median draw keeps a positive expectancy and at least 90% of the draws a positive total return |

VALID gate (all required, one run per finalist):
| Id | Criterion |
|---|---|
| V1 | at least 150 trades and at least 60 distinct entry dates |
| V2 | expectancy above 0, cluster-robust t at least 2.0, and at least 40% of the TRAIN expectancy |
| V3 | under C2: total return not negative; under E0: expectancy above 0 |
| V4 | total return above 0 and above the declared benchmark; maximum drawdown no worse than -20% |
| V5 | of the three sub-periods 2022, 2023 and 2024-H1, at least two positive and none below -8% |
| V6 | at least 70% of the plateau neighbours have a positive expectancy |
| V7 | net profit positive without the 5 most profitable stocks |
A validation expectancy more than twice the TRAIN value is flagged as regime luck in the report;
it is not a failure, and it is not a reason to prefer that finalist.

HOLD gate (all required, one run):
| Id | Criterion |
|---|---|
| H1 | at least 150 trades and at least 60 distinct entry dates (otherwise INCONCLUSIVE) |
| H2 | expectancy above 0 and `LCB95` above 0 (equivalent to a one-sided t of about 1.65) |
| H3 | under C2: holdout total return above 0 |
| H4 | under E0: holdout expectancy above 0 |
| H5 | holdout maximum drawdown no worse than -25% |
| H6 | cumulative `xB` above 0 on the holdout; calendar years 2025 and 2026 not both negative and neither below -12% |
| H7 | holdout net profit positive without its 5 most profitable stocks |
followed by the section 6 criteria on the FULL run.

Why these numbers: with a trade standard deviation near 4.5% and a design effect near 1.5, a
true edge of 0.5% per trade gives t of about 1.8 at 400 trades and 2.6 at 800. The validation and
holdout gates therefore reward breadth (many trades on many days) and will reject a thin or rare
edge even when it is real. That is deliberate: a thin or rare edge cannot be told from noise in a
2.5-year window, and the owner is better served by "not proven" than by a guess.

---

## 6. Pass criteria

### 6.1 The three owner-facing criteria (unchanged), with exact measurement
All on the single continuous FULL run of the holdout strategy, BASE fills, C1 costs, account size
`K0`, cash at 0%, no dividends.

O1. Beats its index over the full period and over each half.
- Strategy: `NAV_end / NAV_start - 1` of the window, NAV not reset between the halves.
- Index: the benchmark fixed in the spec (1.13), price return, from the close of the session
  before the window's first session to the close of its last session.
- "Beats" = strictly greater total return. No exposure scaling, no risk adjustment, no "per unit
  of capital used". The owner's alternative is to hold an index fund; time spent in cash is the
  strategy's own choice and earns nothing here.
- Windows: FULL 2015-07-01..2026-12-10, Half 1 2015-07-01..2021-03-31, Half 2
  2021-04-01..2026-12-10.
- Reported next to it, not part of O1: the same comparison against KOSPI alone, KOSDAQ alone and
  the realised market mix of the trades; `xA` and `xB` cumulative; Sharpe and drawdown of strategy
  and benchmark.
- A warning the lead should take to the owner BEFORE the freeze: Half 2 contains the 2025-2026
  rise of the KOSPI. A system that is in cash most of the time can have real stock-selection skill
  and still fail O1 in Half 2 against a KOSPI benchmark. If the owner means "beats the index per
  unit of risk" or "beats cash with less drawdown than the index", the criterion must be rewritten
  now; it may not be reinterpreted after the result.

O2. Maximum drawdown no worse than -25%: the largest peak-to-trough decline of the daily closing
NAV of the FULL run.

O3. Profit stays positive without the five most profitable stocks. Two computations, both must
hold: (a) attribution: sum the net KRW P&L per code over the FULL run, drop the five largest,
the rest must sum to more than 0; (b) re-simulation: re-run FULL with those five codes barred from
the universe, the final NAV must exceed the initial NAV.

### 6.2 Stricter criteria added for a short-term system (all required)
| Id | Criterion | Why |
|---|---|---|
| M1 | HOLD alone: total return above 0 under C2 (H3) | a high-turnover edge must survive a cost error |
| M2 | HOLD alone: expectancy above 0 with `LCB95` above 0, at least 150 trades on at least 60 dates (H1, H2) | the out-of-sample edge must be distinguishable from zero |
| M3 | E0: expectancy above 0 on FULL and on HOLD (H4) | the result must not depend on fills that a cron job cannot make |
| M4 | cumulative `xB` above 0 on FULL and on HOLD | the stocks picked must add something beyond being long on those days |
| M5 | WORST variant on FULL: total return above 0 and stress-NAV drawdown no worse than -30% | halts, delistings and both stresses together must not ruin the account |
| M6 | FULL CAGR above benchmark CAGR + 2.0 points | the price index omits roughly that much dividend, which the strategy rarely collects |
| M7 | FULL net profit positive without the 5 most profitable entry dates; no calendar month above 25% and no single code above 10% of the total net profit | a short-term rebound system can live off a handful of crash days |
| M8 | FULL: at least 8 of the 11 calendar years 2016-2026 positive, none below -12%, no two consecutive negative years | consistency, not one great year |
| M9 | O1-O3 also hold at three times the account size `K0` | the result must not sit at the edge of its own capacity |
| M10 | no intraday stop; every order type is one of section 2 | executability on the existing infrastructure |

### 6.3 What a pass does and does not mean
A pass means: under conservative daily-bar fills this rule set had a positive after-cost
expectancy in three separate periods, the last of them untouched, and it is worth a forward paper
test. It does not mean the strategy will be profitable. A fail or an inconclusive result is
reported as "nothing passes" without softening.

---

## 7. Ways this study could fool us, and what stops each one

| # | How we get fooled | Countermeasure enforced by the simulator or the protocol |
|---|---|---|
| 1 | Survivorship: only stocks alive today are tested; the failures that hurt a dip-buyer most are missing | full KRX file with delisted codes; the report counts trades in codes that later delisted; delisting and halt loss rules 2.4-2.5; offline audit 1.9 |
| 2 | Look-ahead in the universe: today's index membership, today's name, liquidity measured over the whole sample | point-in-time universe 1.11 from rows up to t; names and codes as of day t; truncation-invariance test (Appendix B1) |
| 3 | Backward-adjusted prices used in level rules (price floor, tick, limit) leak future splits | level rule 1.3-6: levels from raw same-day prices, indicators scale-free; the truncation test catches violations |
| 4 | A missed or false corporate action: a missed one looks like a crash and triggers a "dip" entry, a false one erases a real move | factor acceptance checks 1.3; cross-check against `Stocks` and an independent adjusted file; no entry on a CA day and 5 sessions after |
| 5 | Using the close of t to trade at the close of t, or the day's high/low to choose that day's order | fixed event order 3.2; rule 2.0-3; every order carries the timestamp of its information set and the simulator asserts it is earlier than the fill |
| 6 | Touch fills: the target counts as sold when the high merely equals it; limit buys fill at the low of the day | one-tick trade-through is the base (2.0-2); TOUCH is shown only as the optimistic bound |
| 7 | Entry-day target fills that a cron-driven sell order could not have caught (the spike happens before 09:05) | E0 stress is mandatory (T5, V3, H4, M3); entry-day fills are flagged in the trade log; phantom-fill rate measured in the forward test |
| 8 | Order of target and stop inside one bar chosen in our favour | table 2.6: intraday stop first; intraday entry needs `Close >= T`; no discretion left |
| 9 | Buying at the open of a stock locked at the upper limit, selling into a lower-limit lock | lock rules 2.2 and 2.3; a broken upper lock fills at the limit price; locked exits are carried and counted |
| 10 | Halts and delistings while holding disappear, or stale marks hide the drawdown | 2.4 forced exit after a halt, 2.5 delisting values, stress NAV, criterion M5 |
| 11 | The backtest buys administrative-issue, warning, overheated or liquidation-trading names that the real account would never or could never trade | proxies 1.9-1.10; hand check of the 50 worst trades; real flags mandatory in the forward test and the blocked-signal rate compared with the proxies |
| 12 | The official open is assumed for any size; our own order would have moved a thin opening auction | impact term 2.1, 0.5% of ADV cap, 2% participation cap, capacity runs, criterion M9, auction-share measurement in the forward test |
| 13 | Costs too low: flat basis points that ignore the tick, the tax history, and the cash a market order blocks | cost sets C1/C2 with tax floor 0.20%, strict fills in ticks, reserve at the upper limit 3.3, breakeven cost reported, gates T4, V3, H3 |
| 14 | Money that does not exist: same-morning sale proceeds fund same-morning buys, fractional shares, hidden margin | 3.2 step B (proceeds not reusable in the same auction), integer shares, cash never negative |
| 15 | The win-rate illusion: a +4% target with a wide stop wins about two times in three on random entries and still has zero expectancy | breakeven win rate next to the win rate (4.1); placebo-entry test T12; expectancy, not win rate, in every gate |
| 16 | Slot luck: the portfolio takes 5 of 40 signals and the reported run happened to take good ones | all-signals event study and 500 random-slot runs (3.8), gate T13 |
| 17 | Start-date luck in a path-dependent portfolio | 20 staggered starts, gate T13 |
| 18 | Many variants, the best one reported | automatic trial ledger, 300-trial budget, t >= 3.0/3.5, deflated Sharpe and reality check (T3, T11), at most 3 finalists |
| 19 | Choosing the best of three on validation is itself a fit | the validation estimate is never quoted as the expected return; only the single holdout run is; choice by lower bound, not by mean (5.1-5) |
| 20 | The holdout is not really sealed: earlier studies ran through 2026 and everyone knows the 2025-2026 path | 0.4 declares it; loader date cap and single-use runners 0.2; every design element needs a reason available on TRAIN; the forward test is named as the only clean evidence |
| 21 | Benchmark shopping after the fact (KOSDAQ fell, KOSPI soared) | benchmark fixed by the spec's universe before validation (1.13); all other comparisons shown but not usable for O1 |
| 22 | Profit comes from five stocks, five crash-rebound days, or the 2020-2021 retail boom | O3, T9, M7, M8, year tables, results with and without 2020-03..2021-06 shown |
| 23 | Structural breaks: narrower ticks from 2023, a second venue from 2025-03, after-hours trading from 2026-09, short-selling bans, tax changes | break table 1.12; KRX-only routing; regular-session check of the file; results reported per regime |
| 24 | Data errors create the best trades (a bad low, a zero, a misplaced decimal) | `bad_bar` rule 1.2, limit self-check 1.6, hand inspection of the 20 best and 20 worst trades and of every trade above +10% or below -25% |
| 25 | Ex-dividend drops at year end and ex-rights days read as "oversold" | CA quarantine; results shown without entries in the last 5 and first 5 sessions of each calendar year |
| 26 | Presentation: compounded returns of a high-turnover system, gross numbers, the best cost set | fixed-notional results beside compounded ones (3.3); every table net of C1; the variant table 2.10 always complete |
| 27 | Rules moved after seeing results: a softer fill, a lower threshold, a shifted period boundary | freeze rules 0.3; hashes; change log; a post-result change voids the affected result |
| 28 | A simulator bug that happens to favour the strategy | acceptance tests (Appendix B), null calibration 5.1-0, cash-flow identity check, an independent slow reference implementation compared trade by trade |
| 29 | Reading an underpowered 2.5-year holdout as proof, in either direction | power statement 4.5 written before the run; 6.3 wording; forward test |
| 30 | Treating overlapping trades on the same days as independent observations | clustered t and clustered bootstrap, design effect reported (4.1) |
| 31 | The batch does not run: a missed morning means a missed exit, which the backtest never has | skip-day stress: 3% of sessions drawn at random have no order batch at all (entries lost, exits delayed one session); the finalist must keep a positive expectancy; incidents are a stop rule in section 8 |
| 32 | Paper-trading fills are themselves simulated by the broker's mock server | section 8 judges fills from recorded market prints with the section 2 rules, not from the mock server's reports |

---

## 8. Forward paper trading: what to monitor, and the stop rules

### 8.1 Set-up
- The frozen code of the holdout strategy, the same order types, KRX-only routing, the real
  designation flags from the broker API as hard entry blocks (administrative issue, investment
  warning and risk, short-term overheat, liquidation trading, halt).
- Evidence standard: fills are judged from recorded market data with the section 2 rules. For
  that, the system stores every day, for every stock with an order: the opening-auction price and
  volume, one-minute bars of the session, the closing-auction price and volume, the time each of
  our orders entered the book [VERIFY which of these the broker API returns for the current day].
- Reference values fixed at the start: `mu` = expectancy, `sd` = trade standard deviation, `deff`
  = design effect, all from the pooled VALID + HOLD trades (not TRAIN); `s_n = sd * sqrt(deff/n)`.
- Length: at least 60 sessions and at least 100 closed trades, whichever comes later; at most 250
  sessions.

### 8.2 What is monitored
| Item | Measure | Compared with |
|---|---|---|
| Edge | cumulative expectancy `m_n`, win rate, average win and loss, breakeven win rate | `mu`, `s_n`, backtest win rate |
| Phantom fills | share of model target fills that the minute data shows our order could not have received (price reached `T` only before the order was in the book, or only touched) | 0 in the model; E0 as the bound |
| Entry-day dependence | share of profit from entry-day target fills; time of the day's high after an opening entry | backtest share |
| Slippage | fill minus the official open or close, per side, in percent | C1 and C2 of 2.1 |
| Auction share | our order value / opening-auction value and / closing-auction value | the 0.5%-of-ADV assumption |
| Missed and partial fills | orders the model fills that the market did not, and the reverse | 0 |
| Replay | weekly re-run of the simulator on the realised daily bars: signal list, fills, P&L per trade | paper log |
| Flags | signals blocked by a real designation; how many of them the proxies of 1.10 had also blocked | proxy quality |
| Tail | worst trade, gap-through of stops, limit-lock days, halts while holding | backtest percentiles (4.3) |
| Drawdown and exposure | paper NAV drawdown, mean exposure, trades per month | backtest ranges |
| Regime | benchmark 20-session realised volatility and trend state | the range seen in 2015-2024 |
| Operations | batch run times, late or missing orders, API errors, VI-delayed opens at 09:01 | 0 incidents |
| Venue | difference between the other venue's pre-market price and the KRX open for our names | information only |

### 8.3 Stop rules (fixed now)
Checkpoints at 50, 100, 150 and 200 closed trades; between checkpoints only the hard stops act.
| Rule | Trigger | Action |
|---|---|---|
| S1 edge far below the backtest | at a checkpoint `m_n < mu - 2.5 * s_n` | terminate; the backtest does not describe reality |
| S2 no edge | at 200 trades `m_200 <= 0` | terminate |
| S3 drawdown | paper NAV down 12% from its peak / down 15% | pause new entries and review / terminate |
| S4 phantom fills | more than 10% of the last 30 model target fills were not obtainable | stop; all backtest numbers are replaced by their E0 versions and the gates re-read |
| S5 slippage | mean auction slippage of the last 30 fills above the C2 level | stop; re-read the gates under C2 only |
| S6 replay mismatch | signal match below 98% in a week, or paper P&L below replay by more than 0.15 point per trade over 30 trades | pause until explained in writing |
| S7 tail | one trade worse than the worst backtest trade, or two trades in 100 below the backtest 0.5th percentile | pause and review |
| S8 win rate | after 60 trades the win rate is below the realised breakeven win rate AND more than 10 points below the backtest win rate | terminate |
| S9 operations | a missed or late exit order is an incident; two incidents in 20 sessions | pause entries until fixed and tested |
| S10 flags | more than 10% of signals are blocked by real flags that the proxies missed | pause; re-run the backtest sensitivity without the proxy-missed class before continuing |
A terminated forward test is a FAIL of the strategy, reported as such. Restarting with changed
rules is a new strategy that needs its own forward test.

### 8.4 Go-live gate and pilot
Go live only if ALL hold: at least 100 closed paper trades over at least 60 sessions; `m_n > 0`
and `m_n >= mu - 1.5 * s_n`; phantom-fill rate at most 5%; mean slippage within the C1 model plus
0.05 point; replay match at least 98%; no open incident; paper drawdown never beyond 10%.
Pilot: 25% of the intended capital for the first 100 live trades, 50% for the next 100 if the live
expectancy is positive and at least half of `mu`, full size after that. Live kill switches: live
NAV down 15% from its peak, or rolling 200-trade expectancy at or below 0, or any rule S4-S10.
The account must be set to 100% cash margin so that no order can create unsettled credit.

---

## Appendix A. Constants fixed by this protocol

| Constant | Value |
|---|---|
| Random seed | 20261225 |
| Factor tolerance | 0.002 |
| CA quarantine | CA day + 5 sessions |
| Long-halt quarantine | halt run >= 5 sessions -> 60 sessions |
| No-limit-bar quarantine | 60 sessions |
| Recent-halt rule | 0 halted in last 20, at most 3 in last 60 |
| Listing age | 120 rows |
| Price floor / market-cap floor | 1,000 KRW / 50 billion KRW |
| Liquidity floor | median `Amount` of 20 sessions >= 3 billion KRW |
| Overheat proxy | +60% in 5 sessions or +100% in 15 sessions, plus 10 sessions |
| Order cap / participation cap | 0.5% of `ADV20` / 2% of the fill day's `Amount` |
| Slippage C1 / C2 | 0.10% + 1.0 x impact / 0.25% + 2.0 x impact per auction side |
| Intraday-stop slippage (variant) | 0.30% / 0.60% |
| Commission | 0.015% per side |
| Sell tax | 0.30% to 2019-05-29, 0.25% to 2020, 0.23% 2021-2022, 0.20% from 2023 (floor) |
| Trade-through | 1 tick |
| Delisting value | 0 after a halt or a no-limit bar, else 0.98 x last close; stress 0 |
| Stress mark of a halted position | 50% of last close after 5 halted sessions |
| Slots / position cap / holding cap | 5 to 20 / 20% of NAV / 10 sessions |
| Default account size | 50,000,000 KRW; capacity runs 10, 50, 100, 300 million |
| Bootstrap | 10,000 replications; stationary blocks of mean 10 sessions; clusters = entry date and 5-session blocks |
| Trial budget / finalists / holdout strategies | 300 / 3 / 1 |
| Parameters per candidate | at most 8 |
| Monte Carlo runs | 500 random-slot, 20 staggered starts, 1,000 placebo sets, 200 null-calibration runs, 200 skip-day draws |
| Skip-day stress | 3% of sessions |

## Appendix B. Simulator acceptance tests (must pass before the first trial)

| # | Test | Expected |
|---|---|---|
| B1 | Truncation invariance: signals and orders for 50 random days from files cut at that day | identical to the full-file run |
| B2 | Shift: all signals delayed by one session | results change smoothly; no jump from loss to large profit or back |
| B3 | Null calibration: 200 random-entry runs | mean `net_ret` within 0.15 point of minus the modelled round-trip cost |
| B4 | B-MOO, normal bar | fill = `Open * (1 + s)` |
| B5 | B-MOO, bar locked at the upper limit | no fill |
| B6 | B-MOO, opens at the upper limit, low below it | fill at `U`, full size |
| B7 | B-LMT with `Open == L` and `Low == L` / `Low == L - tick` | no fill / fill at `L` |
| B8 | S-TGT, session after entry, `Open >= T + tick` | fill at `max(T, Open * (1 - s))`, reason `target_gap` |
| B9 | S-TGT with `High == T` | no fill in BASE, fill in TOUCH |
| B10 | Opening entry, `High >= T + tick`, `Close < T` on the entry day | fill in BASE, no fill in E0 |
| B11 | Intraday limit entry, `High >= T + tick`, `Close < T` | no target fill that day |
| B12 | Close below the stop, next open gaps down 12% | exit at that open; loss beyond the stop level |
| B13 | S-MOO on a session locked at the lower limit, tradable next day | carried one session, `limit_lock_days = 1` |
| B14 | Three halted sessions while holding | `post_halt` exit at the first tradable open; day count includes the halt |
| B15 | Held code ends after a halt / ends after normal trading | value 0 / 0.98 x last close |
| B16 | 5:1 split while holding | shares x5, `T` and `S` /5 re-rounded, NAV continuous |
| B17 | Sale at the open and a buy signal for the same open with no other cash | the buy is not placed |
| B18 | B-MOO reserve | blocked cash = shares x upper-limit price; released at the fill |
| B19 | Price above the slot notional | signal skipped (0 shares) |
| B20 | Tick rounding at a band edge (entry 4,990, target 3%: 5,139.7) | target 5,140 (tick 10) |
| B21 | Period end with an open position; entry attempt inside the embargo | forced close flagged `period_end`; no entry |
| B22 | Two signals with equal score | higher `ADV20` first, then smaller code |
| B23 | Cash-flow identity | change of NAV = sum of trade P&L, to the won, every session |
| B24 | Tax by date | 0.30 / 0.25 / 0.23 / 0.20 on the right sides of each boundary |
| B25 | Independent reference implementation on a two-year sample | identical trade logs; every difference resolved in writing |

## Appendix C. Facts to verify before coding (I could not confirm these from inside this round)

1. `Changes` is signed and is the change against the exchange reference price; `Name` in the file
   is the name of that date.
2. The tick tables of 1.6 (both regimes, both markets) and the rounding of the limit prices
   (upper limit rounded down, lower limit rounded up).
3. The sell-tax dates and rates of 2.1 (the 2026 rate of 0.20% and the 2025 rates were confirmed
   from press reports on 2026-12-25; the 2019 start date was not), and the account's commission.
4. Buying power of a market buy order at this broker (blocked at the upper limit price or not),
   and that the account can be set to 100% cash margin.
5. That the file's `Open/High/Low/Close/Amount` are KRX regular-session values after 2025-03-04
   (second venue) and after 2026-09-14 (KRX after-market 16:00-20:00, reported in the press).
6. Order types of the broker API: market and limit in the opening auction; whether the exchange's
   conditional limit order (a limit order that becomes a market order in the closing auction) is
   available. If it is, the S-MOC conversion needs no 15:20 batch and the daily-bar rule of 2.3 is
   unchanged.
7. Dates of the first-day band change (2023-06-26) and of the short-selling bans in 1.12.
8. Whether the section field (`SECT_TP_NM`) can be recovered for a point-in-time KOSDAQ
   administrative-issue flag (1.10).
9. How the broker's mock (paper) server matches orders, and which intraday data the API returns
   for the current day (8.1).
10. The owner's intended account size `K0`, and whether "beats the index" means terminal wealth
    (as written in 6.1) or something risk-adjusted. Both before the freeze.

## Appendix D. Report template (one page per evaluated period)

1. Header: spec hash, code commit, data hashes, period, fill/cost variant, account size.
2. Variant table 2.10: trades, expectancy, t, `LCB95`, total return, CAGR, max drawdown for BASE,
   E0, C2, WORST, TOUCH, C0.
3. Trade block 4.1 and tail block 4.3.
4. Portfolio block 4.2 with the benchmark, `xA`, `xB`, exposure, turnover, cost drag.
5. Year table; market, size and liquidity breakdowns; exit-reason table.
6. Robustness: plateau table, random-slot distribution, staggered starts, placebo percentiles,
   skip-day stress, capacity runs, top-5 stocks / top-5 dates / top month removal.
7. Multiple-testing block: trial counts, `N_eff`, deflated Sharpe, reality-check p-value.
8. Gate table: every criterion id of 5.4 and section 6 with its number and PASS or FAIL.
9. Audit lists: trades in later-delisted codes, the 20 best and 20 worst trades, every flag count.
