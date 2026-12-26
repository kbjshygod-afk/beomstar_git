"""Regression tests from the adversarial code review of engine version 2 (commit cd5f45a0): one test per
confirmed defect (R01-R07 the look-ahead check and the feature cache, G01-G09 the gate tools). Each test
states the behaviour a correct engine has; all of them failed on version 2 and pass on version 3.
The review itself is docs/redesign-2026-12/daytrade/review/engine-v2-code-review.md.
"""
import functools
import sys
import types


import numpy as np
import pandas as pd
import pytest

from dtlab_review_common import mk, walk_lab, walk_panel, fwd
from dtlab import feat, gates, krx, lab, panel, port, sim
from dtlab.sim import Costs, Exec

EX = Exec("moo", target=0.04, max_days=2)


def rule(F, peek=False):
    """Honest: codes that fell over 3 rows. peek=True keeps only those that rise tomorrow."""
    m = F.trd & (F.ret(3) < 0)
    if peek:
        m = m & (np.nan_to_num(fwd(F.r1, 1), nan=0.0) > 0)
    return m, -F.ret(3)


def shift(x, k):
    """k > 0: x of k rows earlier; k < 0: x of k rows LATER."""
    out = np.roll(np.asarray(x, np.float32), k, axis=0)
    if k > 0:
        out[:k] = np.nan
    if k < 0:
        out[k:] = np.nan
    return out


def lagged_rule(F, k):
    """k >= 1: honest (uses the change of k rows ago); k = -1: keeps only tomorrow's risers."""
    ref = np.nan_to_num(shift(F.r1, int(k)), nan=0.0)
    return F.trd & (F.ret(3) < 0) & (ref > (0.0 if k < 0 else -1.0)), -F.ret(3)


def must_refuse(L, honest, peeking, **kw):
    """Run the honest function (checked), then the peeking one: a correct Lab refuses the second."""
    L.run("honest", honest, EX, slots=3, **kw)
    with pytest.raises(ValueError):
        L.run("peeking", peeking, EX, slots=3, **kw)


# ---------------------------------------------------------------------------------------------------------
# R01: callables that are not plain functions share one reuse key
# ---------------------------------------------------------------------------------------------------------
class Rule:
    def __init__(self, peek):
        self.peek = peek

    def __call__(self, F):
        return rule(F, self.peek)

    def sig(self, F):
        return rule(F, self.peek)


def test_R01_functools_partial_reuses_the_check_of_another_partial(tmp_path):
    must_refuse(walk_lab(tmp_path), functools.partial(rule, peek=False), functools.partial(rule, peek=True))


def test_R01_callable_object_reuses_the_check_of_another_instance(tmp_path):
    must_refuse(walk_lab(tmp_path), Rule(False), Rule(True))


def test_R01_bound_method_reuses_the_check_of_another_method(tmp_path):
    must_refuse(walk_lab(tmp_path), Rule(False).sig, Rule(True).sig)


# ---------------------------------------------------------------------------------------------------------
# R02: values that are left out of the reuse key
# ---------------------------------------------------------------------------------------------------------
def test_R02_numpy_integer_lag_is_not_part_of_the_key(tmp_path):
    def make(k):
        def sig(F):
            return lagged_rule(F, k)
        return sig
    must_refuse(walk_lab(tmp_path), make(np.int64(1)), make(np.int64(-1)))


def test_R02_float_used_as_a_lag_is_not_part_of_the_key(tmp_path):
    def make(h):
        def sig(F):
            return lagged_rule(F, int(h))
        return sig
    must_refuse(walk_lab(tmp_path), make(1.0), make(-1.0))


def test_R02_keyword_only_default_is_not_part_of_the_key(tmp_path):
    def make(k):
        def sig(F, *, lag_rows=k):
            return lagged_rule(F, lag_rows)
        return sig
    must_refuse(walk_lab(tmp_path), make(1), make(-1))


CFG = types.SimpleNamespace(peek=False)


def _sig_cfg(F):
    return rule(F, CFG.peek)


def test_R02_attribute_of_a_settings_object_is_not_part_of_the_key(tmp_path):
    L = walk_lab(tmp_path)
    CFG.peek = False
    L.run("honest", _sig_cfg, EX, slots=3)
    CFG.peek = True
    try:
        with pytest.raises(ValueError):
            L.run("peeking", _sig_cfg, EX, slots=3)
    finally:
        CFG.peek = False


LAG = 1


def _sig_nested(F):
    f = lambda: lagged_rule(F, LAG)                # LAG is a global of the lambda's code, not of _sig_nested
    return f()


def test_R02_global_used_in_nested_code_is_not_part_of_the_key(tmp_path):
    global LAG
    L = walk_lab(tmp_path)
    LAG = 1
    L.run("honest", _sig_nested, EX, slots=3)
    LAG = -1
    try:
        with pytest.raises(ValueError):
            L.run("peeking", _sig_nested, EX, slots=3)
    finally:
        LAG = 1


def _h4(F): return rule(F, False)
def _h3(F): return _h4(F)
def _h2(F): return _h3(F)
def _h1(F): return _h2(F)
def _sig_deep(F): return _h1(F)


def test_R02_helper_four_calls_deep_is_not_part_of_the_key(tmp_path):
    global _h4
    L = walk_lab(tmp_path)
    L.run("honest", _sig_deep, EX, slots=3)
    keep = _h4

    def _h4(F):
        return rule(F, True)
    try:
        with pytest.raises(ValueError):
            L.run("peeking", _sig_deep, EX, slots=3)
    finally:
        _h4 = keep


# ---------------------------------------------------------------------------------------------------------
# R03: data outside the argument F that is not refused (and that the cut test cannot see)
# ---------------------------------------------------------------------------------------------------------
def _outside(L):
    """Tomorrow's change of every cell of the lab's FULL panel, and the panel's dates."""
    return np.nan_to_num(fwd(np.asarray(L.F.r1), 1), nan=0.0), np.asarray(L.dates)


def test_R03_outside_arrays_inside_a_dict_are_not_refused(tmp_path):
    L = walk_lab(tmp_path)
    nxt, dates = _outside(L)
    store = {"nxt": nxt, "dates": dates}

    def sig(F):
        rows = np.searchsorted(store["dates"], F.dates)
        return F.trd & (F.ret(3) < 0) & (store["nxt"][rows] > 0), -F.ret(3)
    with pytest.raises(ValueError):
        L.run("dict", sig, EX, slots=3)


def test_R03_outside_data_in_a_pandas_frame_is_not_refused(tmp_path):
    L = walk_lab(tmp_path)
    nxt, dates = _outside(L)
    df = pd.DataFrame(nxt, index=pd.DatetimeIndex(dates))

    def sig(F):
        return F.trd & (F.ret(3) < 0) & (df.reindex(pd.DatetimeIndex(F.dates)).to_numpy() > 0), -F.ret(3)
    with pytest.raises(ValueError):
        L.run("pandas", sig, EX, slots=3)


def test_R03_feat_held_as_an_attribute_is_not_refused(tmp_path):
    L = walk_lab(tmp_path)
    ns = types.SimpleNamespace(F=L.F)

    def sig(F):
        nxt = np.nan_to_num(fwd(np.asarray(ns.F.r1), 1), nan=0.0)
        return F.trd & (F.ret(3) < 0) & (nxt[np.searchsorted(ns.F.dates, F.dates)] > 0), -F.ret(3)
    with pytest.raises(ValueError):
        L.run("attribute", sig, EX, slots=3)


def test_R03_panel_read_from_disk_inside_the_signal_is_not_refused(tmp_path):
    L = walk_lab(tmp_path)
    path = str(tmp_path / "p")

    def sig(F):
        P = panel.load(path)
        nxt = np.nan_to_num(fwd(np.asarray(feat.Feat(P).r1), 1), nan=0.0)
        return F.trd & (F.ret(3) < 0) & (nxt[np.searchsorted(np.asarray(P["dates"]), F.dates)] > 0), -F.ret(3)
    with pytest.raises(ValueError):
        L.run("disk", sig, EX, slots=3)


def test_R03_gate_reading_outside_data_is_not_refused(tmp_path):
    L = walk_lab(tmp_path)
    box = {"up": np.nan_to_num(fwd(np.asarray(L.F.mkt_ret(0, "eq")), 1), nan=0.0) > 0, "dates": np.asarray(L.dates)}

    def gate(F):
        return box["up"][np.searchsorted(box["dates"], F.dates)]
    with pytest.raises(ValueError):
        L.run("gate", lambda F: rule(F), EX, slots=3, gate=gate)


# ---------------------------------------------------------------------------------------------------------
# gates.py against the pre-registration (docs/redesign-2026-12/daytrade/prereg.md)
# ---------------------------------------------------------------------------------------------------------
class StubLab:
    """Lab whose run() returns the numbers a configuration function carries (no market data needed)."""
    start_t, end_t = 0, 1600                    # v3: staggered() spreads its starts over the lab's signal period

    def __init__(self):
        self.calls = []

    def run(self, name, sig, ex, **kw):
        mean = float(sig(None))
        self.calls.append((name, ex, kw))
        return {"taken": {"mean_net_pct": mean, "n": 500}, "portfolio": {"total": mean / 10.0}}


CENTRE = {"drop": 0.10, "hold": 3, "target": 0.04, "stop": 0.07}


def knife_edge(p):
    """A rule that earns +1% per trade at its exact centre and loses 1% for ANY other value of drop / hold / stop /
    target: the opposite of a plateau."""
    ok = all(p[k] == CENTRE[k] for k in ("drop", "hold", "stop")) and p["target"] == CENTRE["target"]
    return dict(sig=lambda F: (1.0 if ok else -1.0), ex=Exec("moo", target=0.04, stop=p["stop"], max_days=int(p["hold"])))


def knife_edge_fixed_target(p):
    """The same, but the function ignores params['target'] (e.g. the target is written into the Exec by hand)."""
    ok = all(p[k] == CENTRE[k] for k in ("drop", "hold", "stop"))
    return dict(sig=lambda F: (1.0 if ok else -1.0), ex=Exec("moo", target=0.04, stop=p["stop"], max_days=int(p["hold"])))


def test_G01_plateau_T10_does_not_enforce_the_pre_registered_neighbourhood():
    """T10: every number moved by +-20% (day counts +-1). plateau() takes the neighbours from the caller and checks
    neither their size nor that every parameter is covered: a knife-edge rule passes with neighbours that are the
    centre itself, with one parameter left out, and with a configuration function that ignores `target`."""
    out = gates.plateau(StubLab(), knife_edge_fixed_target, CENTRE, {"drop": [0.10, 0.10], "hold": [3, 3]})
    assert not out["T10"]


def test_G02_staggered_T13_starts_all_lie_in_the_first_19_weeks():
    """T13 'the start day changed 20 ways': staggered() uses rows +0, +5, ..., +95 of a 1,600-row period. Positions
    live for a few rows, so after the first weeks the 20 portfolios are the same portfolio (train panel: the 20 totals
    differ by a standard deviation of 0.1-0.4 percentage points). A test of the start day must spread the starts."""
    L = StubLab()
    gates.staggered(L, lambda p: dict(sig=lambda F: 1.0, ex=EX), {})
    shifts = [kw["start_shift"] for _, _, kw in L.calls]
    assert max(shifts) >= 250                       # at least one start a year into the period


def _report(tmp_path, entry="moo"):
    L = walk_lab(tmp_path, T=700, N=12, tail=12, start_row=150, log=tmp_path / "trials.jsonl")

    def make(p):
        def sig(F):
            return F.trd & (F.ret(3) < p["drop"]), -F.ret(3)
        ex = Exec(entry, target=p["target"], max_days=int(p["hold"]))
        return dict(sig=sig, ex=ex, slots=3)
    params = {"drop": -0.02, "hold": 2, "target": 0.04}
    return L, gates.train_report(L, make, params)


def test_G03_train_report_all_gates_leaves_T11_out(tmp_path):
    """`all` is the conjunction of the gates present in the dict; T11 (at most 8 numeric parameters, no intraday
    stop) is never computed, so a report can say all=True without it."""
    _, rep = _report(tmp_path)
    assert "T11" in rep["gates"]


def test_G04_train_report_checks_the_candidate_on_six_cut_days_not_forty(tmp_path):
    """Pre-registration 6.1: a gate candidate is cut-tested on 40 or more days (a finalist on every signal day)."""
    _, rep = _report(tmp_path)
    assert rep["lookahead"]["cuts"] >= 40


def test_G05_train_report_has_no_c2_bootstrap_bound(tmp_path):
    """Pre-registration 6.3 / 6.5 rank the candidates by the bootstrap lower 5% bound of the C2 annual return. The
    report computes the bound on the BASE equity only (`c2 = base['_res']['C2']` is assigned and never used)."""
    _, rep = _report(tmp_path)
    assert any("c2" in k.lower() and "lcb" in k.lower() for k in rep)


def test_G06_gate_runs_are_not_written_to_the_trial_log(tmp_path):
    """Pre-registration 6.1: every run is logged automatically. gates._run passes log=False for the neighbour, target
    and staggered-start runs, so a parameter sweep through gates.plateau leaves no trace in the trial count."""
    log = tmp_path / "trials.jsonl"
    L = walk_lab(tmp_path, T=700, N=12, tail=12, start_row=150, log=log)

    def make(p):
        def sig(F):
            return F.trd & (F.ret(3) < p["drop"]), -F.ret(3)
        return dict(sig=sig, ex=Exec("moo", target=p["target"], max_days=2), slots=3)
    gates.plateau(L, make, {"drop": -0.02, "target": 0.04}, {"drop": [-0.016, -0.024]})
    n = sum(1 for _ in open(log)) if log.exists() else 0
    assert n >= 6                                   # centre + 2 neighbours + 3 targets were run


def test_G07_quick_gates_round_before_comparing():
    """Pre-registration 6.7: judged mechanically, no rounding: t = 3.4951, mean = 0.29996 %, drawdown = -20.004 %
    and a month share of 25.004 % must all fail. (Rewritten for the v3 result layout.)"""
    tk = {"n": 600, "entry_days": 300, "blocks": 60, "mean_net_pct": 0.29996, "t_gate": 3.4951, "by_year": {y: [100, 0.3] for y in lab.GATE_YEARS}}
    out = {"taken": tk, "portfolio": {"mdd": -0.20004, "total": 0.5, "bench_req_total": 0.1, "xB": -0.00004, "by_year": {y: 0.05 for y in lab.GATE_YEARS}},
           "variants": {"C2": {"same_trades_mean_pct": 0.1, "mean_net_pct": 0.1, "total": 0.2}, "E0": {"same_trades_mean_pct": 0.1, "mean_net_pct": 0.1}},
           "concentration": {"ex_top5_codes_krw": 1, "ex_top5_days_krw": 1, "max_month_share": 0.25004, "by_market_krw": {1: 1.0}}, "spec_check": {"ok": True}}
    g = lab.quick_gates(out)
    assert not (g["T2"] or g["T3"] or g["T7"] or g["T8"] or g["T9"]), g


# ---------------------------------------------------------------------------------------------------------
# R04 / R05 / R06: what the cut-day sampling of check_lookahead cannot see
# ---------------------------------------------------------------------------------------------------------
def _rare_peek(F):
    """Honest dip rule minus the names that fall more than 4.5% tomorrow (a peek acting on about 1 signal in 100)."""
    nxt = np.nan_to_num(fwd(F.ret(1), 1), nan=0.0)
    return F.trd & (F.ret(3) < -0.02) & ~(nxt < -0.045), -F.ret(3)


def _rare_honest(F):
    return F.trd & (F.ret(3) < -0.02), -F.ret(3)


def test_R04_rare_peek_is_refused_for_only_some_run_names(tmp_path):
    """The default check cuts 9 days, drawn with a seed made from the run NAME. A peek that changes few signal days
    is refused for some names and accepted for others; a refusal is not logged, so renaming the run redraws."""
    L = walk_lab(tmp_path, T=700, N=12, tail=8, start_row=150)
    a, b = np.asarray(_rare_honest(L.F)[0]), np.asarray(_rare_peek(L.F)[0])
    rows = slice(L.start_t, L.end_t + 1)
    assert (a[rows] != b[rows]).any(axis=1).sum() >= 5          # it is a real peek
    accepted = []
    for i in range(20):
        try:
            L.run(f"trial{i}", _rare_peek, EX)
            accepted.append(i)
        except ValueError:
            pass
    assert not accepted, f"accepted under {len(accepted)} of 20 run names: {accepted}"


def _veto_peek(F):
    """Honest dip rule, but no signal at all on a day before the market (the mean of all codes) falls more than 0.5%."""
    with np.errstate(all="ignore"):
        mkt = np.nansum(F.ret(1), axis=1) / F.N
    nxt = np.roll(mkt, -1)                                       # tomorrow's market change; np.roll wraps the last row
    return F.trd & (F.ret(3) < -0.02) & F.day(~(nxt < -0.005)), -F.ret(3)


def test_R05_day_veto_peek_passes_the_check_on_every_signal_day(tmp_path):
    """n_cuts=None ('every signal day', the check for a finalist) cuts only at days on which the full run HAS
    signals. A look-ahead that removes every signal of a day is therefore never cut at the days it acts on."""
    L = walk_lab(tmp_path, T=700, N=12, tail=8, start_row=150)
    a, b = np.asarray(_rare_honest(L.F)[0]), np.asarray(_veto_peek(L.F)[0])
    rows = slice(L.start_t, L.end_t + 1)
    removed = int(((a[rows].sum(axis=1) > 0) & (b[rows].sum(axis=1) == 0)).sum())
    assert removed >= 5                                          # the peek removes whole signal days
    res = L.check_lookahead(_veto_peek, n_cuts=None)
    assert not res["ok"], f"{removed} signal days removed by reading the next row; check on {res['cuts']} cut days says ok"


def _const_score(F):
    m = F.trd & (F.ret(3) < -0.02)
    return m, np.ones(m.shape)


def _tiny_peek_score(F):
    m = F.trd & (F.ret(3) < -0.02)
    return m, 1.0 + 1e-4 * np.nan_to_num(fwd(F.ret(1), 1), nan=0.0)     # ranks the day's signals by tomorrow's return


def test_R06_peek_below_the_score_tolerance_is_never_seen(tmp_path):
    """Scores are compared with rtol 1e-4 / atol 1e-6, a thousand times the float noise. A future-dependent term
    below that decides the ranking among equal scores and passes the check on every signal day."""
    L = walk_lab(tmp_path, T=700, N=12, tail=8, start_row=150)
    res = L.check_lookahead(_tiny_peek_score, n_cuts=None)
    ex = Exec("moc", target=0.5, max_days=2)                   # buy the close, sell the next close
    honest = L.run("const", _const_score, ex, slots=1, check=False)
    peek = L.run("tiny", _tiny_peek_score, ex, slots=1, check=False)
    assert peek["taken"]["mean_net_pct"] > honest["taken"]["mean_net_pct"] + 0.5      # the peek pays
    assert not res["ok"]


# ---------------------------------------------------------------------------------------------------------
# R07: the feature cache hands out writable arrays
# ---------------------------------------------------------------------------------------------------------
def test_R07_in_place_operation_in_a_signal_corrupts_the_feature_cache(tmp_path):
    """Feat hands out the cached array itself, writable. `s = F.ret(5); s *= -1` flips the cached feature on every
    call of the signal: the look-ahead check sees one sign, the portfolio run the other, and no error is raised."""
    L = walk_lab(tmp_path, T=400, N=8)

    def with_copy(F):
        return F.trd & (F.ret(3) < -0.02), -F.ret(5)

    def in_place(F):
        s = F.ret(5)
        s *= -1                                # in place: flips the array the cache holds
        return F.trd & (F.ret(3) < -0.02), s
    a = L.run("copy", with_copy, EX, slots=1, keep=True)
    try:
        b = L.run("inplace", in_place, EX, slots=1, keep=True)
    except ValueError:
        return                                 # refusing the write (a read-only cache) is a fix
    assert np.array_equal(a["_pf"]["taken"], b["_pf"]["taken"]), "the same rule, written in place, takes other trades"


# ---------------------------------------------------------------------------------------------------------
# G08 / G09: populations of the gates
# ---------------------------------------------------------------------------------------------------------
def test_G08_placebo_T12_ignores_which_signals_the_portfolio_takes(tmp_path):
    """T12 compares 'the mean per trade' with random entries. The trades of a rule are the ones its portfolio takes
    (T2 and T3 use those); placebo() averages ALL signals, so two rules with the same mask and OPPOSITE rankings -
    which trade different names - get the same T12 number."""
    L = walk_lab(tmp_path, T=500, N=40, tail=12, start_row=150)
    ex = Exec("moc", target=0.5, max_days=3)
    best_first = lambda F: (F.trd & (F.ret(3) < -0.01), F.ret(1))
    worst_first = lambda F: (F.trd & (F.ret(3) < -0.01), -F.ret(1))
    ra = L.run("a", best_first, ex, slots=3, check=False)
    rb = L.run("b", worst_first, ex, slots=3, check=False)
    assert ra["taken"]["mean_net_pct"] != rb["taken"]["mean_net_pct"]          # the two rules do trade differently
    ra = L.run("a", best_first, ex, slots=3, check=False, keep=True)      # v3: placebo() takes the run's trades and the taken mask
    rb = L.run("b", worst_first, ex, slots=3, check=False, keep=True)
    a = gates.placebo(L, ra["_res"]["BASE"], ra["_pf"]["taken"], ex, draws=5)
    b = gates.placebo(L, rb["_res"]["BASE"], rb["_pf"]["taken"], ex, draws=5)
    assert a["real_mean_net_pct"] != b["real_mean_net_pct"]
    assert abs(a["real_mean_net_pct"] - ra["taken"]["mean_net_pct"]) < 1e-9


def test_G09_signals_outside_the_universe_floor_are_neither_refused_nor_reported(tmp_path):
    """Pre-registration section 3: a candidate may tighten the floor (Feat.universe() defaults), never loosen it.
    Lab.run takes any mask; nothing in the result says how many signals or trades lie outside the floor."""
    L = walk_lab(tmp_path, T=400, N=8, start_row=100)      # v3 panel helper: rows 100..119 are below 120 traded rows
    u = np.asarray(L.F.universe())
    sig = lambda F: (F.trd & (F.ret(3) < -0.02), -F.ret(3))
    m = np.asarray(sig(L.F)[0])
    outside = int((m & ~u)[L.start_t:L.end_t + 1].sum())
    assert outside > 0
    try:
        res = L.run("no floor", sig, EX)
    except ValueError:
        return                                             # refusing is a fix
    assert any("floor" in k or "univ" in k for k in res), f"{outside} signals outside the floor, nothing in the result says so"
