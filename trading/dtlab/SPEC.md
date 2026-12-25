# dtlab fill model (specification, version 2)

Everything is computed on exchange days (rows) of KRX's daily all-stock file. A signal of row `t`
uses rows `0..t` only. Prices are unadjusted (`O H L C`); `adjf` makes them continuous over
corporate actions: `A(x, d) = x[d] * adjf[d]`. Returns are measured on adjusted prices.
Every order is sent to KRX (never smart-routed) by a batch that runs at fixed times; nothing here
needs intraday monitoring. Version 2 follows the engine review of 2026-12-25 (trade-through fills
and the real sell tax in the base costs, the opening-auction limit order, halt and delisting rules,
cash blocked by open orders, the exchange's lower-limit formula, no row limit on a waiting sell).

## Panel fields per row d and code n
`open high low close` (unadjusted; open/high/low are 0 on a halted row), `volume`, `amount` (KRW),
`stocks` (listed shares), `ref` (reference price of the day = close - Changes: the previous close, or
the exchange's reset price on an ex-date), `present` (the code has a row), `tradable` (present and
open, high, low, volume > 0), `market` (1 KOSPI, 2 KOSDAQ), `step`, `adjf`, `reopen`.

`step`: `ref / previous row's close` when that differs from 1 by more than 0.002, else exactly 1.0,
with two exceptions that keep real price moves out of the factor:
- the row is tradable, the previous row of the code was not tradable (halted), and `ref == open`
  (the stock was reopened by auction): if `stocks` equals the previous row's `stocks` within 0.1%,
  `step = 1.0` (the gap is a return); otherwise the step is kept and `reopen` is true for that row;
- the market code differs from the previous row's and the step is within 0.006 of 1: `step = 1.0`.
A code's first row has step 1. `adjf` = product of `step` of all LATER rows of the code (1.0 on the
last row). "The code's last row" = its last row with `present`.

## Exchange rules
Tick size of a price (KRW). Until 2023-01-24, KOSPI: <1,000: 1; <5,000: 5; <10,000: 10; <50,000: 50;
<100,000: 100; <500,000: 500; else 1,000. KOSDAQ: <1,000: 1; <5,000: 5; <10,000: 10; <50,000: 50;
else 100. From 2023-01-25, both: <2,000: 1; <5,000: 5; <20,000: 10; <50,000: 50; <200,000: 100;
<500,000: 500; else 1,000. `tick(p)` is the tick of the band holding p. `floor_tick(p) =
floor(p / tick(p) + 1e-7) * tick(p)`, `ceil_tick(p) = ceil(p / tick(p) - 1e-7) * tick(p)` (the 1e-7
absorbs binary rounding: `ceil_tick(30 * 1.1)` is 33). Daily limit: `pct(d)` = 0.30 from 2015-06-15,
0.15 before. The exchange cuts the limit WIDTH down to the tick of the reference price and then snaps
to the grid of the band the limit lands in: with `r = max(ref[d], 1)` and `w = floor(r * pct / tick(r)
+ 1e-7) * tick(r)`, `upper(d) = floor_tick(r + w)` and `lower(d) = ceil_tick(max(r - w, 1))`
(ref 1,310 on KOSDAQ in 2015: w = 390, lower = 920, not 917). Tick table (by the row's date) and
market are always those of the row in question.

## One trade per signal (t, n)
Parameters: `entry` in {moo, loo, limit, moc}; `off` (order price offset, loo and limit only; may be
given per signal); `target` (fraction; may be given per signal); `stop` (fraction or none);
`max_days` >= 1; `time_exit` in {moc, moo}. A moc entry with `max_days = 1` must use `time_exit =
moo`. limit needs `off <= 0`; loo needs `-0.29 <= off <= 0.10`; target and stop are fractions in
(0, 1) and the target is mandatory (0.99 = no target in practice).
Costs: `commission` per side; `tax_floor`, `tax_schedule`; `s0`, `impact_mult`; `strict_touch`;
`entry_day_target` in {high, close}; `halt_end_haircut`; `delist_haircut`.
Per-signal input `impact` (0 when not given): the caller passes `sigma20 * sqrt(Q / ADV20)`, where
`sigma20` is the standard deviation (n-1) of `close / ref - 1` over the tradable rows among
`t-19..t` (at least 15), `ADV20` the median of `amount` over the tradable rows among `t-19..t` (at
least 15) and `Q` the intended order value; an undefined value counts as 0.02.
`slip = min(s0 + impact_mult * impact, 0.02)` is the slippage of every auction fill of the trade.

### Entry
Entry row `e` = t+1 (moo, loo, limit) or t (moc). No trade when `e` is past the panel or
`tradable[e]` is false.
- moc (buy in the closing auction of the signal row): needs `C[e] < upper(e)`. `fill = C[e]`,
  entry price `EPraw = C[e] * (1 + slip)`.
- moo, loo, limit: need `step[e] == 1`, `reopen[e]` false and `C[t] > 0`. moo is loo with
  `off = +0.10` (a market buy sent as a limit order 10% above the previous close).
  `lim = floor_tick(max(C[t], 1) * (1 + off))` with the tick table and market of row e;
  `thr = lim - tick(lim)` under `strict_touch`, else `lim`. `at_open = O[e] <= thr`.
  - moo, loo (opening auction only): filled when `at_open`.
  - limit (rests all day): filled when `L[e] <= thr`.
  - `fill = O[e]` and `EPraw = min(O[e] * (1 + slip), lim)` when `at_open`; otherwise `fill = lim`
    and `EPraw = lim` (a resting limit pays no slippage).
`lim` is not checked against the day's price limits.

Levels (tick table and market of row e): `target_raw = ceil_tick(fill * (1 + target))`;
`TG = target_raw * adjf[e]` (the price the target sells at); `LV = (target_raw +
tick(target_raw)) * adjf[e]` under `strict_touch`, else `LV = TG` (the price that must trade for the
target to count as filled); `ST = fill * (1 - stop) * adjf[e]`; entry price `EP = EPraw * adjf[e]`.

### Holding and exit
For k = 0, 1, 2, ... and row d = e + k, while the trade is open (there is no limit on k):
0. d is after the code's last row `z` (the code is gone, or the panel ended): exit on row `z` at
   - 0 if the code's last row is before the panel's last row and one of the code's last 10 rows is
     a tradable row with `|C / ref - 1| > pct + 0.005` (liquidation trading), reason `delisted`;
   - else `A(C, z) * (1 - halt_end_haircut)` if row `z` is not tradable (halted to the end);
   - else `A(C, z) * (1 - slip)` if `z` is the panel's last row (the panel ended mid-trade);
   - else `A(C, z) * (1 - delist_haircut)` (merger, tender offer).
   Reason `open_at_end` when `z` is the panel's last row, else `delisted`.
1. `tradable[d]` is false: if no sell is waiting, a sell with reason `post_halt` starts waiting.
   Nothing else happens on that row.
2. `locked = H[d] <= lower(d) and L[d] >= lower(d)` (every print at the lower limit; a row that
   trades below the limit is liquidation trading and is not locked).
3. A sell is waiting: if not `locked`, exit at `A(O, d) * (1 - slip)` with the waiting reason - or,
   when `reopen[d]` is true (reopened after a halt with a changed share count: the file's base price
   is the auction price itself, so the holder's result is unknown), at `A(O, d) * (1 -
   halt_end_haircut)`, which equals the last close before the halt less the haircut; if `locked`,
   keep waiting. Nothing else happens on that row. A waiting sell keeps its first reason and waits
   for as many rows as it takes.
4. If `locked`: skip steps 5 and 6 and the closing sale of step 7; the rest of step 7 applies.
5. k >= 1 and `A(O, d) >= LV`: exit at `max(TG, A(O, d) * (1 - slip))`, reason `target_gap`.
6. Target inside the day. Entry row of a moc entry: never. Entry row otherwise: hit when
   `A(H, d) >= LV` if the buy was filled `at_open` and `entry_day_target == high`, else when
   `A(C, d) >= LV` (the order of the day's prints is unknown). Later rows: hit when
   `A(H, d) >= LV`. Exit at `TG`, reason `target`.
7. If k >= max_days - 1: with `time_exit == moc`, not on the entry row of a moc entry, not
   `locked`, and (`C[d] > lower(d)` or `L[d] < lower(d)`): exit at `A(C, d) * (1 - slip)`, reason
   `time`. Otherwise a sell with reason `time` starts waiting for the next tradable open.
   If k < max_days - 1 and a stop is set and `A(C, d) <= ST * (1 + 1e-9)`: a sell with reason
   `stop_close` starts waiting (also on a locked row and on the entry row). The factor absorbs
   binary rounding: a close of 930 is at a 7% stop from 1,000.

`gross = XP / EP - 1`; `tax = max(rate(exit date), tax_floor)` with `rate` = 0.30% until
2019-05-29, 0.25% until 2020-12-31, 0.23% in 2021-2022, 0.20% in 2023, 0.18% in 2024, 0.15% in 2025,
0.20% from 2026-01-01 (`tax_floor` alone when `tax_schedule` is off);
`net = XP * (1 - commission - tax) / (EP * (1 + commission)) - 1`; `days = exit row - e + 1`;
`day1_target` = the reason is `target` and the exit row is `e`; `reopen_exit` = the sale of step 3
took the reopening haircut.
An unfilled signal has `filled` false, entry and exit rows -1, NaN prices and returns, reason
`none`, days 0.

### Cost sets
BASE: commission 0.015%, tax_floor 0.20% with the schedule, s0 0.10%, impact_mult 1,
strict_touch on, entry_day_target high, halt_end_haircut 0.5, delist_haircut 0.02.
C2: BASE with s0 0.25%, impact_mult 2. E0: BASE with entry_day_target close.
WORST: C2 and E0 together with halt_end_haircut 1 and delist_haircut 1.
TOUCH: BASE with strict_touch off (optimistic bound). C0: BASE with s0 0 and impact_mult 0.

## Portfolio
Inputs: the trades above, a score per signal (higher first; a signal with a NaN score is never
ordered), `slots`, `weight` (default 1/slots), `max_new` (orders per day, optional), `gate` (bool
per row, optional), `cap_frac` (0.002) with the `ADV20` matrix (required; computed in float32),
`fill_cap` (0.02), initial cash.
Order day of a candidate = t+1 (moo, loo, limit) or t (moc). For each day d from `start_t` to
`end_t` inclusive (equity is NaN outside):
1. `free_cash` = cash; `eq_prev` = equity after the previous close (initial cash on the first day).
   Positions = those held after the previous close (a position sold today still holds its slot and
   blocks its code today).
2. Walk the day's candidates by score, highest first (ties: lower signal index first). For each
   candidate, first stop the walk when positions + today's orders >= slots, or `free_cash < 0.02 *
   eq_prev`, or today's orders == max_new, or `gate[d]` is false. Then skip the candidate if its
   code is held, excluded, or already ordered today. Order size = `min(eq_prev * weight, cap_frac *
   ADV20[t, n], free_cash / res)`, where `res` is the cash the broker blocks per won of order:
   `1 + max(off, 0)` for moo / loo / limit (moo: 1.10) and 1.05 for moc. Skip if the size is <= 0
   (an undefined ADV20 counts as 0). `free_cash -= size * res`.
3. A selected order whose trade is `filled` becomes a position of `min(size, fill_cap *
   amount[d, n])` (cash -= that; skip if <= 0). An unfilled order costs nothing and frees its slot
   for the next day. `taken` = selected, filled and of positive size; `notional` = its size.
4. Every position whose trade exits on d pays `notional * (1 + net)`; a trade that enters and exits
   on d pays the same. These proceeds are added to cash AFTER the day's orders (usable from d+1).
   A trade whose exit row is after `end_t` is never paid and stays marked to market.
5. Equity(d) = cash + sum over open positions of `notional * A(C, d) / EP` (`notional` itself when
   the close is 0 or undefined).
`gate[d]` is the gate of the ORDER day d and must be built from rows <= d-1 (moc: rows <= d); the
lab shifts a gate function's output by one row for moo / loo / limit entries.
Total return, annual return and drawdown are measured from the initial cash (the first day's
profit and loss included). `xB` = sum over days of (portfolio return - exposure held into the day
* benchmark return).
Not modelled: integer share counts, partial fills other than the two caps, a sale larger than 2%
of the exit day's traded value (orders are at most 0.2% of the median traded value).

## Statistics
`t_cluster` = mean net return of the trades divided by its standard error with trades clustered on
blocks of `max(5, 4 * max_days)` consecutive rows of the entry day (cluster-robust formula with the
G / (G - 1) correction). `t_day` (clusters = single entry days) is reported next to it and is NOT
used by any gate: with holdings of 5 rows its standard deviation under a zero-mean null is about 2.
