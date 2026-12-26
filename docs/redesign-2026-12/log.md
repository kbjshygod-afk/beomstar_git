# Redesign log (what happened, in order)

## 2026-12-09
- Retrospective written (`docs/swing-retrospective-2026-12.md`), shared brief written, Claude's round-1
  answer committed before any other answer was read (commit 30fe88f8).
- Codex and Antigravity CLIs reinstalled (lost in the 11-23 container reset); sign-ins wait for the owner.
- The FinanceData/marcap repository is gone from GitHub (`add_repo` and raw downloads: not found),
  so the delisted Korean members can no longer be rebuilt from it. Replacement: `tools/krx_history.py`
  downloads the same daily all-stock file from the KRX Open API (existing `KRX_API_KEY`) into the
  marcap layout; `krx-history.yml` keeps it as a run artifact; `swing-research.yml` runs studies on it.
- `tools/redesign_study.py` written with tests (10 pass). Engine equivalence on the 2026-09-29
  snapshot: 1,068 trades both, and the published numbers reproduce (v1 CAGR 12.03%, v2 790 trades 15.18%).

### Disclosure: Claude saw hypothesis results before the pre-registration
The equivalence run should have been `--check-only`; it ran all variants on the snapshot WITHOUT the
delisted members (survivorship-biased, not the decision data). Claude saw these numbers before
`prereg.md` was written. They are recorded here so nobody can tune toward them unseen:

| Variant | Trades | CAGR | PF | Win | Max DD | 1st-half excess | 2nd-half excess |
|---|---|---|---|---|---|---|---|
| V0 v1 | 1,068 | 12.03% | 1.23 | 25.7% | -44.0% | +13.8pp | +6.5pp |
| V0 v2 (breadth 50) | 790 | 15.18% | 1.40 | 28.0% | -33.4% | +16.2pp | +10.3pp |
| H1 failed-breakout exit 5 | 1,277 | 11.25% | 1.22 | 23.0% | -43.8% | +9.2pp | +9.0pp |
| H2 follow-through regime | 660 | 13.87% | 1.50 | 28.0% | -38.2% | +6.9pp | +16.2pp |
| H3 graded exposure | 1,024 | 13.85% | 1.34 | 26.7% | -37.0% | +14.2pp | +9.6pp |
| H4 index 50-day + breadth 50 | 679 | 13.93% | 1.46 | 28.1% | -31.9% | +11.0pp | +12.5pp |

Consequences: Claude's H1-H4 stay exactly as written in round 1 (no edits after seeing this). The
decision runs use the delisted-filled data, path noise, KOSPI and the unseen 2026-09-29..12-08
period, with criteria fixed in `prereg.md` before those runs. Codex and Antigravity are told about
this disclosure; their own hypotheses were not seen by anyone when it happened.

## 2026-12-09 18:30 UTC: baseline reproduced on delisted-inclusive data

- KRX Open API history (run 48341220534): 2014-01-02..2026-12-08, 6,752 calls, 404 holidays, no gaps.
- Delisted members rebuilt from it: KOSDAQ 74 of 767 (still missing 0), KOSPI 41 of 440 (still missing 0).
  Check against 30 surviving members: median return correlation 0.995 / 0.994, returns differ on ~1% of days.
- `redesign_study.py --check-only` (run 48373875557): day loop = engine on both markets.
  - KOSDAQ V0_base: 1,122 trades, CAGR 10.00%, PF 1.20, MDD -41.0%. Same as the 11-13 record (1,122 / 10.0%).
  - KOSPI V0_base: 653 trades, CAGR 13.84%, PF 1.46, MDD -34.0%, half 2 -8.6%.
- Only V0_base was run. No hypothesis was run on this data. Decision runs wait for prereg.md.

## 2026-12-16: blind round with Claude models, then switch to external models

- The owner judged the current strategy a failure and asked for a redesign on the same infrastructure.
- `brief-addendum-2026-12-16.md` added (strategy layer open, corporate-action handling and portfolio limits required, updated facts).
- Blind proposals received: `round2-sonnet.md`, `round2-fable.md` (both: drop the breakout trigger, rank rotation on the liquid KRX universe, breadth-scaled exposure, portfolio risk limits). The Opus proposal was stopped unfinished.
- The owner does not trust Claude models cross-checking each other and wants external models. Paste-ready prompts: `external/step1-blind-design.md` (blind design) and `external/step2-critique.md` (critique of the two Claude proposals).
- No hypothesis has been run. `prereg.md` waits for the external answers.
