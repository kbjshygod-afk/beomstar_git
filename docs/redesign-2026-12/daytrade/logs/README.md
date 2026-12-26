# Exploration records (train panel only, 2015-07-01 .. 2021-12-09 signal days)

Everything here was produced after commit `ffc07a93` (engine v3 and the pre-registration third edition).
Only aggregated statistics are stored; no per-stock price data.

| File | What it is |
|---|---|
| `scan.jsonl` | Every look at a condition over the result bank (one line per look: condition, order style, n, means, t values, by year) |
| `trials-A*.jsonl` | Every portfolio run of the lab for family A (the `-p1..p3` files are the parallel report runs of session 9) |
| `report-*.json` | Train-gate reports (T1-T14) of the configurations that passed the single-run gates |
| `sessions/` | The scripts that produced the lines above, in order (`s01` .. `s09`), and the candidate form `cand_a2.py` |

Run a session with `DTLAB_PANEL=<train panel> DTLAB_BANK=<bank dir> python3 sessions/sNN_*.py`; the bank is built by
`trading/tools/dtlab_bank.py`.

## What was looked at

| Session | Family | Looks / runs | Outcome |
|---|---|---|---|
| s01 | all | 1,512 looks: 21 one-variable tables x 9 order styles | Opening buys, closing buys and resting day limits are negative in every bin; only opening limit buys below the close after a drop are positive |
| s02 | A | 264 looks: 6 conditions x 11 styles x orders a day x ranking | One-day drops beat three-day drops; more orders a day is better (the edge sits on days when many names qualify) |
| s03 | A | 8 portfolio runs | Trade-weighted t about 5 but the gate t (block means) about 2: fails T3; 30 slots is outside the declared range |
| s04, s05 | A | 612 looks: crowd threshold x drop threshold x style | With a crowd condition the gate t passes 3.5 over a range of thresholds (intraday drop <= -6%, 8-20 names) |
| s06 | A | 15 portfolio runs around the centre | Centre and crowd 8 / 15 / stop variants pass T1-T9 and T11 |
| s07, s09 | A | 6 train-gate reports | All six pass every train gate; ranked by the lower bound of the C2 annual return: crowd 15 (+3.24%), crowd 12 (+2.58%), crowd 15 with stop (+2.35%), crowd 8 (+2.11%), crowd 12 with stop (+1.47%), crowd 8 with stop (+1.33%) |
| s08 | B, C, D, E | 278 looks: two-condition forms | Nothing positive beyond noise in any of the four families |

Nominated by the pre-registered ranking (at most 2 of one family): `A2_crowd15` and `A2_crowd12` (see `../sealed/`).
Known weakness seen on the train panel and reported as is: 2021 is the weakest year (crowd 12: -0.16% a trade on 216 trades).
