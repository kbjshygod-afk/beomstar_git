# dtlab v2 adversarial review - running findings file

Engine under review: /home/user/beomstar_git/trading/dtlab (commit cd5f45a0), read-only.
Work directory: /tmp/claude-0/s/780343440421/scratchpad/redesign3/verify2/review
Data used: train panel /tmp/claude-0/s/780343440421/scratchpad/redesign3/open/train2 only (2014-01-02..2021-12-30).
All scripts are run with PYTHONDONTWRITEBYTECODE=1 from the work directory.

Severity: critical = can make a losing rule look profitable or silently corrupts results; major = biases results
materially or breaks a stated rule; minor = small bias or spec/code mismatch with negligible effect; note = wording,
clarity, robustness.

(Entries are appended as they are confirmed. "confirmed: yes" = reproduced by the script named in the entry.)

## Status of the earlier findings (script: earlier_status.py, output below is its printed result on v2)

| id | earlier finding | status on v2 | evidence |
|---|---|---|---|
| F01 | look-ahead check skipped for a 2nd function with the same name | FIXED for plain functions (key = code + closure/default/global values); the new key has its own holes, see R01-R03 | 2nd `sig` whose closure flag differs is checked again and refused |
| F02 | gate function never checked | FIXED | peeking gate refused by Lab.run |
| F03 | check misses a peek that changes few rows | PARTLY (sampling is better, still sampling) | old synthetic rare peek (changes 21 of 365 days): passes for 26 of 40 seeds with n_cuts=6; n_cuts=None catches it. Train-panel measurement: see R04 |
| F04 | adjusted level features depend on later rows | FIXED (aC removed; ma/hh/ll/ret as-of) | ma(3) two rows before a split: full 10000.0 = cut 10000.0. Residual: F.P["adjf"] and F._adj() are still reachable from a signal |
| F05 | trade open at the panel end booked as delisted | FIXED | reason open_at_end, net -0.0078 under WORST |
| F06 | trade halted past the 400-row cap priced at the panel's last row | FIXED (no row limit) | full panel -0.200 = panel cut 5 rows earlier -0.200 |
| F07 | open_at_end takes the delisting haircut | FIXED | panel-end mark with delist_haircut=0.5: exit_px 10000.0 |
| F08 | cluster_t inflated by overlapping holds | FIXED in the main (blocks); a residual inflation remains with few blocks | null sd of t: day clusters 2.03, blocks of 24 rows 1.23 (80 replications, 27 blocks) |
| F09 | metrics measured from the first close | FIXED (Lab.run passes initial=) | total -0.0189 = equity/initial - 1 |
| F10 | stop exactly at the level missed by float rounding | FIXED (close stop with 1e-9 tolerance; intraday stop removed) | reason stop_close |
| F11 | listed funds pass the ordinary-share filter | FIXED for the 10 names of the old test | none missed |
| F12 | non-KOSPI markets labelled KOSDAQ | FIXED | unknown market label raises ValueError |
| F13 | step after a halt hides the gap when ref == open | PARTLY: unchanged share count -> gap is a return (fixed); changed share count -> flagged `reopen`, holder booked at -50% (BASE) / -100% (WORST) by assumption, the true result is still not read from the file | 10:1 consolidation, auction at 7,000 (true -30%): panel adjusted return +0.000, sim books -0.500 |
| D1 | (differential) open_at_end with delist_haircut | FIXED (= F07) | |
| D2 | (differential) panel end reported as delisted / exit on the code's last row | FIXED (= F05, F06) | |
| D3 | lower-limit formula | FIXED | ref 1,310 KOSDAQ 2015 -> 920 |
| D4 | NaN score kept as the last candidate | FIXED | taken = [True, False, True] |
| D5 | two readings of the 20-row median traded value | FIXED by SPEC text (tradable rows only, >= 15) | |

## R01 - critical - lab.py `_fn_key` / `Lab.run`: every functools.partial, bound method and callable object shares one cache key, so after one checked run any other such callable runs WITHOUT a look-ahead check
- where: lab.py lines 105-110 (`if not isinstance(fn, types.FunctionType) ...: return repr(type(fn))`), used at line 281; `_reaches_panel` line 66 returns [] for the same objects, so the outside-data refusal is skipped too.
- claim: the key of `functools.partial(f, ...)` is the string "<class 'functools.partial'>", of a bound method "<class 'method'>", of an instance with `__call__` its class. Two different rules written in any of these three ordinary styles have the same key; the second one is "reused" and never cut-tested.
- evidence (lab_cache.py, output lab_cache.out; train panel, Exec('moc', target 4%, 3 rows), slots 10; honest rule = universe & r1 <= -7%, peeking rule = the same & tomorrow's change > 0):
  - honest, checked: lookahead={'cuts': 9, 'signals_compared': 1995}; all-signals mean -0.2165%, taken mean -1.153%, t -7.93, CAGR -49.3%, MDD -98.9%, gates 1/9.
  - `functools.partial(base, thr=-0.07, peek=True)` run after `functools.partial(base, thr=-0.07)`: lookahead={'cuts': 9, 'signals_compared': 1995, 'reused': True}; taken n=3707 mean +2.5931%, t 28.24, CAGR +70.7%, MDD -3.0%, gates 9/9.
  - the same numbers with `Rule(thr, peek=True)` (instance with `__call__`) after `Rule(thr)`, and with the bound method `Rule(thr, peek=True).sig` after `Rule(thr).sig`.
- reproduction: `python3 lab_cache.py` (cases 1-3); failing tests `test_R01_*` in test_findings_v2.py.
- fix: refuse anything that is not a plain function, or unwrap it (partial: key and scan `func`, `args`, `keywords`; bound method: key `__func__` and the instance's `__dict__`; callable object: key `type(obj).__call__` and `vars(obj)`); never fall back to `repr(type(...))`.
- confirmed: yes

## R02 - critical - lab.py `_value_key` / `_fn_key`: values that are not a Python bool / int / str are left out of the key, so two functions that differ in a lag or a switch share one look-ahead check
- where: lab.py lines 91-117.
- claim ("Two functions with the same key differ only in thresholds" is false). Not in the key: (a) numpy integers and every other numpy scalar or array (`repr(type(v))`) - a lag taken from `np.arange(...)` is a numpy integer; (b) floats ("float") although a float can be a lag, a sign or a switch; (c) keyword-only defaults (`__kwdefaults__` is never read); (d) attributes of objects and classes (settings object, `self`); (e) globals used only inside nested code (lambda, inner def, generator body): `co_names` of the outer code is all that is looked up; (f) any helper more than 3 calls deep (`depth > 3` -> `repr(type(fn))`).
- evidence (lab_cache.py cases 4-9, same rule pair as R01): in all six cases the peeking twin ran with lookahead={'cuts': 9, 'signals_compared': 1995, 'reused': True} and reported taken mean +2.5931%, t 28.24, CAGR +70.7%, gates 9/9 (honest: -1.153%, t -7.93, CAGR -49.3%, gates 1/9). Controls: a Python int lag (1 vs -1) and a bool flag are keyed and the peeking twin is refused.
- reproduction: `python3 lab_cache.py`; tests `test_R02_*`.
- fix: key every value by content (repr for numpy scalars, a digest of array bytes, recursive `vars()` for objects, `__kwdefaults__`, globals of nested code objects, no depth cut-off: recurse with a visited set); when a value cannot be keyed, do not reuse (check again). Cheaper and safer: drop the reuse cache and always run the 6-cut check (5 s on the train panel).
- confirmed: yes

## R03 - critical - lab.py `_reaches_panel` / `check_lookahead`: data held outside the argument F is refused only in three bare shapes; in every other shape a function that reads tomorrow's prices passes the look-ahead check and is logged as checked
- where: lab.py lines 63-83 (the scan), 196-200 (its use). The cut test cannot see such a peek by construction: the outside data is the same for the cut and the full panel, so both runs agree.
- claim: the scan looks only at closure cells, positional defaults and names in `co_names` of a plain function, and flags only a bare Feat / Lab, a bare ndarray whose first dimension is T, and a dict with "adjf" and "close". The pre-registration (6.1) says "함수 인자 밖의 자료를 읽는 신호는 실행을 거부한다". Not refused: the same arrays inside a dict, tuple or list; a Feat held as an attribute of any object; an array with another first dimension (transposed, sliced); a pandas object; a module attribute; a file read inside the function (panel.load of the panel directory); a global used inside a nested lambda; a functools.partial / method (never scanned, see R01); a keyword-only default; the same for gate functions.
- evidence (lab_reach.py, output lab_reach.out; fresh check each time, no reuse; rule = universe & r1 <= -7% & tomorrow's change > 0 read from outside F and aligned by date):
  - control, bare [T,N] array in globals: refused ("global NXT: an array with one entry per panel row").
  - all 10 other signal variants ACCEPTED with a normal record, e.g. dict: lookahead={'cuts': 8, 'signals_compared': 600}; pandas: {'cuts': 8, 'signals_compared': 649}; disk read: {'cuts': 9, 'signals_compared': 836}; each reports taken n=3707 mean +2.5931% t 28.24 CAGR +70.7% MDD -3.0% gates 9/9 (honest rule: -1.153%, t -7.93, CAGR -49.3%, gates 1/9).
  - gate reading tomorrow's index change from a dict: ACCEPTED, lookahead={'cuts': 9, 'signals_compared': 839}; CAGR -49.3% -> +2.3%.
- reproduction: `python3 lab_reach.py`; tests `test_R03_*`.
- fix: static scanning cannot be made complete. Add a behavioural test that outside data cannot pass: run the function on the cut panel with (a) the code columns permuted and (b) the dates relabelled (e.g. shifted by a constant), and require the output to be the same permutation of the unpermuted output; a function of F alone is equivariant, a side channel keyed by date or column is not. Keep the scan as a first filter but make it recursive (containers, `vars()` of objects, pandas objects, `__kwdefaults__`, nested code, partial / method targets) and refuse what it cannot inspect.
- confirmed: yes

## R04 - major - lab.py `check_lookahead` (n_cuts=6, back=2): a peek that changes few signal days passes for a large share of run names, and such a peek is worth 0.1 to 0.5 percentage points per trade
- where: lab.py lines 204-216 (cut days: 6 drawn in proportion to the signal count + the densest day + 2 plain days = 9 days of about 1,586), line 285 (`seed=zlib.crc32(name.encode())`), lines 286-288 (a failed check raises before anything is written to the trial log).
- claim: the default check is a sample of 9 cut days. A function that reads later rows only for a few signals (drop tomorrow's crashers, drop the names that are halted or hit the lower limit next) is caught for only part of the run names. Because the cut days are a function of the run name and a failed check is not logged, running the same function again under another name redraws them. T2 asks for +0.30% per trade: the peeks that slip through are of that size.
- evidence (peek_rarity.py, results peek_rarity.jsonl; the real `L.check_lookahead(fn, seed=crc32(name))` for 20 run names "trial0".."trial19"; train panel; honest rule = universe & r1 <= -7%; moc3 = Exec('moc', 4%, 3 rows), moo3 = Exec('moo', 4%, 3 rows); "gain" = mean net per trade with the peek minus honest, for all signals / for the trades the portfolio takes):

| exec | peek added to the honest rule | signal days changed | caught (of 20 run names) | gain per trade, all / taken |
|---|---|---|---|---|
| moc3 | drop names whose next-day change < -5% | 690 / 1421 | 20 | +1.28 / +1.61 pp (CAGR -49.3% -> +27.5%, gates 8/9) |
| moc3 | next-day change < -10% | 253 / 1448 | 20 | +0.47 / +0.74 pp |
| moc3 | next-day change < -15% | 109 / 1457 | 14 | +0.21 / +0.48 pp |
| moc3 | next-day change < -20% | 54 / 1461 | 8 | +0.12 / +0.30 pp |
| moc3 | next-day change < -25% | 28 / 1461 | 7 | +0.07 / +0.15 pp |
| moc3 | halted on one of the next 5 rows | 63 / 1458 | 14 | +0.04 / +0.20 pp |
| moc3 | closes at the lower limit next day | 20 / 1461 | 6 | +0.04 / +0.10 pp |
| moc3 | no row 60 rows later | 13 / 1461 | 10 | +0.00 / -0.01 pp |
| moc3 | keep only next-day risers (blatant) | 1275 / 1177 | 20 | +3.05 / +3.75 pp |
| moo3 | next-day open-to-close < -5% | 675 / 1420 | 20 | +1.25 / +1.25 pp |
| moo3 | next-day open-to-close < -10% | 208 / 1455 | 17 | +0.46 / +0.37 pp |
| moo3 | next-day open-to-close < -15% | 73 / 1459 | 12 | +0.23 / +0.15 pp |
| moo3 | next-day change < -15% | 109 / 1457 | 14 | +0.24 / +0.19 pp |
| moo3 | next-day change < -25% | 28 / 1461 | 7 | +0.04 / +0.04 pp |

  Reading: a peek that changes about 7% of the signal days or fewer passes the default check for 30% to 70% of the run names; a peek that changes 14% of the days still passed for 3 of 20. Dense peeks (changing half of the days) were always caught.
- reproduction: `python3 peek_rarity.py A 20` (B, C, D, E likewise); `python3 peek_emul.py`; test `test_R04_*`.
- fix: make the default check every signal day for anything that is logged with gates (it is the pre-registered rule for finalists) or at least 40-100 cut days drawn independently of the run name; log failed checks to the trial file; make the seed a fixed constant plus a counter kept in the log so that a retry cannot redraw silently.
- confirmed: yes (more rows are added below as the remaining groups finish)

### R04 addendum - all groups, and the pass rate by number of cut days
- more rows of the same experiment (peek_rarity.py groups D and E, 20 run names each):

| exec | base rule | peek | signal days changed | caught (of 20) | honest taken mean / CAGR | with the peek: taken mean, t, CAGR, quick gates | gain per trade all / taken |
|---|---|---|---|---|---|---|---|
| moc3 | r1 <= -12% | next-day change < -5% | 287 / 752 | 20 | -1.01% / -23.8% | +1.37%, t 5.84, +27.8%, 9/9 | +1.86 / +2.38 pp |
| moc3 | r1 <= -12% | next-day change < -10% | 115 / 824 | 20 | -1.01% / -23.8% | +0.26%, t 1.10, +7.6%, 5/9 | +0.87 / +1.27 pp |
| moc3 | r1 <= -12% | next-day change < -15% | 63 / 840 | 20 | -1.01% / -23.8% | -0.16%, -3.6%, 1/9 | +0.59 / +0.85 pp |
| moc3 | r1 <= -12% | next-day change < -25% | 20 / 854 | 3 | -1.01% / -23.8% | -0.65%, -15.7%, 1/9 | +0.26 / +0.37 pp |
| moc3 | r1 <= -3% | next-day change < -15% | 224 / 1586 | 19 | -1.16% / -56.2% | -0.83%, -45.4%, 1/9 | +0.07 / +0.33 pp |
| moc3 | r1 <= -3% | next-day change < -25% | 67 / 1586 | 4 | -1.16% / -56.2% | -1.06%, -52.5%, 1/9 | +0.02 / +0.10 pp |
| moc3 | r1 <= -7% | only codes still listed on the panel's last row | 332 / 1445 | 20 | -1.15% / -49.3% | -1.09%, -47.3% | +0.05 / +0.06 pp |
| moo3 | r1 <= -7% | the same | 332 / 1445 | 20 | -0.97% / -54.4% | -0.95%, -52.7% | +0.03 / +0.02 pp |
| moc3 | r1 <= -12% | the same | 110 / 815 | 20 | -1.01% / -23.8% | -0.78%, -18.4% | +0.15 / +0.24 pp |
| moc3 | r1 <= -7% | only codes never halted 5+ rows anywhere in the panel | 1153 / 1332 | 20 | -1.15% / -49.3% | -0.81%, -40.1% | +0.12 / +0.34 pp |

- the sampling emulated for 5,000 seeds (peek_emul.py, output peek_emul.out; the emulation reproduces the real check exactly for all 17 one-day peeks: "real 20" = "emul 20" in every row). Share of seeds for which the peek PASSES:

| exec, base, peek | signal days changed | n_cuts=6 (default) | 12 | 40 (gate candidate) | 100 | gain per trade all / taken |
|---|---|---|---|---|---|---|
| moc3 -7%, next < -10% | 253 / 1448 | 6.7% | 0.6% | 0.0% | 0.0% | +0.47 / +0.74 pp |
| moc3 -7%, next < -15% | 109 / 1457 | 30.8% | 10.6% | 0.1% | 0.0% | +0.21 / +0.48 pp |
| moc3 -7%, next < -20% | 54 / 1461 | 57.3% | 34.5% | 2.5% | 0.0% | +0.12 / +0.30 pp |
| moc3 -7%, next < -25% | 28 / 1461 | 68.8% | 48.7% | 7.7% | 0.1% | +0.07 / +0.15 pp |
| moc3 -7%, lower limit next day | 20 / 1461 | 73.8% | 55.1% | 12.1% | 0.3% | +0.04 / +0.10 pp |
| moo3 -7%, next open-to-close < -10% | 208 / 1455 | 11.6% | 1.5% | 0.0% | 0.0% | +0.46 / +0.37 pp |
| moo3 -7%, next open-to-close < -15% | 73 / 1459 | 42.1% | 18.4% | 0.3% | 0.0% | +0.23 / +0.15 pp |
| moc3 -12%, next < -15% | 63 / 840 | 0.0% | 0.0% | 0.0% | 0.0% | +0.59 / +0.85 pp |
| moc3 -12%, next < -25% | 20 / 854 | 75.7% | 57.4% | 12.7% | 0.4% | +0.26 / +0.37 pp |
| moc3 -3%, next < -15% | 224 / 1586 | 19.1% | 5.1% | 0.0% | 0.0% | +0.07 / +0.33 pp |
| moc3 -3%, next < -25% | 67 / 1586 | 62.5% | 42.2% | 5.4% | 0.0% | +0.02 / +0.10 pp |

  Answer to "how rare may a peek be and still pass": with the default 6 cut days a peek that changes fewer than about 8% of the signal days passes for 30% of the run names or more (at 4%: 57%; at 2%: 69-76%); one that changes 15-17% of the days still passes for 7-19%. Above about 45% of the days it never passed. The always-included densest day helps a lot when the peek acts on crash days (moc3 -12% / next < -15%: never passed). "How much fake performance": the peeks that pass for 30% of the names or more add up to +0.26 pp per signal and +0.48 pp per taken trade (CAGR -49.3% -> -34.5%, or -23.8% -> -15.7%); T2 asks for +0.30%. With 40 cut days the same peeks pass for 0-13% of the seeds; with 100 for less than 0.5%.

### R03 addendum - end to end: the engine's own train report passes a look-ahead rule on all 13 gates
- `gates_check.py report` (output gates_report.out): the losing rule "universe & r1 <= -7%, buy the close, 4% target, 3 rows" (honest: taken mean -1.153%, CAGR -49.3%, quick gates 1/9) with tomorrow's change read from a dict of outside arrays (`STORE = {"nxt": ..., "dates": ...}`, one of the R03 bypasses) was given to `gates.train_report(L, make, params, neighbors)`. Printed result:
  `gates: {'T1': True, 'T2': True, 'T3': True, 'T4': True, 'T5': True, 'T6': True, 'T7': True, 'T8': True, 'T9': True, 'all': True, 'n_met': 13, 'T10': True, 'T12': True, 'T13': True, 'T14': True}`,
  `lookahead record of the candidate: {'cuts': 8, 'signals_compared': 593}`, taken mean +2.5931%, t 28.24, CAGR +70.7%, MDD -3.0%, plateau positive_share 1.0, placebo real 2.83% vs p95 0.48%, staggered min +28.69, close_noise kept 0.9135 / noisy mean 2.80%, lcb_mean_net_pct 2.4495, lcb_cagr_base 0.6103.
  The report therefore certifies a rule with no edge as passing every train gate, with a look-ahead record that says it was checked.

## R05 - critical - lab.py `check_lookahead`: cut days come only from days on which the FULL run has signals, so a look-ahead that removes every signal of a day is never cut where it acts (also with n_cuts=None, the finalist check)
- where: lab.py lines 204-216 (`sig_days = rows[cnt > 0]`; `n_cuts=None` -> `pick = set(sig_days)`; otherwise 6 signal-weighted days + the densest + only `max(2, n_cuts // 8)` plain days).
- claim: a market filter inside the signal function that reads tomorrow ("no signal on a day before the index falls") leaves no signal on the days it vetoes. Those days are not signal days of the full run, so they are not cut; on the days that are cut the veto did not act, and the last row of a cut panel is treated permissively by common code (`np.roll(x, -1)`, `~(x < q)`, `nan_to_num`), so nothing differs. "Every signal day" therefore passes it by construction; the sampled check can only hit it with its 2 (or 5) plain days.
- evidence 1 (synthetic, test `test_R05_day_veto_peek_passes_the_check_on_every_signal_day`): dip rule with `F.day(~(np.roll(market change, -1) < -0.5%))`: 109 signal days removed by reading the next row; `check_lookahead(n_cuts=None)` on 428 cut days returns ok.
- evidence 2 (train panel, `veto_peek.py sample`, output veto_sample.out; rule = universe & r1 <= -12%, buy the close, 4% target, 3 rows; honest: 856 signal days, taken mean -1.0117%, t -3.57, CAGR -23.8%, MDD -83.4%):

| veto when tomorrow's blended index change is below | signal days removed | taken mean | CAGR | MDD | default check refused (of 20 run names) | n_cuts=40 refused (of 8 seeds) |
|---|---|---|---|---|---|---|
| -1.0% | 138 of 856 | -0.3471% | -8.5% | -47.7% | 5 | 3 |
| -1.5% | 89 of 856 | -0.4259% | -10.6% | -53.7% | 4 | 2 |
| -2.0% | 49 of 856 | -0.5458% | -13.7% | -66.6% | (stopped before it finished) | |

- evidence 3 (train panel, `veto_peek.py all 0.0`, output veto_all.out): the same rule with "no signal on a day before the index falls" (veto at 0.0%): 388 of 856 signal days removed; `check_lookahead(n_cuts=None)` printed `ok=True cuts=468 signals compared=2759 problems=[]` (299 s). All-signals mean +0.2265% -> +1.7256%; taken mean -1.0117% -> +0.5844% (t 1.75); CAGR -23.8% -> +8.1%; MDD -83.4% -> -20.0%; quick gates 1/9 -> 5/9 (T1, T2, T4, T5, T7 met; T3, T6, T8, T9 not).
- fix: draw cut days from ALL days of the evaluation period (n_cuts=None = every day, not every signal day of the run under test); in the sampled mode take at least half of the cuts uniformly over the days; additionally compare the number of signals per day on a cheap second pass.
- confirmed: yes (n_cuts=None reproduced on the synthetic panel and on the train panel; sampled checks on the train panel)

## R06 - major - lab.py `check_lookahead` line 234: scores are compared with rtol 1e-4 / atol 1e-6; a future-dependent term below that is invisible on every cut day and decides the ranking among equal scores
- claim: the float noise of the features is about 1e-7 relative (checks C01 / C02); the tolerance is a thousand times wider. `score = 1.0 + 1e-4 * (tomorrow's change)` differs from the honest score by at most 3e-5, passes every cut, and makes the portfolio pick tomorrow's best performer among the day's signals.
- evidence (test `test_R06_peek_below_the_score_tolerance_is_never_seen`, synthetic panel, 700 rows x 12 codes): `check_lookahead(n_cuts=None)` returns ok; with one slot and a close-to-close trade the taken mean of the peeking score is more than 0.5 pp above the constant-score rule (the test's first assertion holds and the second, `not ok`, fails). The train-panel version (`score_tol.py`) was written but not run.
- fix: compare scores with rtol about 1e-6 (float32 noise), and compare the RANK order of the scores among the signals of each compared day exactly.
- confirmed: yes (synthetic panel only)

## R07 - major - feat.py `Feat._get` (lines 79-87): cached features are handed out as writable arrays; an in-place operation in a signal silently changes the feature for the rest of the session
- claim: `s = F.ret(5); s *= -1` (or `u = F.universe(); u &= cond`) writes into the cache. The look-ahead check calls the signal once on the lab's Feat and the portfolio run calls it again, so the two see different features; every later signal of the same Lab inherits the damage. No error is raised.
- evidence (test `test_R07_in_place_operation_in_a_signal_corrupts_the_feature_cache`, synthetic panel): the same rule written with a copy (`-F.ret(5)`) and written in place takes different trades ("the same rule, written in place, takes other trades"); both runs carry a look-ahead record. Train panel (`cache_mutation.py`, output cache_mutation.out): `universe` and `r1` are writable, `trd` and `close` are not. After ONE run of a signal that does `u = F.universe(); u &= F.r1 <= -0.15` (it ran with the record `{'cuts': 8, 'signals_compared': 216}`) the cached universe shrank from 786,439 cells to 1,366; the unrelated rule "universe & r1 <= -7%" then gave n = 1,340 signals, 942 taken trades, CAGR -16.3% instead of 15,053 / 3,736 / -49.3%, and its own look-ahead check failed with mask differences (a false alarm). A score negated in place (`s = F.ret(5); s *= -1`) made the check of that rule fail on the train panel for the same reason (the overheat rule of the universe is built from the flipped ret(5)).
- fix: `v.flags.writeable = False` for every ndarray stored by `_get` (raw panel fields are already read-only memory maps).
- confirmed: yes

## G09 - major - lab.py `Lab.run`: the universe floor of pre-registration section 3 is neither enforced nor reported
- where: lab.py lines 241-249 (`signals` takes any mask), 266-352 (no field of the result mentions the floor); gates.py line 65 (the T12 placebo pool is `universe(3e9)` whatever the candidate trades).
- pre-registration section 3: a candidate may be stricter than the floor, never looser.
- evidence (test `test_G09_signals_outside_the_universe_floor_are_neither_refused_nor_reported`): on a panel where half of the codes are below the 50 bn KRW market-cap floor, a signal that does not call `F.universe()` runs normally with 259 signals outside the floor; the result has no field that says so. Train panel (`univ_floor.py`, output univ_floor.out; rule r1 <= -7%, buy the close, 3 rows): with the floor 15,053 signals / 3,736 taken; with "ordinary share traded today" instead of the floor 50,115 signals of which 70.0% are outside the floor and 3,283 taken trades of which 70.2% are outside; with a looser floor (traded value 0.5 bn, market cap 10 bn, no overheat rule) 55.1% / 57.2% outside. All three ran with a normal look-ahead record and `floor fields in the result: []`. (These particular rules lose more outside the floor: taken mean -1.88% and -1.63% against -1.15%; the finding is the missing check, not a gain.)
- fix: in `Lab.run` compute `outside = mask & ~F.universe()`; refuse (or at least store the count of signals and taken trades outside the floor and make `gates["all"]` false) when it is not empty.
- confirmed: yes

## G01 - major - gates.py `plateau` (T10): the neighbourhood is whatever the caller passes
- where: gates.py lines 26-56 (`neighbors` argument; `targets` loop line 39-41), used by `train_report` line 185.
- pre-registration T10: every number moved one at a time by +-20% (day counts +-1); 80% or more positive; median at least 60% of the centre; none below -0.10%; targets 3 / 4 / 5% all positive.
- claim: the arithmetic of P1-P4 matches the text, but nothing in the code ties `neighbors` to `params`: it does not check that each neighbour is 20% (or one day) away, nor that every numeric parameter has neighbours, nor that `make` actually uses `params['target']` (if it does not, the three target runs are three copies of the centre and P4 is true by construction). P4 also asks only for a positive mean, while "positive" for the neighbours (P1) is mean > 0 and total > 0.
- evidence (test `test_G01_plateau_T10_does_not_enforce_the_pre_registered_neighbourhood`, stub Lab): a knife-edge configuration that earns +1% only at its exact centre and -1% for any other value of drop / hold / stop returns `T10: True` when called with `neighbors={"drop": [0.10, 0.10], "hold": [3, 3]}` (the centre values themselves, `stop` left out) and a `make` that ignores `target`.
- fix: build the neighbours inside `plateau` from `params` (floats x 0.8 / x 1.2, ints -1 / +1, minimum 1), require every key of `params` to be covered, assert that `make(dict(params, target=t))["ex"].target == t` (or that per-signal targets change), and use the same definition of "positive" for the targets as for the neighbours.
- confirmed: yes

## G03 - major - gates.py `train_report`: `all` is computed without T11, and the docstring says "All train gates (T1-T13)"
- where: gates.py lines 184-197.
- pre-registration T11: at most 8 numeric parameters (signal, order, exit, number of names, weight), no intraday stop. Section 6.2: only a configuration that passes ALL train gates becomes a candidate.
- claim: `g["all"] = all(v for k, v in g.items() if k.startswith("T"))` runs over T1-T9, T10, T12, T13 (and T14 for a closing-auction entry). There is no T11 key at all, so `all: True` / `n_met: 13` is reported for a configuration with any number of parameters.
- evidence: gates_report.out (the dict above has no T11); test `test_G03_train_report_all_gates_leaves_T11_out`.
- fix: add `T11 = len(params) + (number of Exec numbers that are not in params) <= 8` (or `None` = "to be judged by hand" and make `all` false / None while any gate is None).
- confirmed: yes

## G04 - major - gates.py `train_report`: the candidate is checked for look-ahead on 6 cut days (or not at all, by reuse); the pre-registration requires 40 or more for a gate candidate
- where: gates.py line 182 (`check=True`), line 29 (`centre`, `check=True`), lab.py line 280 (`True` -> 6), lines 281-283 (reuse).
- pre-registration 6.1: "a gate candidate is checked at 40 or more places, a finalist on every signal day".
- claim: the report that produces the train-gate verdict uses the exploration-grade check; when the same function was explored before, the check is not run at all (`reused: True`). With 6 cut days a one-day peek changing 2-8% of the signal days passes for 31-76% of the seeds (R04 table); with 40 it would pass for 0-13%.
- evidence: gates_report.out: `lookahead record of the candidate: {'cuts': 8, 'signals_compared': 593}`; test `test_G04_train_report_checks_the_candidate_on_six_cut_days_not_forty` (`assert 9 >= 40` fails).
- fix: `check=40` at least in `train_report` (and a `finalist=True` switch that uses `n_cuts=None` on all days of the period, see R05), never reuse a 6-cut record there.
- confirmed: yes

## G08 - major - gates.py `placebo` (T12) and `close_noise` (T14) judge ALL signals, not the trades the portfolio takes
- where: gates.py lines 62-64 and 115-118 (`L.signals(sig)` -> every signal, `np.nanmean(real["net"])`); T2 / T3 use the taken trades (lab.py lines 363-365).
- pre-registration T12: "higher mean per trade than the top 5% of 200 random entries on the same dates, in the same number". The trades of a rule are the ones its portfolio sends (at most `slots` a day, ranked by the score); T2 and T3 are computed on those.
- claim: when the ranking picks worse-than-average signals, T12 is passed on a population the money never follows.
- evidence (`gates_check.py t12`, gates_t12.out, and `t12b`): honest rule "universe & r1 <= -7%", buy the close, 3 rows, score = biggest faller first: all 15,053 signals mean -0.2165%; placebo mean -0.387%, 95th percentile -0.3393% -> `T12: True`. The 3,736 trades the portfolio takes have mean -1.153% (CAGR -49.3%): 0.77 pp WORSE than the random entries. (The placebo re-run on the taken trades only, `gates_check.py t12b`, was written but not run.)
- fix: run the placebo on the taken trades (same entry days, same number per day as taken) and compare with the taken mean; do the same in close_noise (rebuild the portfolio on the noisy signal so that rank noise is tested too); report the all-signals version next to it.
- confirmed: yes

## G02 - minor - gates.py `staggered` (T13): the 20 starts are 5 rows apart, all inside the first 6% of the period, and give 20 near-copies of one portfolio
- where: gates.py lines 139-145 (`n=20, step=5` -> start rows +0 ... +95 of 1,601).
- evidence (`gates_check.py t13`, gates_t13.out): honest losing rule: the 20 totals lie between -0.9882 and -0.9871 (sd 0.0003); after the last start the daily returns of any two starts correlate at 0.9999 or more and 85% of the days are identical to the last digit. Fake rule: totals +28.69 ... +31.33, correlation 0.993 or more. The gate can only fail if the profit of rows 95-1,601 is not positive, which T8 already rules out.
- the text of T13 ("the start day changed 20 ways, all positive") does not give the spacing, so this is not a mismatch; it is a gate that tests almost nothing.
- fix: spread the starts over the period (for example the first row of 20 different quarters, or 20 starts 60-75 rows apart), each run to the end.
- confirmed: yes

## G05 - minor (major if `lcb_cagr_base` is used for the ranking of 6.3 / 6.5) - gates.py `train_report` / `boot_cagr_lcb`: the pre-registered selection statistic is not produced
- where: gates.py lines 190-191 (`c2`, `pkw` assigned, never used), line 202 (`boot_cagr_lcb(pf["equity"][L.start_t:])` on the BASE equity), line 175 (`** (252.0 / n)`).
- pre-registration 6.3 / 6.5: candidates are ranked, and the single holdout candidate is chosen, by the bootstrap lower 5% value of the annual return under the stress costs C2.
- claim: the report has `lcb_cagr_base` only (BASE costs: 0.10% slippage instead of 0.25%, impact x1 instead of x2), so the cheaper cost set would decide the ranking; Lab.run does not keep the C2 equity, so the caller cannot compute the bound without re-running port.run. The bound is annualised with 252 rows per year while the train panel has about 246 (port.metrics uses calendar years), which stretches every rate by 252/246.
- evidence: gates_report.out (`keys with 'c2' in the report: []`); test `test_G05_train_report_has_no_c2_bootstrap_bound`.
- fix: keep `pv["equity"]` of the C2 variant in Lab.run (`_eq`), return `lcb_cagr_c2`, annualise with the calendar length as port.metrics does.
- confirmed: yes

## G06 - minor - trial log: the runs of the gate tools, failed look-ahead checks and the code that was run are not recorded
- where: gates.py line 23 (`log=kw.pop("log", False)`), lab.py line 170 (`log=None` by default: nothing is written), line 268 (`log=True` can be switched off per run), lines 286-288 (a failed check raises before the log line), line 301 (`spec` holds name / params / exec only: no hash or source of the signal function).
- pre-registration 6.1: every run is recorded automatically; T3 is reported together with the number of exploratory runs.
- evidence: gates_report.out: `runs made by train_report that reached the trial log: 1` (the report made 29 portfolio runs: base, centre, 4 neighbours, 3 targets, 20 starts, plus 200 placebo and 20 noise simulations); test `test_G06_gate_runs_are_not_written_to_the_trial_log` (`assert 0 >= 6`): `gates.plateau` returns the mean and total of every neighbour, so it can be used as an unlogged parameter sweep.
- fix: log every L.run (a `kind` field can separate neighbour / start runs from exploration), log refused checks with their problems, store `_fn_key(sig)` and the function source in the line, make `log` mandatory for a Lab used in research.
- confirmed: yes

## G07 - minor - lab.py `quick_gates`: thresholds are compared with ROUNDED statistics
- where: lab.py lines 152 (`round(mean * 100, 4)`, `round(t, 2)`), 312 (`round(v, 4)` for every portfolio metric), 329 (`round(..., 4)`), 364-372.
- pre-registration 6.7: "judged mechanically ... no rounding, no exceptions".
- evidence (test `test_G07_quick_gates_round_before_comparing`): t = 2.9951 (stored 3.0) passes T3 >= 3.0; mean 0.29996% (stored 0.3) passes T2; drawdown -20.004% (stored -0.2) passes T7; a month share of 25.004% (stored 0.25) passes T9; xB = -0.00004 (stored -0.0) passes T8's "not negative". The other comparisons round against the candidate (a mean of +0.00004% is stored as 0.0 and fails "> 0").
- effect: at most half a unit of the last stored digit (0.005 in t, 0.00005 pp in the mean, 0.005 pp in drawdown); negligible, but it is a stated rule.
- fix: compute the gates from the unrounded numbers and round only what is printed.
- confirmed: yes

## Checks that found no defect (kept current; each line = what was run and the printed result)
- C01 feat.py, every public feature on cut panels, lookback 420 (`feat_trunc.py keep420`, output feat_trunc_keep420.out): 25 cut days x 66 features, 9,573,900 cells per [T, N] feature (rows with at least 260 rows of history in the cut panel) and the last 3 rows of each cut (181,875 cells). Identical to the full panel, bit for bit: trd, present, common, market, close, amount, marcap, open, high, low, r1, gap, hi, lo, intra, rng, clv, ret(1/3/5/20/60/250), ma(5/20), tvmed(20/60), tvmean(20), vol(20), atrp(20), rsi(3/14), hh(20/60/250), ll(20/250), halt_recent(20), upper, lower, limit_up, limit_dn, halt_count(20/60), overheat(), ca_recent(5), universe() (3 argument sets), mkt_ret (3 kinds), index(1/2), index_ret(0/1), breadth(20), xrank, rsum, rmean, lag. Float-rounding differences only (relative 1.2e-7 = one float32 step): ma(60) 6 cells, ma(120) 10, ma(250) 25, vol(60) 1, rstd(amount, 20) 242. Different by construction: mkt_level (a level accumulated from the first row; 3,840 of 3,948 cells, up to 24%) - documented in check_lookahead's docstring.
- C02 the same with the full history kept (`feat_trunc.py full`, feat_trunc_full.out): 5 cut days (rows 450, 800, 1203, 1650, 1966), 14,729,450 cells per feature: everything identical except ma(20/60/120/250) in 30/20/10/34 cells by one float32 step (1.1e-7 relative); mkt_level identical.
- C03 feat._roll, cumulative-sum path against pandas (`roll_check.py`, roll_check.out): 540 cases (6 NaN / inf patterns x 9 windows from 1 to 500 on 300 rows x 5 min_periods x sum / mean), 6,336,000 cells, 0 differences beyond 1e-9 relative. On real columns (400 random codes): sums and means of r1, amount and close over 5 / 20 / 60 rows equal a direct long-double window sum exactly (max abs error 0); for close * adjf the largest relative error is 9.3e-13, and 3 of 619,068 float32 results differ by one step. Windows of whole-number prices whose true sum is 0 return exactly 0 (144,027 windows).
- C04 as-of rescaling of Feat.ma / hh / ll / ret across corporate actions (`asof_check.py`, asof_check.out): the train panel has 1,878 step rows (1,612 splits, 137 reverse splits not flagged reopen, 195 reopen-flagged; no reopen row has step 1). 51,844 cells (windows 5 / 20 / 60 and returns over 1 / 3 / 5 / 20 rows, on the step row and 1, 2, 4, 9, 19, 40 rows after it, up to 250 step rows of each kind) against a brute-force computation from raw prices and `step`: 0 mismatches (largest relative difference 5.9e-8). On step rows ret(1) equals close / ref - 1 exactly (1,762 cells).
- C05 krx.limit_pair / Feat.limits against the prints of the train panel (`limits_census.py`, limits_census.out): 3,786,864 normal cells (step 1, not a first row, not reopen). Highs above the computed upper limit 124, lows below the computed lower limit 449: 551 violating cells, 542 of them in the code's last 12 rows (liquidation trading) and the other 9 are the September-October 2018 liquidation sessions of four KOSDAQ codes that were later resumed. Exactly at the limit: high == upper 17,356 cells, low == lower 2,648. The exchange formula and the simple one (ceil_tick(ref * (1 - pct))) give different lower limits in 644,520 cells; no low lies between the two. Universe: 440.2 names per train day (KOSPI 221.8, KOSDAQ 218.4; pre-registration: 439 / 222 / 218); 1,691 universe closes at the upper limit, none above.

- C06 engine's own tests: tests/test_dtlab.py, 22 passed on version 2.
- C07 Lab.check_lookahead does catch dense peeks: 20 of 20 run names for a peek changing 45% or more of the signal days (4 rules), and 20 of 20 for whole-panel survivorship filters (4 rules: "still listed on the last row", "never halted 5+ rows"), R04 tables.
- C08 gate arithmetic read line by line against the pre-registration: T1 (400 trades, 200 entry days, 30 per year 2016-2021), T2 (0.30), T3 (3.0, blocks max(5, 4 x max_days)), T4, T5 (0.75 / 0.25), T6 (5 of 6 years, none below -10%), T7 (-20%), T8, T9 (top 5 codes, top 5 entry days, month share 25%), T10 P1-P4 (80%, 60%, -0.10%, targets 3 / 4 / 5%), T12 (200 draws, 95th percentile, strict >), T13 (20 starts, all > 0), T14 (20 draws, mean > 0, >= 60% of the real mean, no draw below 0), bootstrap quantile 0.05: the numbers agree; the differences are the findings G01-G09. sell_tax table and dates agree with the pre-registration by reading (2019-05-30, 2021, 2023, 2024, 2025, 2026 with the 0.20% floor).

## Written but NOT run (stopped at the lead's request; no claim is made about these areas)
- sim.py against an independent scalar reference of SPEC v2 (`ref_sim.py`, `diff_sim.py`: per-trade loop after the vectorised part, reopen haircut, end of rows, strict / touch fills, moc on step / reopen rows) and the point checks `sim_points.py` (tax boundaries, slip cap, stop tolerance): NOT RUN. sim.py was only read; reading found no defect, and the earlier findings F05-F07, D3, D4 re-ran as fixed.
- port.py against the reference portfolio (`diff_port.py`: reservation, the two caps, metrics with initial, pnl_tables, by_year, concentration): NOT RUN. Only F09 (metrics with initial) was re-run as fixed.
- `stats_check.py` (trade_stats field by field, coverage of the two bootstrap bounds), `t_null.py` (block-clustered t under a no-edge null on the train panel), `false_alarm.py` / `ties_census.py` (false alarms of the cut check from float ties and long windows), `peek_gate.py` (rare peeks inside a gate function), `score_tol.py` (R06 on the train panel), `gates_check.py t14 / t12b` (T14 clip to the final low..high and unperturbed volume; T12 on the taken trades): NOT RUN.
- Candidate observations from reading only, not reproduced, not counted as findings: T14 buckets its noise by the FINAL close's change while the table was measured by the 15:19 change, clips to the final day's low..high and leaves high / low / amount final; `panel.truncate` keeps `names` (last name) and all code columns; `_reaches_panel` can refuse a function whose attribute name equals a global holding a [T] array; `F.ma(1)`, `tvmean(1)`, `atrp(1)` return all-NaN silently (seen in roll_check.out) and rmax / rstd / rmed return [T, 1] for a 1-D input; `boot_cagr_lcb` annualises with 252 rows; `bench` is the caller's choice and is not checked against the markets traded.
