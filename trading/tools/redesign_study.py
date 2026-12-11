"""Redesign study (docs/redesign-2026-12/): entry gates, a failed-breakout exit and graded risk,
each tested alone against the current rules on the point-in-time universe.

    python tools/redesign_study.py --data DATA_DIR --out OUT_DIR [--market KOSDAQ] [--other KOSPI]
        [--reps 40] [--jobs 4] [--only H1,H2] [--check-only]

Research tooling only: its own day loop (simulate_variant) touches neither the engine, the ledger
nor the rules. With an empty variant the loop is the engine's loop; every run compares the two
trade by trade before anything else is computed (same_as_engine) and stops if they differ.

A variant may change four things, each on information up to the signal bar only:
  gate     an extra condition ANDed with the engine's full_signal (market or stock level)
  signal   a replacement for the breakout signal (the trend template, RS, membership kept)
  fail     a failed-breakout exit: within N bars after the entry, a close below the pivot that the
           entry broke -> sell at the next open (the stop and the exit line still apply first)
  risk     a multiplier of the 0.75% risk per trade by date (0 = no new entry that day)

Context series (computed once on the unperturbed data, from each day's index members):
  breadth   % of members closing above their own 200-day MA
  ft_share  breakout follow-through: of the full signals whose 5-bar outcome became known in the
            last 20 bars, the % whose close 5 bars after the signal was above its pivot
  ft_ok     ft_share >= its own expanding median (earlier days only) and at least 5 outcomes
The hypotheses and the pass criteria are fixed in docs/redesign-2026-12/prereg.md before the run.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import path_noise as P                                          # noqa: E402

SLIM = ["open", "high", "low", "close", "exit_ma", "full_signal", "rs_key", "pivot"]
FT_WINDOW, FT_HORIZON, FT_MIN_EVENTS = 20, 5, 5
REGISTERED = {"market": "KOSDAQ", "other": "KOSPI", "reps": 40, "drop_pct": 10.0, "seed": P.SEED,
              "window": ("2016-09-26", "2026-09-28")}
_W: dict = {}


@dataclass(frozen=True)
class Variant:
    label: str
    gate: Callable | None = None          # (frame, ctx) -> bool Series on the frame's index
    signal: Callable | None = None        # (frame, ctx) -> bool Series replacing the breakout signal
    fail_bars: int | None = None          # failed-breakout exit window (bars after the entry)
    risk: Callable | None = None          # ctx -> multiplier Series by date


# ---------------------------------------------------------------- context
def breadth_pct(frames: dict, member: pd.DataFrame) -> pd.Series:
    close = pd.DataFrame({s: f["close"] for s, f in frames.items()})
    ma = pd.DataFrame({s: f["ma200"] for s, f in frames.items()})
    mem = member.reindex(index=close.index, columns=close.columns).fillna(False).astype(bool)
    valid = mem & ma.notna()
    return ((close > ma) & valid).sum(axis=1) / valid.sum(axis=1).replace(0, np.nan) * 100


def follow_through(frames: dict) -> pd.DataFrame:
    """Daily ft_share / ft_n / ft_ok from every full signal of the universe (traded or not). The
    outcome of a signal on bar s is known on bar s+5 (its own bars), so day t uses outcomes dated
    t-19..t only: no look-ahead."""
    events = []
    for f in frames.values():
        sig = f["full_signal"].fillna(False).to_numpy(bool)
        if not sig.any():
            continue
        c, pv, idx = f["close"].to_numpy(float), f["pivot"].to_numpy(float), f.index
        for i in np.flatnonzero(sig):
            k = i + FT_HORIZON
            if k < len(f) and np.isfinite(c[k]) and np.isfinite(pv[i]):
                events.append((idx[k], 1.0 if c[k] > pv[i] else 0.0))
    cal = pd.DatetimeIndex(sorted(set().union(*[f.index for f in frames.values()])))
    if not events:
        return pd.DataFrame({"ft_share": np.nan, "ft_n": 0, "ft_ok": False}, index=cal)
    ev = pd.DataFrame(events, columns=["date", "ok"]).groupby("date")["ok"].agg(["sum", "count"]).reindex(cal, fill_value=0)
    s = ev["sum"].rolling(FT_WINDOW, min_periods=1).sum()
    n = ev["count"].rolling(FT_WINDOW, min_periods=1).sum()
    share = (s / n.replace(0, np.nan) * 100).where(n >= FT_MIN_EVENTS)
    med = share.expanding().median().shift(1)                     # earlier days only
    ok = (share >= med) & share.notna() & med.notna()
    return pd.DataFrame({"ft_share": share, "ft_n": n, "ft_ok": ok})


def context(frames: dict, member: pd.DataFrame, bench: pd.DataFrame) -> dict:
    from swing_engine.indicators import normalize_bars, sma
    b = normalize_bars(bench, require_ohlc=False)
    ft = follow_through(frames)
    return {"breadth": breadth_pct(frames, member), "bench_close": b["close"], "bench_ma50": sma(b["close"], 50),
            "ft_ok": ft["ft_ok"], "ft_share": ft["ft_share"]}


def on_dates(series: pd.Series, index) -> pd.Series:
    """A context series read on a frame's dates (as of each date; missing -> False/NaN)."""
    return series.reindex(index)


# ---------------------------------------------------------------- hypotheses (prereg.md)
def _breadth_ge(x):
    return lambda f, c: on_dates(c["breadth"], f.index) >= x


def _graded(ctx) -> pd.Series:
    b = ctx["breadth"]
    return pd.Series(np.where(b >= 50, 1.0, np.where(b >= 35, 0.5, 0.0)), index=b.index).where(b.notna(), 0.0)


HYPOTHESES: dict[str, Variant] = {
    "V0_base": Variant("기준 v1 (현재 코스닥 룰)"),
    "V0_v2": Variant("기준 v2 (폭 50)", gate=_breadth_ge(50.0)),
    "H1_fail5": Variant("실패 돌파 청산 5봉", fail_bars=5),
    "H2_followthrough": Variant("돌파 성공률 레짐", gate=lambda f, c: on_dates(c["ft_ok"], f.index).fillna(False).astype(bool)),
    "H3_graded": Variant("폭 단계 비중 (50/35)", risk=_graded),
    "H4_ma50_breadth": Variant("지수 50일선 + 폭 50",
                               gate=lambda f, c: (on_dates(c["breadth"], f.index) >= 50.0)
                               & (on_dates(c["bench_close"], f.index) > on_dates(c["bench_ma50"], f.index))),
}
BASE = "V0_base"


# ---------------------------------------------------------------- day loop
def simulate_variant(frames: dict, cfg, v: Variant = Variant("empty"), ctx: dict | None = None):
    """swing_engine.portfolio.simulate with the changes of `v`. `frames` already carry the
    variant's full_signal (apply_signals); the loop adds the failed-breakout exit and the risk
    multiplier. With an empty variant every step is the engine's."""
    from swing_engine.portfolio import PortfolioResult, _cfg_dict, _d
    from swing_engine.data import truncate
    from swing_engine.sizing import position_qty
    from swing_engine.state import PositionMachine
    p = cfg.params
    stop_pct = float(p["stop_pct"])
    c_rate = float(cfg.cost_pct) / 100.0
    whole = cfg.whole_shares
    syms = sorted(frames)
    S = len(syms)
    empty = PortfolioResult(pd.DataFrame(columns=["cash", "positions_value", "equity", "exposure_pct", "n_positions"]),
                            pd.DataFrame(), pd.DataFrame(), config=_cfg_dict(cfg))
    if S == 0:
        return empty
    frames = {s: truncate(frames[s], cfg.as_of) for s in syms}
    cal = pd.DatetimeIndex(sorted(set().union(*[f.index for f in frames.values()])))
    if cfg.test_start is not None:
        cal = cal[cal >= pd.Timestamp(cfg.test_start)]
    if len(cal) == 0:
        return empty

    def panel(col, fill=np.nan, dtype=float):
        arr = np.full((len(cal), S), fill, dtype=dtype)
        for j, s in enumerate(syms):
            x = frames[s][col].reindex(cal).to_numpy()
            arr[:, j] = pd.Series(x).fillna(False).astype(bool).to_numpy() if dtype is bool else x.astype(float)
        return arr

    O, L, C = panel("open"), panel("low"), panel("close")
    EMA, RS, PV = panel("exit_ma"), panel("rs_key"), panel("pivot")
    SIG = panel("full_signal", False, bool)
    HAS = (C > 0) & (O > 0) & (L > 0)
    mult = np.ones(len(cal))
    if v.risk is not None:
        mult = v.risk(ctx).reindex(cal).fillna(0.0).to_numpy(float)

    last_close = np.full(S, np.nan)
    for j, s in enumerate(syms):
        pre = frames[s]["close"]
        pre = pre[pre.index < cal[0]].dropna()
        if len(pre):
            last_close[j] = pre.iloc[-1]

    machines = [PositionMachine(stop_pct=stop_pct) for _ in syms]
    qty = np.zeros(S)
    pending: dict[int, dict] = {}
    open_tr: dict[int, dict] = {}
    trades, skipped, rows = [], [], []
    cash = float(cfg.initial_equity)

    def close_trade(j, d, price, kind):
        nonlocal cash
        tr = open_tr.pop(j)
        q = qty[j]
        proceeds = q * price * (1 - c_rate)
        cash += proceeds
        net = proceeds - tr["cost_basis"]
        tr.update(exit_date=_d(d), exit_price=float(price), exit_type=kind, exit_cost=q * price * c_rate,
                  net_pnl=net, pnl_pct=net / tr["cost_basis"] * 100 if tr["cost_basis"] else np.nan,
                  price_pnl_pct=(price / tr["entry_price"] - 1) * 100, bars_held=int(tr.pop("_bars", 0)),
                  days_held=(pd.Timestamp(d) - pd.Timestamp(tr["entry_date"])).days)
        tr.pop("_pivot", None)
        trades.append(tr)
        qty[j] = 0.0

    for i, d in enumerate(cal):
        has = HAS[i]
        for j in [j for j in open_tr if has[j] and machines[j].exit_pending]:
            ev = machines[j].fill_exit(d, O[i, j], bar=i)
            close_trade(j, d, ev.price, "FAIL" if open_tr[j].get("_failed") else "EXIT_MA")
        cands = [j for j in pending if has[j]]
        cands.sort(key=lambda j: (-(pending[j]["rs"] if not math.isnan(pending[j]["rs"]) else -np.inf), syms[j]))
        alloc_done = False
        for j in cands:
            m = machines[j]
            pe = pending.pop(j)
            o = O[i, j]
            reason = None
            q = 0.0
            if alloc_done:
                reason = "cash"
            elif not (o > 0) or not (pe["desired_qty"] > 0):
                reason = "size"
            else:
                afford = cash / (o * (1 + c_rate))
                q = min(pe["desired_qty"], afford)
                if whole:
                    q = float(math.floor(q))
                too_small = (q < 1) if whole else (q * o < cfg.min_fill_value
                                                   or q < cfg.min_fill_frac * pe["desired_qty"])
                if q <= 0 or too_small:
                    reason = "cash"
            if reason:
                m.cancel_entry()
                skipped.append({"symbol": syms[j], "signal_date": pe["signal_date"], "date": _d(d),
                                "reason": reason, "rs": pe["rs"], "desired_qty": pe["desired_qty"], "cash": cash})
                continue
            partial = q < pe["desired_qty"]
            m.fill_entry(d, o, bar=i)
            qty[j] = q
            cost_basis = q * o * (1 + c_rate)
            cash -= cost_basis
            open_tr[j] = {"symbol": syms[j], "signal_date": pe["signal_date"], "signal_close": pe["signal_close"],
                          "rs_at_signal": pe["rs"], "entry_date": _d(d), "entry_price": float(o),
                          "qty": q, "desired_qty": pe["desired_qty"], "partial": bool(partial),
                          "stop_price": m.stop_price, "entry_cost": q * o * c_rate,
                          "cost_basis": cost_basis, "_bars": 0, "_pivot": pe["pivot"]}
            if partial:
                alloc_done = True
        for j in list(open_tr):
            if not has[j]:
                continue
            m = machines[j]
            tr = open_tr[j]
            tr["_bars"] += 1
            ev = m.check_exit(d, O[i, j], L[i, j], C[i, j], EMA[i, j], bar=i)
            if ev is not None and ev.type == "STOP":
                close_trade(j, d, ev.price, "STOP")
                continue
            if ev is not None and ev.type == "EXIT_SIGNAL":
                tr["exit_signal_date"] = _d(d)
            elif (v.fail_bars is not None and not m.exit_pending and tr["_bars"] <= v.fail_bars
                  and np.isfinite(tr["_pivot"]) and C[i, j] < tr["_pivot"]):
                m.exit_pending = True                                     # sell at the next open
                tr["_failed"] = True
                tr["exit_signal_date"] = _d(d)
        last_close[has] = C[i, has]
        pos_value = float(sum(qty[j] * last_close[j] for j in open_tr))
        equity = cash + pos_value
        if mult[i] > 0:
            for j in np.flatnonzero(has & SIG[i]):
                m = machines[j]
                if m.in_pos:
                    continue
                ev = m.arm_signal(d, True, C[i, j], bar=i)
                if ev is not None:
                    pending[j] = {"signal_date": _d(d), "signal_close": float(C[i, j]), "rs": float(RS[i, j]),
                                  "pivot": float(PV[i, j]), "equity": equity,
                                  "desired_qty": position_qty(equity, C[i, j], stop_pct, cfg.risk_pct * mult[i], whole)}
        rows.append((d, cash, pos_value, equity, len(open_tr)))

    eq = pd.DataFrame(rows, columns=["date", "cash", "positions_value", "equity", "n_positions"]).set_index("date")
    eq["exposure_pct"] = eq["positions_value"] / eq["equity"] * 100
    tdf = pd.DataFrame(trades)
    if len(tdf):
        tdf = tdf.drop(columns=[c for c in tdf.columns if c.startswith("_")])
    return PortfolioResult(eq, tdf, pd.DataFrame(skipped), config=_cfg_dict(cfg))


def apply_signals(frames: dict, base_sig: dict, v: Variant, ctx: dict, full: dict) -> dict:
    """Slim frames whose full_signal is the variant's: (signal replacement or the engine's signal)
    AND gate. `full` are the prepared frames the gate and the signal read."""
    out = {}
    for s, g in frames.items():
        sig = base_sig[s]
        if v.signal is not None:
            sig = pd.Series(v.signal(full[s], ctx), index=g.index).fillna(False).to_numpy(bool)
        if v.gate is not None:
            sig = sig & pd.Series(v.gate(full[s], ctx), index=g.index).fillna(False).to_numpy(bool)
        h = g.copy()
        h["full_signal"] = sig
        out[s] = h
    return out


def same_as_engine(frames: dict, cfg) -> tuple[bool, str]:
    from swing_engine.portfolio import simulate
    a, b = simulate(frames, cfg), simulate_variant(frames, cfg)
    if len(a.trades) != len(b.trades):
        return False, f"trades {len(a.trades)} vs {len(b.trades)}"
    if len(a.trades):
        cols = [c for c in a.trades.columns if c in b.trades.columns]
        try:
            pd.testing.assert_frame_equal(a.trades[cols].reset_index(drop=True), b.trades[cols].reset_index(drop=True),
                                          check_exact=False, rtol=1e-12, atol=1e-9)
        except AssertionError as e:
            return False, str(e).splitlines()[0]
    if not np.allclose(a.equity["equity"].to_numpy(), b.equity["equity"].to_numpy(), rtol=1e-12, atol=1e-6):
        return False, "equity differs"
    return True, f"{len(a.trades)} trades"


# ---------------------------------------------------------------- data and metrics
def prepare(data_dir: str, market: str, regime_none: bool = True):
    """Prepared point-in-time frames of `market` with the KOSDAQ v1 regime (none) so every gate is
    tested against the same base signal, the slim frames the loop reads, the base signal, ctx."""
    import robustness as R
    from swing_engine.indicators import normalize_bars
    from swing_engine.params import resolve
    snap, _, bench = R.load(data_dir, market)
    frames = dict(snap["frames"])
    preset = resolve(market)
    cfg = R._cfg(preset)
    dates = normalize_bars(bench, require_ohlc=False).index
    rdates, sets = R.membership_rows(market, Path(data_dir) / R.MEMBERSHIP_FILES[market], sorted(frames))
    member = R.membership_mask(rdates, sets, dates, sorted(frames))
    full = R.prepare_pit(frames, bench, cfg, member)
    slim = {s: f[SLIM].copy() for s, f in full.items()}
    base_sig = {s: f["full_signal"].fillna(False).to_numpy(bool).copy() for s, f in full.items()}
    return full, slim, base_sig, cfg, bench, context(full, member, bench)


def row(res, bench, market: str) -> dict:
    import robustness as R
    s = R.summarize(res, bench, market)
    f = (s or {}).get("full") or {}
    out = {k: f.get(k) for k in ("trades", "cagr_pct", "excess_cagr_pp", "profit_factor", "win_rate_pct",
                                 "avg_win_pct", "avg_loss_pct", "max_drawdown_pct", "exposure_pct")}
    for h in ("h1", "h2"):
        x = (s or {}).get(h) or {}
        out[f"{h}_excess_pp"] = x.get("excess_cagr_pp")
        out[f"{h}_cagr_pct"] = x.get("cagr_pct")
        out[f"{h}_pf"] = x.get("profit_factor")
    out["sharpe"] = ((s or {}).get("risk") or {}).get("sharpe")
    t = res.trades
    if len(res.equity):
        out["first_date"], out["last_date"] = (pd.Timestamp(x).strftime("%Y-%m-%d") for x in res.equity.index[[0, -1]])
    if len(t):
        out["exit_types"] = {k: int(v) for k, v in t["exit_type"].value_counts().items()}
        out["median_bars_held"] = float(t["bars_held"].median())
    return out


def run_variant(key: str, w: dict, slim: dict | None = None) -> dict:
    v = HYPOTHESES[key]
    fr = apply_signals(slim if slim is not None else w["slim"], w["base_sig"], v, w["ctx"], w["full"])
    return row(simulate_variant(fr, w["cfg"], v, w["ctx"]), w["bench"], w["market"])


def _job(job):
    mode, rep, keys = job
    w = _W
    out = {}
    for k in keys:
        v = HYPOTHESES[k]
        fr = apply_signals(w["slim"], w["base_sig"], v, w["ctx"], w["full"])
        fr = P.perturb(fr, mode, rep, w["drop_pct"], w["seed"])           # the same perturbation for every variant
        out[k] = row(simulate_variant(fr, w["cfg"], v, w["ctx"]), w["bench"], w["market"])
    return {"mode": mode, "rep": rep, "rows": out}


def paired(runs: list, keys: list) -> dict:
    out = {}
    for mode in P.MODES:
        rs = [r for r in runs if r["mode"] == mode]
        if not rs:
            continue
        m = {}
        for k in keys:
            if k == BASE:
                continue
            d = {}
            for met in ("cagr_pct", "profit_factor", "max_drawdown_pct", "excess_cagr_pp"):
                diffs = [r["rows"][k][met] - r["rows"][BASE][met] for r in rs
                         if r["rows"][k].get(met) is not None and r["rows"][BASE].get(met) is not None]
                d[met] = P.dist(diffs) | {"ahead_pct": float(np.mean([x > 0 for x in diffs]) * 100) if diffs else None,
                                         "n": len(diffs)}
            m[k] = d
        out[mode] = {"reps": len(rs), "diff": m}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--market", default="KOSDAQ")
    ap.add_argument("--other", default="KOSPI")
    ap.add_argument("--reps", type=int, default=40)
    ap.add_argument("--drop-pct", type=float, default=10.0)
    ap.add_argument("--seed", type=int, default=P.SEED)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", default="", help="comma-separated hypothesis keys (the baselines always run)")
    ap.add_argument("--check-only", action="store_true", help="engine equivalence and base rows only")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    keys = list(HYPOTHESES) if not a.only else [BASE, "V0_v2"] + [k for k in a.only.split(",") if k in HYPOTHESES]
    result = {"settings": vars(a) | {"keys": keys}}
    for mk in [a.market] + ([a.other] if a.other else []):
        full, slim, base_sig, cfg, bench, ctx = prepare(a.data, mk)
        ok, msg = same_as_engine(slim, cfg)
        print(f"{mk}: day loop = engine: {ok} ({msg})", flush=True)
        if not ok:
            raise SystemExit(f"{mk}: the study loop does not reproduce the engine: {msg}")
        w = {"full": full, "slim": slim, "base_sig": base_sig, "cfg": cfg, "bench": bench, "ctx": ctx, "market": mk,
             "drop_pct": a.drop_pct, "seed": a.seed}
        rows = {}
        for k in (keys if not a.check_only else [BASE]):
            rows[k] = run_variant(k, w)
            r = rows[k]
            print(f"{mk} {k:18s} trades {r['trades']} cagr {r['cagr_pct']:.2f} pf {r['profit_factor']:.2f} "
                  f"win {r['win_rate_pct']:.1f} mdd {r['max_drawdown_pct']:.1f} h1 {r['h1_excess_pp']:+.1f} "
                  f"h2 {r['h2_excess_pp']:+.1f} exits {r.get('exit_types')}", flush=True)
        ft = ctx["ft_share"].dropna()
        result[mk] = {"rows": rows, "ft_share_median": float(ft.median()) if len(ft) else None,
                      "ft_on_pct": float(ctx["ft_ok"].mean() * 100)}
        if mk == a.market and a.reps and not a.check_only:
            _W.clear()
            _W.update(w)
            jobs = [(mode, rep, keys) for mode in P.MODES for rep in range(a.reps)]
            with get_context("fork").Pool(a.jobs) as pool:
                runs = pool.map(_job, jobs)
            result[mk]["paired"] = paired(runs, keys)
            (out / "redesign_runs.json").write_text(json.dumps(runs, default=float))
        (out / "redesign_study.json").write_text(json.dumps(result, indent=1, default=float, ensure_ascii=False))
    print(json.dumps({mk: result[mk].get("paired") for mk in [a.market] if "paired" in result.get(mk, {})},
                     indent=1, default=float)[:6000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
