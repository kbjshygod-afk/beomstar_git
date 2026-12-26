# Places where SPEC.md (version 2) did not determine the behaviour

Reference implementation: `ref_sim.py` in this directory, written from
`/home/user/beomstar_git/trading/dtlab/SPEC.md` (version 2) only. The same tags (`[A-nn]`) mark
the places in the code. Where a second reading was cheap to keep, it can be switched in
`ref_sim.READING` so that a difference against the engine can be tested against it.

Severity: **critical** = can change results materially; **major**; **minor** = changes money
for rare trades or for one cost set; **note** = no money on the train panel, or outside the
stated input domain.

My overall finding: no sentence of version 2 leaves a rule open that touches a large share
of trades. I found no critical and no major ambiguity; three minor ones in the fill model and the
portfolio (A-01, A-13, A-24), one in the statistics, which I did not implement (A-32), and a list
of notes. All counts below were measured on the train panel (`train2`, rows 2014-01-02 ..
2021-12-30) with the scripts named at the end.

| tag | where | what is open | severity | switch |
|---|---|---|---|---|
| A-01 | costs, `impact` | what an undefined impact becomes | minor | `undefined_impact` |
| A-02 | parameters | per-signal `off` / `target` that is NaN | note | |
| A-03 | exchange rules | market code other than 1, 2 | note | |
| A-04 | entry | signal row before the panel | note | |
| A-05 | parameters | values outside the stated ranges | note | |
| A-06 | entry | an `off` given with a moo entry | note | |
| A-07 | step 0 | which rows are "the code's last 10 rows" | note (train) | `last10` |
| A-08 | step 0 | liquidation test: ref 0, which `pct`, exactly 30.5% | note | `ref0_is_liquidation` |
| A-09 | step 3 | a reopen row that is also locked | note | |
| A-10 | steps 5, 6 | exact touch of the target across an adjustment step | note | |
| A-11 | tax | "until 2019-05-29" | note | |
| A-12 | outputs | names and units of the output arrays | note | |
| A-13 | entry | strict-touch threshold on a tick-band edge (formula is explicit, effect is not "one tick") | minor | |
| A-20 | portfolio | what `invested` is | note | |
| A-21 | ADV20 | the window on the first 19 rows of a panel | note | `adv20_start` |
| A-22 | portfolio | float32 or float64 products with ADV20 and amount | note | `cap_arith` |
| A-23 | portfolio | how the entry type and `off` reach the portfolio | note | |
| A-24 | portfolio step 2 | are signals that can never fill candidates | minor | |
| A-25 | portfolio | undefined `amount`, undefined `off` in `res` | note | |
| A-26 | portfolio | form of the excluded codes | note | |
| A-27 | portfolio step 3 | `notional` = order or position | note | |
| A-28 | portfolio | infinite scores, days outside the panel | note | |
| A-29 | portfolio | rounding residues in `free_cash` | note | |
| A-30 | portfolio, summary | annual return (not implemented here) | note | |
| A-31 | portfolio, summary | `xB`: benchmark and exposure (not implemented here) | note | |
| A-32 | statistics | where the blocks of `t_cluster` start (not implemented here) | minor for the statistic, no money | |

---

## Fill model

### A-01 An undefined impact (minor)
Section "One trade per signal", costs: *"Per-signal input `impact` (0 when not given): the caller
passes `sigma20 * sqrt(Q / ADV20)` ...; an undefined value counts as 0.02. `slip = min(s0 +
impact_mult * impact, 0.02)`"*.

- Reading chosen: an undefined (NaN) impact is the number 0.02 and still goes through the
  formula: `slip = min(s0 + impact_mult * 0.02, 0.02)`.
- Other reading: the slippage itself is 0.02.
- (A third one, NaN = "not given" = 0, contradicts the sentence and was not kept.)

Example, moo bought at an open of 10,000 and sold at a close of 10,000, impact undefined:
BASE: 0.001 + 1 x 0.02 = 0.021, capped at 0.02 under both readings. C0 (s0 0, impact_mult 0):
chosen reading slip 0, EP 10,000, XP 10,000, gross 0.00%; other reading slip 0.02, EP 10,200,
XP 9,800, gross -3.92%.
The readings differ only when `s0 + 0.02 * impact_mult < 0.02`; of the named cost sets that is C0.
Frequency: 196 of 40,000 random tradable cells from 2015-07-01 have an undefined impact (0.49%).
Switch: `READING['undefined_impact'] = 'impact' | 'slip'`.
An infinite impact (`Q / ADV20` with ADV20 = 0) is treated like an undefined one. The literal
formula would give 0.02 when `impact_mult > 0` and NaN (0 x infinity) when `impact_mult = 0`.
The train panel has no tradable row with amount 0, so ADV20 is never 0 there.

### A-02 A per-signal `off` or `target` that is NaN (note)
*"`off` (... may be given per signal); `target` (fraction; may be given per signal)"*, *"the target
is mandatory"*. The text does not say what an undefined per-signal value does.

- Reading chosen: the signal is not traded (`filled` false) when its target is NaN (any entry) or
  its off is NaN (loo, limit). A finite value outside the stated range raises `ValueError`.
- Other reading: NaN runs through the arithmetic. A NaN off gives a NaN order price, every
  comparison is false, the signal is unfilled (same result). A NaN target gives a NaN level that
  is never reached: the trade exists and ends by stop or time (different result).

Example: moo, target NaN, max_days 2, flat prices: chosen = no trade; other = bought at the
open, sold at the close of the next row (about -0.5% net).

### A-03 Market code other than 1 or 2 (note)
*"`market` (1 KOSPI, 2 KOSDAQ)"*. `tick()` raises `ValueError` for any other code on a row whose
tick is needed (before 2023-01-25; the table from 2023 does not look at the market). On the train
panel every row with `present` has market 1 or 2 (checked), so nothing depends on it.

### A-04 Signal row before the panel (note)
*"No trade when `e` is past the panel or `tradable[e]` is false."* A signal with `t < 0` is not
mentioned; it is treated as no trade.

### A-05 Parameters outside the stated ranges (note)
*"A moc entry with `max_days = 1` must use `time_exit = moo`. limit needs `off <= 0`; loo needs
`-0.29 <= off <= 0.10`; target and stop are fractions in (0, 1) and the target is mandatory."*
The reference raises `ValueError` for each violation (also for per-signal values) and accepts
`None` (or NaN) as "no stop". An engine that accepts such inputs silently is not contradicted by the
text: for example moc + max_days 1 + time_exit moc gives, by step 7 alone, the same trades as
time_exit moo (checked on 4,000 train signals: identical trades). No money where both run.
A negative `impact` is not checked: it goes through the formula and can make `slip` negative.

### A-06 An `off` given with a moo entry (note)
*"moo is loo with `off = +0.10`"*. An `off` in the execution parameters or per signal is ignored
for moo (order price 10% above the previous close, `res` 1.10 in the portfolio).

### A-07 "one of the code's last 10 rows" (note on the train panel)
Step 0, first bullet: *"0 if the code's last row is before the panel's last row and one of the
code's last 10 rows is a tradable row with `|C / ref - 1| > pct + 0.005` (liquidation trading)"*.

- Reading chosen: the code's last 10 rows with `present` (the same sense as "The code's last
  row = its last row with `present`"), whether or not the trade was open on them.
- Second reading: the 10 panel rows `z-9 .. z`.
- Third reading: only rows on which the trade was open.

Chosen against second (test `test_end_of_rows_last_10_rows_reading_switch`): rows 0-11 and 18-20
of a code exist, rows 12-17 do not; row 10 closes 31% below its reference; a trade bought on row
19 is still open after row 20. Chosen: row 10 is one of the last 10 existing rows -> exit at 0,
gross -100%. Second: rows 11-20 hold no such row -> 6,900 x (1 - 0.02) = 6,762, gross about -2%.
On the train panel no code has a missing row inside its life (0 of 2,425 codes), so the two
readings give identical trades there. Switch: `READING['last10'] = 'present' | 'panel'`.
A window of the last 10 TRADABLE rows, or of all rows of the code, also flags the same 109 of the
174 train codes that end before the panel's last row (0 codes differ).

Chosen against third: a code's row z-8 closes -60% (first liquidation day); a signal on z-3 buys
the open of z-2 at 500 and the last close is 450. Chosen: exit at 0 (-100%). Third: 450 x 0.98 =
441 (-12%). I read the sentence as settled in favour of the chosen reading ("one of the code's
last 10 rows" has no reference to the trade), but the money per affected trade is the whole
position, so it is listed. It only concerns signals given inside the last 10 rows of a delisted
code (109 of the 174 train codes that end before the panel's last row have such a row).

### A-08 Details of the liquidation test (note)
Same sentence.
(a) `ref` = 0 on a tradable row: `C / ref` is undefined. Chosen: the row does not count.
    Other: `C / 0` is infinite and the row counts (what `numpy` division gives).
    Switch `READING['ref0_is_liquidation']`. The train panel has no row with `ref <= 0`.
(b) Which `pct`: chosen = the limit of the date of the row that is tested. Other: the limit of
    row z. Only matters for a code whose last 10 rows straddle 2015-06-15.
(c) Exactly 30.5%: the reference evaluates `abs(C / ref - 1.0) > pct + 0.005` in binary64, as
    written. For ref 1,000 and close 695 the left side is 0.30500000000000005 and the right
    side 0.305, so the row counts although the move is not "more than" 30.5%; the algebraically
    equal test `abs(C - ref) > 0.305 * ref` (305 > 305.0) says it does not. For +30.5% (close
    1,305) both say no. Exit at 0 against 98% of the last close for a trade that depends on
    such a row alone; vanishingly rare
    (test `test_liquidation_threshold_at_exactly_30_5_percent_is_literal`).

### A-09 A reopen row that is also locked (note)
Step 3: *"if not `locked`, exit at `A(O, d) * (1 - slip)` with the waiting reason - or, when
`reopen[d]` is true (...), at `A(O, d) * (1 - halt_end_haircut)` ...; if `locked`, keep waiting."*
- Reading chosen: the haircut sale is a variant of the "not locked" sale; on a locked reopen row
  the sell keeps waiting (test `test_reopen_row_that_is_locked_keeps_waiting`).
- Other: a reopen row always sells with the haircut.
A real reopen row has `ref == open`, so its high is at least the reference, and the row can be
locked only when the limit width is 0, i.e. the reference is 3 won or less (6 won or less before
2015-06-15). No practical difference.

### A-10 Exact touch of the target across an adjustment step (note)
Steps 5 and 6 compare `A(O, d)`, `A(H, d)`, `A(C, d)` with `LV = (target_raw + tick) * adjf[e]`
without a tolerance (only the stop test has one, 1e-9). When no adjustment step lies between e
and d both sides carry the same factor and the comparison is exact. When a step lies between
them the two sides are different floating-point products, and a high that is mathematically
equal to the level can come out below it.
The reference computes exactly what is written: `x[d] * adjf[d]` on one side and
`(target_raw + tick(target_raw)) * adjf[e]` on the other.

Example: level 10,350 (unadjusted, at the entry), a 5:1 split inside the trade (step 0.2) and
`adjf[d] = 0.2` on the exit row (one more split later in the panel): `adjf[e] = 0.2 * 0.2 =
0.04000000000000001`, `LV = 414.00000000000006`, the high 2,070 gives `A(H) = 414.0`:
`A(H) >= LV` is false although 2,070 x 5 = 10,350. The equal test `H[d] >= LV / adjf[d]` is true.
In a search over exact touches (steps 1/2, 1/4, 1/5, 1/10 inside the trade, later factor 0.1 ..
2.0) 31,026 of 252,000 compared as below the level; with `adjf[d] = 1` (no later adjustment) none
of 881,990 did. So the outcome also depends on where the panel ends (`adjf` is relative to the
last row).
Frequency: 49 of 39,867 filled moo trades (5 rows) had different `adjf` on entry and exit row; an
exact touch among those is far rarer. Money: target reached one row later or not at all.
Test `test_exact_touch_across_an_adjustment_step_is_literal` runs this example twice, with and
without the later split: target on the split row without it, time exit one row later with it.

### A-11 "0.30% until 2019-05-29" (note)
*"`rate` = 0.30% until 2019-05-29, 0.25% until 2020-12-31, 0.23% in 2021-2022 ..."*
Reading chosen: "until" includes the date (as "until 2020-12-31" must, given "0.23% in 2021"):
an exit dated 2019-05-29 pays 0.30%, one dated 2019-05-30 pays 0.25%.
Other reading: the date itself already has the new rate. One exit date, 0.05% of the sale.

### A-12 Names and units of the outputs (note)
The specification names the quantities (`EP`, `XP`, `gross`, `net`, `days`, `day1_target`,
`reopen_exit`) but not the arrays. In the reference `entry_px = EP = EPraw * adjf[e]` and
`exit_px = XP`, both ADJUSTED (the numbers that enter `gross = XP / EP - 1` and the portfolio's
`A(C, d) / EP`). `reason` is a numpy string array with `none`, `target`, `target_gap`, `time`,
`stop_close`, `post_halt`, `delisted`, `open_at_end`. An unfilled signal has `day1_target` and
`reopen_exit` false. Extra keys: `ti`, `ni`, `entry`, `off`, `slip` (see A-23).

### A-13 Strict-touch threshold on a tick-band edge (minor; the formula is explicit)
Entry: *"`thr = lim - tick(lim)` under `strict_touch`"*, with *"`tick(p)` is the tick of the band
holding p"*. The formula is unambiguous and the reference follows it. It is listed because its
effect differs from "one tick through" when `lim` sits exactly on a band edge (until 2023-01-24:
1,000; 5,000; 10,000; 50,000; on KOSPI also 100,000 and 500,000): the tick of the band holding
`lim` is the step UP from `lim`; the price just below `lim` is in the finer band. `lim - tick(lim)`
is then 5 real ticks below `lim` at 1,000, 10,000 and 100,000 and 2 real ticks at 5,000, 50,000
and 500,000.

Example (test `test_strict_touch_threshold_at_a_band_edge_is_literal`): close 10,150, limit
off -1%: `lim = floor_tick(10,048.5) = 10,000`, `tick(lim) = 50`, `thr = 9,950`; the next price
below 10,000 is 9,990.
(i) a day whose low is 9,960 traded four real ticks through the order: no fill by the formula;
(ii) a day that opens at 9,990 (= its high) and falls to 9,950: `at_open` is false (9,990 > thr),
the limit rule fills at `lim` = 10,000, 10 won above the day's high, instead of the open.
Counts on 300,000 random tradable signal cells from 2015-07-01, limit entry: off -1%: `lim` on a
band edge in 860 signals (0.29%), case (i) 92 signals, case (ii) 6 signals (3 booked above the
day's high); off -3%: 755 (0.25%), case (i) 31, case (ii) 0.
The effect is conservative (fewer or dearer fills). The target side has no such problem:
`target_raw + tick(target_raw)` is the real next price up.

---

## Portfolio

### A-20 `invested` (note)
The requested result key `invested` is not defined in the specification (only *"exposure held
into the day"* appears, in the `xB` sentence).
Reading chosen: `invested[d]` = the sum of step 5, i.e. the value in won of the positions still
open after the close of d; `equity[d] = cash[d] + invested[d]` (the reference also returns
`cash` and `n_open`, the number of positions open after the close). Other candidates: that value
divided by equity; the sum of the notionals; the number of positions; the value held INTO the
day (= `invested[d-1]`). None of them changes equity.

### A-21 ADV20 on the first rows of a panel (note)
*"`ADV20` the median of `amount` over the tradable rows among `t-19..t` (at least 15)"*.
- Reading chosen: rows before row 0 do not exist, the window is `max(0, t-19) .. t`; ADV20 is
  defined from row 14 on when those 15 rows traded.
- Other: undefined while t < 19 (the window is not complete).
The readings differ only for signals on rows 14 .. 18 of a panel (2014-01-22 .. 2014-01-28 in
train), and on the same rows of any panel cut with `keep=`. Switch: `READING['adv20_start']`.
The same choice is made in the helpers `sigma20` and `impact_input`.

### A-22 float32 or float64 (note)
*"`cap_frac` (0.002) with the `ADV20` matrix (required; computed in float32)"*.
- Reading chosen: `adv20()` returns float32; the median of an even number of float32 `amount`
  values is the mean of the two middle ones rounded to float32. It equals numpy's float32
  `nanmedian` on all 4,772,400 cells of the train matrix (0 differences; `_census.py`). In the
  portfolio `cap_frac * ADV20[t, n]` and `fill_cap * amount[d, n]` are float64 products of the
  float32 values.
- Other: the products are themselves rounded to float32 (numpy's result for a python float
  times a float32 scalar or array).
Relative difference of the order of 1e-7 on a capped size (about 1 won per 10 million); it does
not change which orders exist. Switch: `READING['cap_arith'] = 'float64' | 'float32'`. Equity should be
compared with a relative tolerance of about 1e-6, not bit for bit.
The same float32 median sits inside the impact input (`impact_input` uses it): against a float64
median the impact differs by up to 1.0e-9 (3e-8 relative; 20,000 train signals, Q = 10 million
won), which moves `slip` and with it the entry and exit prices by about 1e-9 relative. Prices too
should be compared with a relative tolerance (1e-8), not bit for bit.

### A-23 How the entry type and `off` reach the portfolio (note)
*"Inputs: the trades above, a score per signal, ..."*; the order day (*"t+1 (moo, loo, limit) or t
(moc)"*) and `res` (*"`1 + max(off, 0)` for moo / loo / limit (moo: 1.10) and 1.05 for moc"*) need
the entry type and each signal's off. Neither is among the trade outputs, and for an unfilled
signal (entry row -1) the order day cannot be recovered from the trade.
Chosen: `simulate` adds `entry` (per signal) and `off` (per signal; 0.10 for moo, NaN for moc) to
its result and `portfolio` reads `trades['entry']`, `trades['off']`; both can also be passed as
keyword arguments `entry=`, `off=` after the fourteen arguments of the requested signature.
To run the reference portfolio on trades of another implementation, add those two keys or pass
the two arguments.

### A-24 Are signals that can never fill candidates? (minor)
Step 2: *"Walk the day's candidates by score ..."*; step 3: *"A selected order whose trade is
`filled` becomes a position ... An unfilled order costs nothing and frees its slot for the next
day."* The text does not define "candidate" beyond *"Order day of a candidate = t+1 ... or t"* and
*"a signal with a NaN score is never ordered"*.
- Reading chosen (literal): every signal with a non-NaN score is a candidate on its order day,
  also when its trade is "no trade" for a reason known before the order would be sent (ex-date
  `step[e] != 1`, `reopen[e]`, `C[t] = 0`, entry row halted or without a row). Such an order uses
  one of the day's slots and of `max_new`, and blocks `size * res` of the free cash for that day.
- Other reading: an order that cannot be sent is not a candidate: no slot, no blocked cash.

Example: slots 1; on day d candidate A (score 9) has `step[d] = 0.5` and candidate B (score 1)
would fill. Chosen: A is ordered and unfilled, the walk stops at B (slots), nothing is bought.
Other: B is bought with `eq_prev * weight`.
Frequency: of 40,000 random tradable signal cells (moo), 10 had an ex-date entry row and 31 an
untradable entry row (0.10% together); 92 more were unfilled because the open was at or above
the order price, which no reading can know in advance.

### A-25 Undefined `amount`; undefined `off` in `res` (note)
(a) Step 3, `min(size, fill_cap * amount[d, n])` with a NaN amount: counted as 0, the position is
skipped. The train panel has no NaN amount and no tradable row with amount <= 0.
(b) `res` of a loo / limit signal whose per-signal off is NaN: 1.0. By A-02 the signal is
unfilled, by A-24 it is still ordered and blocks cash at 1.0 per won.

### A-26 Form of the excluded codes (note)
*"skip the candidate if its code is held, excluded, or already ordered today"*. `skip_codes` is
accepted as column numbers, as code strings (looked up in `P['codes']`) or as a bool mask over
the columns; `None` excludes nothing.

### A-27 `notional` (note)
Step 3: *"`taken` = selected, filled and of positive size; `notional` = its size."*
Chosen: `notional` is the position, i.e. `min(size, fill_cap * amount[d, n])`, the amount taken
from cash and the base of `notional * (1 + net)` in step 4; 0 for a signal that is not taken.
Other: the order size of step 2. With the other reading step 4 would pay out on money that was
never invested, so I consider the sentence settled; the extra result `ordered` marks every
order selected in step 2, filled or not.

### A-28 Infinite scores; days outside the panel (note)
Only NaN is *"never ordered"*: +inf sorts first, -inf last, both are ordered. `start_t .. end_t`
must lie inside the panel rows (`ValueError` otherwise). `max_new = 0` means no order at all
(*"today's orders == max_new"* is true before the first candidate).

### A-29 Rounding residues in the walk (note)
`free_cash -= size * res` can leave a residue of up to about 1e-7 won instead of 0 when an order
takes all the free cash: with free cash 33,000,000 and `res` 1.05, `(3.3e7 / 1.05) * 1.05` is
3.7e-9 above 3.3e7 and `free_cash` becomes -3.7e-9 (with `res` 1.1 a random amount leaves a
non-zero residue in 8% of the cases). The tests *"`free_cash < 0.02 * eq_prev`"* and *"Skip if the
size is <= 0"* are evaluated as written, without a tolerance. A residue cannot pass the 2% rule,
so no order comes from it, and `cash` itself never goes below 0 from it (the position is at most
`free_cash / res`); equity can differ from another implementation by rounding only.

---

## Sentences of the specification that the reference does not implement

The deliverables were `simulate`, `portfolio`, `adv20` and the cost sets. The summary measures
of the portfolio and the section "Statistics" are not implemented; I list what their sentences
leave open because they decide gates, not because I measured them.

### A-30 Annual return (note)
*"Total return, annual return and drawdown are measured from the initial cash (the first day's
profit and loss included)."* Total return (`equity[end_t] / initial - 1`) and drawdown (running
peak starting at the initial cash) follow from the sentence. The annualisation does not: the
number of days per year (rows / 252, rows / 250, calendar days / 365.25) and compound or simple.
Example: +21% over 500 rows is +10.1% a year compounded on 252 rows and +10.6% simple.

### A-31 `xB` (note)
*"`xB` = sum over days of (portfolio return - exposure held into the day * benchmark return)."*
The benchmark is not defined anywhere in the specification, nor is the exposure: I read it as
the value of the positions after the previous close divided by the equity after the previous
close (`invested[d-1] / equity[d-1]` with the outputs of the reference, 0 on the first day), and
the portfolio return as `equity[d] / equity[d-1] - 1` (from the initial cash on the first day).

### A-32 Blocks of `t_cluster` (minor for the statistic; no money)
*"... with trades clustered on blocks of `max(5, 4 * max_days)` consecutive rows of the entry day
(cluster-robust formula with the G / (G - 1) correction)."* The formula I read:
`se = sqrt(G / (G - 1) * sum over blocks of (sum over the block's trades of (net - mean))^2) / N`,
G = number of blocks that hold a trade. Where the blocks start is open: block = `entry row //
B` (blocks counted from row 0 of the panel) or `(entry row - first entry row) // B`.
Example with B = 5, six trades on entry rows 3, 4, 5, 6, 9, 11 with net +1%, +2%, -1%, +3%, +2%,
-2%: from row 0 the blocks are {3, 4}, {5, 6, 9}, {11}: G = 3, t = 1.18; from the first entry row
they are {3, 4, 5, 6}, {9, 11}: G = 2, t = 1.50. A panel cut at another first row (the `keep=`
argument of `panel.load`) moves the blocks of the first variant too.

---

## Places where the specification looks wrong or inexact

1. **The rounding example.** *"(the 1e-7 absorbs binary rounding: `ceil_tick(30 * 1.1)` is 33)"*:
   the statement is true, but `30 * 1.1` is exactly 33.0 in binary64, so the example does not
   need the 1e-7. An example that does: `50 * 1.1 = 55.00000000000001` (plain ceil gives 56),
   `90 * 0.7 = 62.99999999999999` (plain floor gives 62). Both are in `test_floor_and_ceil_tick`.
2. **Strict touch on a band edge** (A-13): `lim - tick(lim)` is five real ticks below `lim` when
   `lim` is exactly 10,000 (five or two at the other edges), and a fill can be booked above
   the day's high.
3. **`reopen` in the text and in `panel.py`.** The text sets `reopen` whenever a tradable row
   follows a halted row with `ref == open` and a changed share count. `panel.py` (which I was
   allowed to read) additionally requires the raw step to differ from 1 (`step != 1.0` after the
   0.002 tolerance): a reopening at an unchanged reference with a changed share count is
   `reopen` by the text and not in the stored field. I re-derived `step`, `reopen`, `adjf` and
   `tradable` from the sentences of "Panel fields" for all 3,883,469 present rows of the train
   panel: 0 differences in any of the four fields, so the gap between text and code has no effect
   there.
4. **Exact comparisons in adjusted prices** (A-10) and **exactly 30.5%** (A-08 c): two tests
   whose result at an exact tie depends on the order of floating-point operations; the stop
   test got a tolerance in version 2, these did not.
5. **The limit example.** *"(ref 1,310 on KOSDAQ in 2015: w = 390, lower = 920, not 917)"* holds
   from 2015-06-15 only. Before that date `pct` is 0.15 and the same reference gives w = 195 and
   lower = 1,115 (the train panel has a row with this reference in the 15% era: code 000360 on
   2015-04-06; the tick is 5 on both markets there).
6. **"The real sell tax in the base costs"** (header) and *"tax_floor 0.20% with the schedule"*:
   for exits in 2024 and 2025 BASE charges the floor 0.20%, not the scheduled 0.18% and 0.15%.
   This is what `max(rate, tax_floor)` says; it only means that BASE is not the real tax in those
   two years.
7. Not a contradiction, but worth knowing when results are compared: step 0 applies
   `halt_end_haircut` (0.5 in BASE) to a trade that is open when the PANEL ends on a halted row,
   with reason `open_at_end`. On the last train row 78 of 2,251 present codes are halted. And
   of the 174 train codes whose rows end before the panel's last row, 109 fall under the
   liquidation rule (exit at 0), 61 end on a halted row (haircut 0.5) and only 4 reach the
   "merger, tender offer" bullet (haircut 0.02).

## What was checked against the train panel

- The limit formula (`w` cut to the tick of the reference, then the grid of the band the limit
  lands in): on all 3,791,024 tradable rows 551 rows have a high above `upper` or a low below
  `lower`; 538 of them are within the last 10 rows of a code that leaves the panel and the other
  13 are rows of 5 codes that traded without limits in the same way (down 96%, up 95% in a day:
  065160, 149940, 192410, 194510 on 2018-09-28 .. 2018-10-05, 221610 on 2021-12-24 .. 2021-12-29).
  17,705 rows have high == upper and 2,713 have low == lower. Among 4,382 one-price rows, 220 are
  at or below the formula's lower limit and none is within two ticks above it (`_limit_scan.py`,
  `_limit_scan2.py`).
- `step`, `reopen`, `adjf`, `tradable` re-derived from the text: identical to the stored fields
  on every present row (`_panel_fields_check.py`).
- No missing rows inside a code's life, no present row with `ref <= 0`, no NaN amount, no tradable
  row with amount <= 0, market always 1 or 2, no halted row with close 0, all prices integers
  (`_census.py`, which also counts the end-of-rows cases quoted above).
- Counts quoted in A-01, A-10, A-13, A-24: `_quantify.py`; `smoke_real.py` for the rest.

## How the reference itself was checked

- `test_ref.py`: 76 tests on hand-made panels, every expected number worked out from the text.
- `checks.py`: properties that follow from the rules (no sale on a halted or locked row, fills
  inside the day's range, the price of each exit reason, `days`, `net <= gross`, the two portfolio
  caps, slots, cash never negative ...). They hold on 12 random panels with halts, reopenings,
  splits, locks, liquidation sessions and delistings (9 configurations each, in `test_ref.py`)
  and on 5,000 random train cells in 8 configurations (`smoke_real.py`); a wider one-off run on
  100,000 random cells of the whole train panel, 15,959 of them before 2015-06-15, in 5
  configurations passes them too (`_sweep.py`).
- `_mutate.py`: 140 single-rule changes of `ref_sim.py` (one comparison, one price, one cap at a
  time); the tests fail for every one of them.
