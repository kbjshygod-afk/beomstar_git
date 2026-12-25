"""One-call evaluation of a signal on a panel: look-ahead check, trades, portfolio, quick gates, trial log.

    from dtlab import lab
    from dtlab.sim import Exec
    L = lab.Lab(PANEL_DIR, log=TRIALS_JSONL, family="A")
    def sig(F):                                   # F: dtlab.feat.Feat; a pure function of F
        u = F.universe()
        return u & (F.ret(3) <= -0.10), -F.ret(3)          # mask [T, N], score [T, N] (higher first)
    res = L.run("dip3", sig, Exec("moo", target=0.04, stop=0.07, max_days=3), params={"drop": 0.10})
    print(lab.brief(res))

A signal function returns (mask, score) or (mask, score, extras) where extras may hold per-signal
arrays [T, N]: "off" (order price offset for 'loo' / 'limit' entries) and "target" (target fraction).
A signal whose score is NaN is never ordered. Signal and gate functions must compute everything
from their argument F: a function that reaches panel data any other way (a Lab, a Feat or a [T]-long
array in its closure, defaults or globals) is refused, because cutting the panel cannot test it.
`run` evaluates signal days in [start, end]; the last `tail` rows are left out so trades can finish.
Every call is appended to the trial log. Costs: sim.BASE plus the variants asked for (default C2, E0).
"""
from __future__ import annotations

import hashlib
import json
import time
import types
import zlib
from dataclasses import asdict
from pathlib import Path

import numpy as np

from . import feat, panel, port, sim

DEFAULT_START = "2015-07-01"
GATE_YEARS = (2016, 2017, 2018, 2019, 2020, 2021)
PHI = 0.25      # share of entry-day-only target fills assumed lost in gate T5 (pre-registration section 4)


def cluster_t(net, day, block=1):
    """Mean of `net` and its t-statistic with trades clustered by blocks of `block` consecutive rows
    of the entry day. Trades entered on neighbouring days share most of their holding period, so
    clustering by single days overstates t once positions are held for more than one row; blocks of
    four holding periods bring it back to about 1 under a zero-mean null (see `block_rows`)."""
    net = np.asarray(net, float)
    if net.size < 2:
        return (float(net.mean()) if net.size else float("nan")), 0.0
    u, inv = np.unique(np.asarray(day) // max(int(block), 1), return_inverse=True)
    s = np.bincount(inv, weights=net)
    c = np.bincount(inv).astype(float)
    mean = s.sum() / c.sum()
    G = len(u)
    if G < 2:
        return float(mean), 0.0
    var = ((s - mean * c) ** 2).sum() / c.sum() ** 2 * G / (G - 1)
    return float(mean), (float(mean / np.sqrt(var)) if var > 0 else 0.0)


def block_rows(max_days: int) -> int:
    """Cluster width in rows for trades held up to max_days rows."""
    return max(5, 4 * int(max_days))


def _reaches_panel(fn, T, depth=0, seen=None):
    """Names through which a function can reach panel data without using its argument."""
    seen = set() if seen is None else seen
    if not isinstance(fn, types.FunctionType) or id(fn) in seen or depth > 3:
        return []
    seen.add(id(fn))
    objs = [(f"closure {n}", c.cell_contents) for n, c in zip(fn.__code__.co_freevars, fn.__closure__ or ())
            if _has_value(c)]
    objs += [(f"default #{i}", v) for i, v in enumerate(fn.__defaults__ or ())]
    objs += [(f"global {n}", fn.__globals__[n]) for n in fn.__code__.co_names if n in fn.__globals__]
    bad = []
    for label, v in objs:
        if isinstance(v, (feat.Feat, Lab)):
            bad.append(f"{label}: a {type(v).__name__}")
        elif isinstance(v, np.ndarray) and v.ndim >= 1 and v.shape[0] == T:
            bad.append(f"{label}: an array with one entry per panel row")
        elif isinstance(v, dict) and "adjf" in v and "close" in v:
            bad.append(f"{label}: a panel")
        elif isinstance(v, types.FunctionType):
            bad += _reaches_panel(v, T, depth + 1, seen)
    return bad


def _const_key(c):
    return (c.co_code, tuple(_const_key(x) if isinstance(x, types.CodeType) else repr(x) for x in c.co_consts),
            c.co_names) if isinstance(c, types.CodeType) else repr(c)


def _value_key(v, depth):
    if isinstance(v, float):
        return "float"                                    # a threshold: its value cannot add a look-ahead
    if isinstance(v, (bool, int, str, type(None), sim.Exec)):
        return repr(v)                                    # an int can be a lag: its value is part of the key
    if isinstance(v, types.FunctionType):
        return _fn_key(v, depth + 1)
    if isinstance(v, dict):
        return repr(sorted((str(k), _value_key(x, depth)) for k, x in v.items()))
    if isinstance(v, (list, tuple)):
        return repr([_value_key(x, depth) for x in v])
    return repr(type(v))


def _fn_key(fn, depth=0):
    """Identity of a signal or gate function for the look-ahead check: its code, the functions it
    calls and every value it can see except floats. Two functions with the same key differ only in
    thresholds."""
    if not isinstance(fn, types.FunctionType) or depth > 3:
        return repr(type(fn))
    c = fn.__code__
    parts = [_const_key(c), c.co_freevars]
    parts += [_value_key(cell.cell_contents, depth) for cell in (fn.__closure__ or ()) if _has_value(cell)]
    parts += [_value_key(v, depth) for v in (fn.__defaults__ or ())]
    parts += [(n, _value_key(fn.__globals__[n], depth)) for n in c.co_names
              if n in fn.__globals__ and not isinstance(fn.__globals__[n], types.ModuleType)]
    return hashlib.sha1(repr(parts).encode()).hexdigest()


def _has_value(cell):
    try:
        cell.cell_contents
        return True
    except ValueError:
        return False


def trade_stats(dates, r: dict, sel=None) -> dict:
    """Statistics of the filled trades (or of the subset `sel`, a bool array over the signals)."""
    f = r["filled"] if sel is None else (r["filled"] & sel)
    net = r["net"][f]
    if net.size == 0:
        return {"n_signals": int(len(f)), "n": 0}
    et = r["entry_t"][f]
    blk = block_rows(r["exec"]["max_days"])
    mean, t = cluster_t(net, et, blk)
    _, t_day = cluster_t(net, et)
    rs = np.bincount(r["reason"][f], minlength=len(sim.REASONS))
    win = net > 0
    yrs = dates[et].astype("datetime64[Y]").astype(int) + 1970
    by_year = {int(y): [int((yrs == y).sum()), round(float(net[yrs == y].mean()) * 100, 3)] for y in np.unique(yrs)}
    u_, c_ = np.unique(r["sig_t"], return_counts=True)
    per_day = dict(zip(u_.tolist(), c_.tolist()))
    k_ = np.array([per_day[int(x)] for x in r["sig_t"][f]])
    crowd = {}
    for lo, hi in ((1, 3), (4, 10), (11, 30), (31, 10 ** 9)):
        mk = (k_ >= lo) & (k_ <= hi)
        if mk.any():
            crowd[f"{lo}-{hi if hi < 10 ** 9 else 'up'}"] = [int(mk.sum()), round(float(net[mk].mean()) * 100, 3)]
    return {
        "n_signals": int(len(f)), "n": int(net.size), "fill_rate": round(float(r["filled"].mean()), 4),
        "mean_net_pct": round(mean * 100, 4), "t_cluster": round(t, 2), "t_day": round(t_day, 2),
        "blocks": int(len(np.unique(et // blk))), "median_net_pct": round(float(np.median(net)) * 100, 3),
        "win_rate": round(float(win.mean()), 4), "target_rate": round(float((rs[sim.R_TARGET] + rs[sim.R_TARGET_GAP]) / net.size), 4),
        "avg_win_pct": round(float(net[win].mean()) * 100, 3) if win.any() else 0.0,
        "avg_loss_pct": round(float(net[~win].mean()) * 100, 3) if (~win).any() else 0.0,
        "worst_pct": round(float(net.min()) * 100, 2), "p01_pct": round(float(np.quantile(net, 0.01)) * 100, 2),
        "share_below_m10": round(float((net < -0.10).mean()), 4),
        "day1_target_rate": round(float(r["day1_target"][f].mean()), 4),
        "day1_share_of_gains": round(float(r["gross"][f][r["day1_target"][f]].sum() / max(r["gross"][f][r["gross"][f] > 0].sum(), 1e-12)), 4),
        "avg_days": round(float(r["days"][f].mean()), 2), "entry_days": int(len(np.unique(et))),
        "unfinished": int(rs[sim.R_OPEN_END]), "reopen_exits": int(r["reopen_exit"][f].sum()),
        "reasons": {sim.REASONS[i]: int(rs[i]) for i in range(len(sim.REASONS)) if rs[i]},
        "by_signals_per_day": crowd, "by_year": by_year,
        "years_positive": int(sum(1 for v in by_year.values() if v[1] > 0)), "years": len(by_year),
    }


class Lab:
    def __init__(self, panel_dir, log=None, family="", start=DEFAULT_START, end=None, tail=15, account=1.0e8):
        self.P = panel.load(panel_dir)
        self.F = feat.Feat(self.P)
        self.dates = self.F.dates
        self.T = self.F.T
        self.start_t = int(np.searchsorted(self.dates, np.datetime64(start)))
        last = self.T - 1 - tail
        self.end_t = last if end is None else min(last, int(np.searchsorted(self.dates, np.datetime64(end), side="right")) - 1)
        self.tail = tail
        self._checked: dict = {}                          # (signal key, gate key) -> result of the look-ahead check
        self.log = Path(log) if log else None
        self.family = family
        self.account = account

    # ---- look-ahead check --------------------------------------------------------------------
    def check_lookahead(self, sig, gate=None, n_cuts=6, back=2, seed=0, lookback=420) -> dict:
        """Rebuild the signal (and the gate) on panels cut at `n_cuts` days and compare the last
        back+1 rows of every cut with the full run: mask exactly, score and extras to 1e-4. Cut days
        are drawn from the days that HAVE signals, in proportion to their number, plus the densest
        day and a few plain days, so the comparison is not empty for a sparse signal. A function
        that reads later rows fails here unless the peek changes too few days to be drawn: use 40
        or more cuts for a short-listed candidate and every signal day (n_cuts=None) for a finalist.
        lookback: rows of history kept before each cut day (None = all). A signal that needs more
        history than that (a window longer than about 400 rows, or a level accumulated from the first
        row) differs for that reason alone: check it with lookback=None.
        Returns {"ok", "cuts", "signals_compared", "problems"}."""
        for fn, what in ((sig, "signal"), (gate, "gate")):
            bad = _reaches_panel(fn, self.T) if fn is not None else []
            if bad:
                raise ValueError(f"the {what} function reaches panel data outside its argument ({'; '.join(bad[:3])}); "
                                 "compute everything from F")
        full = sig(self.F)
        fm = np.asarray(full[0], bool)
        fg = np.asarray(gate(self.F), bool) if gate is not None else None
        rows = np.arange(self.start_t, self.end_t + 1)
        cnt = fm[rows].sum(axis=1).astype(float)
        rng = np.random.default_rng(seed)
        sig_days = rows[cnt > 0]
        if n_cuts is None:
            pick = set(sig_days.tolist())
        else:
            pick = set()
            if sig_days.size:
                k = min(int(n_cuts), sig_days.size)
                pick |= set(rng.choice(rows, k, replace=False, p=cnt / cnt.sum()).tolist())
                pick.add(int(rows[np.argmax(cnt)]))
            pick |= set(rng.choice(rows, min(rows.size, max(2, int(n_cuts) // 8)), replace=False).tolist())
        compared, problems = 0, []
        for t in sorted(pick):
            Ft = feat.Feat(panel.truncate(self.P, t, lookback))
            cut = sig(Ft)
            lo = max(self.start_t, t - back)
            o = t + 1 - Ft.T                              # row of the full panel at row 0 of the cut one
            cs_ = slice(lo - o, t + 1 - o)
            a, b = np.asarray(cut[0], bool)[cs_], fm[lo:t + 1]
            if not np.array_equal(a, b):
                dt, dn = np.nonzero(a != b)
                problems.append({"cut": str(self.dates[t]), "what": "mask", "cells": int(dt.size),
                                 "first": [str(self.dates[lo + dt[0]]), str(self.P["codes"][dn[0]])]})
                continue
            compared += int(b.sum())
            pairs = [("score", cut[1], full[1])] + [(k, cut[2][k], full[2][k]) for k in (cut[2] if len(cut) > 2 else {})]
            for what, x, y in pairs:
                xa, ya = np.asarray(x, float)[cs_][b], np.asarray(y, float)[lo:t + 1][b]
                if xa.size and not np.allclose(xa, ya, rtol=1e-4, atol=1e-6, equal_nan=True):
                    problems.append({"cut": str(self.dates[t]), "what": what, "cells": int(xa.size)})
            if gate is not None and not np.array_equal(np.asarray(gate(Ft), bool)[cs_], fg[lo:t + 1]):
                problems.append({"cut": str(self.dates[t]), "what": "gate", "cells": 1})
        return {"ok": not problems, "cuts": len(pick), "signals_compared": compared, "problems": problems[:5]}

    # ---- pieces ------------------------------------------------------------------------------
    def signals(self, sig, F=None):
        """Signal cells (ti, ni), their scores and extras; F: features to build them on (default: the lab's)."""
        out = sig(self.F if F is None else F)
        m = np.array(out[0], bool)
        m[: self.start_t] = False
        m[self.end_t + 1:] = False
        ti, ni = np.nonzero(m)
        extras = {k: np.asarray(v, np.float64)[ti, ni] for k, v in (out[2] if len(out) > 2 else {}).items()}
        return ti, ni, np.asarray(out[1], np.float64)[ti, ni], extras

    def impact(self, ti, ni, order_krw):
        """Impact term of the auction slippage: 20-day volatility * sqrt(order size / median traded value)."""
        v = np.asarray(self.F.vol(20)[ti, ni], np.float64)
        adv = np.asarray(self.F.tvmed(20)[ti, ni], np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            return v * np.sqrt(order_krw / adv)

    def simulate(self, ti, ni, ex, costs, extras, order_krw):
        return sim.simulate(self.P, ti, ni, ex, costs, off=extras.get("off"), target=extras.get("target"),
                            impact=self.impact(ti, ni, order_krw))

    def bench_ret(self, bench=0):
        return self.F.index_ret(bench)

    # ---- evaluation --------------------------------------------------------------------------
    def run(self, name, sig, ex: sim.Exec, params=None, slots=10, weight=None, max_new=None, gate=None, bench=0,
            variants=("C2", "E0"), check=True, portfolio=True, keep=False, note="", start_shift=0, skip_codes=None,
            log=True, account=None, check_lookback=420) -> dict:
        """gate: optional function F -> bool vector [T] (True = orders allowed); day d's orders see the
        gate value of their signal day. bench: 0 = 50/50 KOSPI-KOSDAQ blend, 1 = KOSPI, 2 = KOSDAQ.
        check: True = look-ahead check on 6 cut days, an int = that many cut days, False = skipped
        (the trial log records which). A check is reused only for a function whose code, called
        functions and non-float values are all identical to one checked before with the same gate,
        i.e. when nothing but thresholds changed. check_lookback: see check_lookahead."""
        t0 = time.time()
        if self.tail < ex.max_days + 5:
            raise ValueError(f"tail={self.tail} rows cannot finish trades of max_days={ex.max_days}: build the Lab with tail >= {ex.max_days + 5}")
        la = None
        if check:                                         # True: 6 cut days; an int: that many; False: skipped
            n_cuts = 6 if check is True else int(check)
            key = (_fn_key(sig), _fn_key(gate) if gate is not None else None, n_cuts, check_lookback)
            if key in self._checked:                      # the same code, only thresholds differ: checked before
                la = dict(self._checked[key], reused=True)
            else:
                la = self.check_lookahead(sig, gate, n_cuts=n_cuts, seed=zlib.crc32(name.encode()), lookback=check_lookback)
                if not la["ok"]:
                    raise ValueError(f"look-ahead check FAILED for {name}: the signal of a day changes when later rows are removed "
                                     f"(if it needs more than {check_lookback} rows of history, pass check_lookback=None): {la['problems']}")
                la = {"cuts": la["cuts"], "signals_compared": la["signals_compared"]}
                self._checked[key] = la
        account = account or self.account
        w = weight if weight is not None else 1.0 / slots
        ti, ni, sc, extras = self.signals(sig)
        g = None
        if gate is not None:
            gv = np.asarray(gate(self.F), bool)
            g = gv.copy() if ex.entry == "moc" else np.concatenate([[False], gv[:-1]])
        s0 = self.start_t + start_shift
        pkw = dict(slots=slots, start_t=s0, end_t=self.T - 1, tvmed=self.F.tvmed(20), weight=w, max_new=max_new,
                   gate=g, initial=account, skip_codes=skip_codes)
        spec = {"name": name, "family": self.family, "params": params or {}, "exec": asdict(ex), "slots": slots, "weight": w,
                "max_new": max_new, "gated": gate is not None, "bench": bench}
        out = dict(spec, id=hashlib.sha1(json.dumps(spec, sort_keys=True, default=str).encode()).hexdigest()[:10],
                   period=[str(self.dates[s0]), str(self.dates[self.end_t])], note=note, lookahead=la)
        r = self.simulate(ti, ni, ex, sim.BASE, extras, account * w)
        out["trades"] = trade_stats(self.dates, r)
        res = {"BASE": r}
        if portfolio and r["filled"].any():
            b = self.bench_ret(bench)
            pf = port.run(self.P, r, sc, **pkw)
            m = port.metrics(self.dates, pf["equity"], s0, self.T - 1, b, pf["invested"], initial=account)
            out["portfolio"] = {k: round(v, 4) for k, v in m.items()}
            out["taken"] = trade_stats(self.dates, r, pf["taken"])
            eq = pf["equity"]
            yrs = self.dates.astype("datetime64[Y]").astype(int) + 1970
            by = {}
            for y in np.unique(yrs[s0:]):
                ix = np.nonzero(yrs == y)[0]
                ix = ix[ix >= s0]
                base = eq[ix[0] - 1] if ix[0] > s0 else pf["initial"]
                by[int(y)] = round(float(eq[ix[-1]] / base - 1), 4)
            out["portfolio"]["by_year"] = by
            pt = port.pnl_tables(self.dates, r, pf)
            tot = pt["total"]
            top = lambda d: sum(sorted(d.values(), reverse=True)[:5])
            out["concentration"] = {
                "profit_krw": round(tot), "ex_top5_codes_krw": round(tot - top(pt["by_code"])),
                "ex_top5_days_krw": round(tot - top(pt["by_day"])),
                "max_month_share": round(max(pt["by_month"].values()) / tot, 4) if tot > 0 and pt["by_month"] else None,
                "max_code_share": round(max(pt["by_code"].values()) / tot, 4) if tot > 0 and pt["by_code"] else None,
                "top5_codes": [str(self.P["codes"][c]) for c in sorted(pt["by_code"], key=pt["by_code"].get, reverse=True)[:5]],
            }
            out["variants"] = {}
            for v in variants:
                rv = self.simulate(ti, ni, ex, sim.VARIANTS[v], extras, account * w)
                pv = port.run(self.P, rv, sc, **pkw)
                mv = port.metrics(self.dates, pv["equity"], s0, self.T - 1, initial=account)
                tv = trade_stats(self.dates, rv, pv["taken"])
                out["variants"][v] = {"n": tv.get("n", 0), "mean_net_pct": tv.get("mean_net_pct"), "t_cluster": tv.get("t_cluster"),
                                      "total": round(mv["total"], 4), "cagr": round(mv["cagr"], 4), "mdd": round(mv["mdd"], 4)}
                res[v] = rv
            out["gates"] = quick_gates(out)
            if keep:
                out["_pf"] = pf
        out["seconds"] = round(time.time() - t0, 2)
        if self.log and log:
            self.log.parent.mkdir(parents=True, exist_ok=True)
            with self.log.open("a") as fh:
                fh.write(json.dumps({k: v for k, v in out.items() if not k.startswith("_")}, ensure_ascii=False, default=str) + "\n")
        if keep:
            out["_trades"], out["_score"], out["_res"] = r, sc, res
        return out


def quick_gates(out: dict) -> dict:
    """The train-gate criteria that one run can answer (T1-T9 of the pre-registration). True = met."""
    tk, pf, var, con = out.get("taken", {}), out.get("portfolio", {}), out.get("variants", {}), out.get("concentration", {})
    if not tk.get("n"):
        return {"all": False}
    by_t, by_nav = tk.get("by_year", {}), pf.get("by_year", {})
    yrs = [y for y in GATE_YEARS if y in by_nav]
    g = {
        "T1": tk["n"] >= 400 and tk["entry_days"] >= 200 and all(by_t.get(y, [0])[0] >= 30 for y in GATE_YEARS),
        "T2": tk["mean_net_pct"] >= 0.30,
        "T3": tk["t_cluster"] >= 3.0,
        "T4": "C2" in var and (var["C2"]["mean_net_pct"] or -1) > 0 and var["C2"]["total"] > 0,
        "T5": "E0" in var and (1 - PHI) * tk["mean_net_pct"] + PHI * (var["E0"]["mean_net_pct"] or -9) > 0,
        "T6": len(yrs) == len(GATE_YEARS) and sum(by_nav[y] > 0 for y in yrs) >= 5 and min(by_nav[y] for y in yrs) > -0.10,
        "T7": pf["mdd"] >= -0.20,
        "T8": pf["total"] > pf.get("bench_total", 0) and pf.get("xB", 0) >= 0,
        "T9": con.get("ex_top5_codes_krw", -1) > 0 and con.get("ex_top5_days_krw", -1) > 0
              and (con.get("max_month_share") is not None and con["max_month_share"] <= 0.25),
    }
    g["all"] = all(g.values())
    g["n_met"] = int(sum(v for k, v in g.items() if k.startswith("T")))
    return g


def brief(res: dict) -> str:
    t, tk, p, v, g = res["trades"], res.get("taken", {}), res.get("portfolio", {}), res.get("variants", {}), res.get("gates", {})
    if not t.get("n"):
        return f"{res['name']}: no trades"
    failed = ",".join(k for k, ok in g.items() if k.startswith("T") and not ok)
    return (f"{res['name']}: all-signals n={t['n']} mean={t['mean_net_pct']}% t={t['t_cluster']} | taken n={tk.get('n')} "
            f"mean={tk.get('mean_net_pct')}% t={tk.get('t_cluster')} win={tk.get('win_rate')} tgt={tk.get('target_rate')} "
            f"days={tk.get('avg_days')} worst={tk.get('worst_pct')}% | cagr={p.get('cagr')} mdd={p.get('mdd')} sharpe={p.get('sharpe')} "
            f"expo={p.get('exposure')} bench={p.get('bench_cagr')} xB={p.get('xB')} | C2 cagr={v.get('C2', {}).get('cagr')} "
            f"E0 mean={v.get('E0', {}).get('mean_net_pct')}% | gates {g.get('n_met')}/9" + (f" fail[{failed}]" if failed else " ALL"))
