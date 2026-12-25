"""tools/redesign_study.py: the empty variant is the engine, the failed-breakout exit and the risk
multiplier do what docs/redesign-2026-12/ says on hand-made bars, and the follow-through regime
never reads an outcome before it is known."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import redesign_study as D  # noqa: E402
from swing_engine.params import resolve  # noqa: E402
from swing_engine.portfolio import PortfolioConfig, simulate  # noqa: E402

STOP = 10.0


def _cfg(cost=0.0, whole=False):
    p = dict(resolve("KOSDAQ"))
    p["stop_pct"] = STOP
    return PortfolioConfig(params=p, cost_pct=cost, integer_shares=whole, initial_equity=1_000_000.0)


def _one(bars, pivot=100.0, exit_ma=0.0):
    """One symbol, signal on bar 0 (close 101 over pivot 100); `bars` are (o, h, l, c) after it."""
    rows = [(100.0, 101.0, 99.0, 101.0)] + list(bars)
    idx = pd.bdate_range("2021-01-04", periods=len(rows))
    f = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    f["exit_ma"] = exit_ma
    f["pivot"] = pivot
    sig = np.zeros(len(rows), bool)
    sig[0] = True
    f["full_signal"] = sig
    f["rs_key"] = 90.0
    return {"A.KQ": f}


def _random_frames(seed=3, n=400, symbols=12):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2019-01-01", periods=n)
    out = {}
    for k in range(symbols):
        c = 100 * np.exp(np.cumsum(rng.normal(0.0005, 0.03, n)))
        o = c * (1 + rng.normal(0, 0.01, n))
        h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.01, n)))
        l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.01, n)))
        f = pd.DataFrame({"open": o, "high": h, "low": l, "close": c}, index=idx)
        f["exit_ma"] = f["close"].rolling(50).mean()
        f["pivot"] = f["high"].shift(1).rolling(20).max()
        f["full_signal"] = rng.random(n) < 0.08
        f["rs_key"] = rng.random(n) * 100
        if k % 4 == 0:
            f = f.drop(f.index[50:60])
        out[f"S{k:02d}.KQ"] = f
    return out


@pytest.mark.parametrize("whole,cost", [(True, 0.2), (False, 0.2), (True, 0.0)])
def test_empty_variant_is_the_engine(whole, cost):
    frames = _random_frames()
    cfg = _cfg(cost=cost, whole=whole)
    ok, why = D.same_as_engine(frames, cfg)
    assert ok, why
    assert len(simulate(frames, cfg).trades) > 30


def test_failed_breakout_sells_at_the_next_open():
    # entry 102 at bar 1; bar 2 closes 99 < pivot 100 -> sold at bar 3's open 98
    f = _one([(102, 103, 101, 102), (101, 101, 98.5, 99), (98, 99, 97, 98), (98, 98, 98, 98)])
    t = D.simulate_variant(f, _cfg(), D.Variant("x", fail_bars=5)).trades
    assert len(t) == 1 and t.iloc[0]["exit_type"] == "FAIL"
    assert t.iloc[0]["exit_price"] == 98 and t.iloc[0]["exit_date"] == "2021-01-07"
    base = D.simulate_variant(f, _cfg()).trades
    assert len(base) == 0                                          # without the rule it is still held


def test_failed_breakout_window_is_respected():
    # the close below the pivot comes on the 3rd bar held; a 2-bar window ignores it
    f = _one([(102, 103, 101, 102), (102, 103, 101, 102), (101, 101, 98.5, 99), (98, 99, 97, 98)])
    assert len(D.simulate_variant(f, _cfg(), D.Variant("x", fail_bars=2)).trades) == 0
    assert len(D.simulate_variant(f, _cfg(), D.Variant("x", fail_bars=3)).trades) == 1


def test_stop_comes_before_the_failed_breakout():
    # bar 2's low breaks the 10% stop (91.8): a STOP that day, not a FAIL the next day
    f = _one([(102, 103, 101, 102), (95, 95, 90, 92), (92, 92, 92, 92)])
    t = D.simulate_variant(f, _cfg(), D.Variant("x", fail_bars=5)).trades
    assert t.iloc[0]["exit_type"] == "STOP"


def test_risk_multiplier_scales_and_blocks():
    f = _one([(102, 103, 101, 102)] * 3)
    idx = f["A.KQ"].index
    full = D.simulate_variant(f, _cfg(), D.Variant("x")).trades
    half = D.simulate_variant(f, _cfg(), D.Variant("x", risk=lambda c: pd.Series(0.5, index=idx))).trades
    none = D.simulate_variant(f, _cfg(), D.Variant("x", risk=lambda c: pd.Series(0.0, index=idx))).trades
    assert len(none) == 0 and len(full) == 0                       # still open at the end
    eqf = D.simulate_variant(f, _cfg(), D.Variant("x")).equity
    eqh = D.simulate_variant(f, _cfg(), D.Variant("x", risk=lambda c: pd.Series(0.5, index=idx))).equity
    eqn = D.simulate_variant(f, _cfg(), D.Variant("x", risk=lambda c: pd.Series(0.0, index=idx))).equity
    assert eqn["n_positions"].max() == 0
    assert eqh["positions_value"].iloc[-1] == pytest.approx(eqf["positions_value"].iloc[-1] / 2, rel=0.01)
    assert len(half) == 0


def test_follow_through_uses_only_known_outcomes():
    n = 80
    idx = pd.bdate_range("2021-01-04", periods=n)
    frames = {}
    for k in range(6):
        f = pd.DataFrame({"close": 100.0, "pivot": 99.0}, index=idx)
        sig = np.zeros(n, bool)
        sig[10] = True                                               # outcome known on bar 15
        f["full_signal"] = sig
        frames[f"S{k}"] = f
    ft = D.follow_through(frames)
    assert ft["ft_n"].iloc[14] == 0 and ft["ft_n"].iloc[15] == 6     # not before bar 10 + 5
    assert ft["ft_share"].iloc[15] == 100.0
    assert ft["ft_n"].iloc[15 + D.FT_WINDOW] == 0                    # out of the 20-bar window
    # the threshold is the median of earlier days only: on the first day with data it is unknown
    assert not bool(ft["ft_ok"].iloc[15])


def test_follow_through_needs_enough_outcomes():
    n = 40
    idx = pd.bdate_range("2021-01-04", periods=n)
    frames = {}
    for k in range(D.FT_MIN_EVENTS - 1):
        f = pd.DataFrame({"close": 100.0, "pivot": 99.0}, index=idx)
        sig = np.zeros(n, bool)
        sig[3] = True
        f["full_signal"] = sig
        frames[f"S{k}"] = f
    ft = D.follow_through(frames)
    assert ft["ft_share"].isna().all() and not ft["ft_ok"].any()


def test_gate_is_anded_with_the_base_signal():
    frames = _random_frames(symbols=3)
    base = {s: f["full_signal"].to_numpy(bool) for s, f in frames.items()}
    v = D.Variant("x", gate=lambda f, c: pd.Series(f.index.dayofweek == 0, index=f.index))
    out = D.apply_signals(frames, base, v, {}, frames)
    for s, f in out.items():
        assert not (f["full_signal"].to_numpy() & ~base[s]).any()
        assert (f["full_signal"].to_numpy() == (base[s] & (frames[s].index.dayofweek == 0))).all()
