# Day-trade redesign: result

**Verdict (2026-12-25 UTC): nothing passes.** No rule from this study goes to paper trading or to a real account.

| | A2_crowd15 train | A2_crowd15 VALID | A2_crowd12 train | A2_crowd12 VALID |
|---|---|---|---|---|
| Period | 2015-07 .. 2021-12 | 2022-01 .. 2024-06 | 2015-07 .. 2021-12 | 2022-01 .. 2024-06 |
| Trades | 964 | 491 | 1,096 | 556 |
| Mean net return a trade | +1.18% | +0.01% | +1.04% | -0.24% |
| Win rate | 80.4% | 71.5% | 79.4% | 70.0% |
| Total return | +75.1% | -0.9% | +74.9% | -7.6% |
| Maximum drawdown | -6.3% | -14.5% | -9.2% | -21.2% |
| Gates met | 13 of 13 (train) | 2 of 7 | 13 of 13 (train) | 1 of 7 |

The form: names whose close is at least 6% below their open, on a day with at least 15 (or 12) such names;
opening limit buy 2% below that close on the next day, at most 20 names; limit sell 4% above the entry,
otherwise sell at the close of holding day 3; no stop. A win is cut at about +3.6% and a loss averages
about -8.9%, so the win rate has to stay above about 71%. It was 80% on the train period and 70-72% on
the validation period.

What was done, in order:

1. Rules, periods and gates fixed first: `prereg.md` (third edition), `families.md`.
2. Engine `trading/dtlab/` checked against an independent implementation (`trading/dtlab/verify/`).
3. Exploration on the train period only, every look logged: `logs/` (2,666 looks, 301 portfolio runs).
4. Two candidates nominated by the pre-registered ranking: `sealed/nominations.json`, `sealed/specs/`.
5. One validation run each: `sealed/sealed-runs.log`, `sealed/reports/VALID_*.json`. Both fail.
6. The hold-out period (2024-07 onward) was **not opened**, as the pre-registration requires when no
   candidate passes validation. Section 6.8 of the pre-registration also ends research on this data, so the
   period is not available to a new study either (corrected 2026-12-26; the first version said it was).

Limits of this result: daily bars only (no intraday rule could be tested); the gates can detect an edge of
about +1% a trade, so "nothing passes" means no large edge was found, not that no edge exists. Anything
read from the validation reports after the fact (for example the split by number of names in the signal)
is an observation made after seeing the data and cannot be used to repair the rule.

Reader-facing files (Korean): `result/daytrade-redesign-final-report.docx`,
`result/daytrade-redesign-results.xlsx`.
