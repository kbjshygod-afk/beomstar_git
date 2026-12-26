# Review records of the pre-registration and the engine

Four independent checks made before any exploration. Paths that begin with a scratch directory point to
working files that are not in the repository; the scripts that matter were moved to `trading/dtlab/verify/`
and `trading/tests/`.

| File | What was checked | Outcome |
|---|---|---|
| `prereg-redteam.md` | The second edition of `../prereg.md`, attacked finding by finding (F01-F22) | Third edition: see its change log (what was tightened, loosened, rejected, and why) |
| `engine-v2-code-review.md` | Engine version 2 (commit cd5f45a0): look-ahead check, feature cache, gate tools (R01-R07, G01-G09) | Fixed in version 3; one regression test per finding in `trading/tests/test_dtlab_review.py`. The reviewer's own differential tests of `sim.py` / `port.py` were not run; that comparison is the next row |
| `spec-ambiguities.md` | `trading/dtlab/SPEC.md` read by a second implementer who never saw the engine | Wording of SPEC version 3 (no behaviour change). The second implementation is `trading/dtlab/verify/ref_sim.py`; compared with the engine on the train panel: 140,000 signals x 216 execution settings (14,696,505 filled trades) and 36 portfolios, no difference |
| `gate-statistics.md` | False-pass rates of the statistical gates under a zero-mean null on the train panel | Thresholds of T3 / V2 / H2 in the third edition |

All four read the train panel only (2014-01-02 .. 2021-12-30).
