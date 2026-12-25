"""One-call evaluation of a signal on a panel: look-ahead check, trades, portfolio, quick gates, trial log.

    from dtlab import lab
    from dtlab.sim import Exec
    L = lab.Lab(PANEL_DIR, log=TRIALS_JSONL, family="A")
    def make(p):
        def sig(F):                               # F: dtlab.feat.Feat; a pure function of F
            return F.ret(p["n"]) <= p["drop"], -F.ret(p["n"])      # mask [T, N], score [T, N] (higher first)
        return dict(sig=sig, ex=Exec("moo", target=p["target"], max_days=p["max_days"]), slots=p["slots"])
    p = {"n": 3, "drop": -0.10, "target": 0.04, "max_days": 3, "slots": 10}
    res = L.run("dip3", params=p, **make(p))
    print(lab.brief(res))

A signal function returns (mask, score) or (mask, score, extras) where extras may hold per-signal
arrays [T, N]: "off" (order price offset for 'loo' / 'limit' entries) and "target" (target fraction;
not allowed for a candidate). A signal whose score is NaN is never ordered. The lab keeps only the
signals inside the protocol floor universe (pre-registration section 3). Signal and gate functions
must compute everything from their argument F: the look-ahead check re-runs them on panels cut at
earlier days with the code columns shuffled, so a function that reads later rows, or that reaches
panel data any other way (a global, a closure, a file), gives a different answer and is refused.
`run` evaluates signal days from `start` to `tail` rows before the panel's last row (the last rows
only finish trades). `end` cuts the panel itself: nothing after that date is loaded.
Every call is appended to the trial log. Costs: sim.BASE plus the variants asked for (default C2, E0).
Numbers in the returned dictionaries are not rounded: the gates compare exact values.
"""
from __future__ import annotations

import functools
import hashlib
import json
import time
import types
import zlib
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import feat, panel, port, sim

DEFAULT_START = "2015-07-01"
GATE_YEARS = (2016, 2017, 2018, 2019, 2020, 2021)
PHI = 0.50      # share of the entry-day target fills that BASE counts and E0 does not, assumed lost in gates T5 / V3 / H4
K0 = 1.0e8      # the account of every gate run (KRW)
TRAIN_END = "2021-12-30"   # a panel with later rows opens only through dtlab.sealed (allow_sealed)
TAIL = 15       # rows at the end of every panel that carry no signals
T3_MIN = 3.5    # block-clustered t of the train gate (the protocol's level for more than 100 logged trials)
MAX_PARAMS = 8
SINGLE_MARKET = 0.90                                  # share of the taken trades in one market that makes a candidate single-market
BOUNDS = {"slots": (5, 20), "weight_max": 0.20, "max_days_max": 10, "target": (0.03, 0.05)}
ALLOWED_LITERALS = (0, 1, -1)
_OWN_MODULES = ("dtlab", "numpy", "pandas", "scipy", "builtins", "math", "functools", "itertools", "operator")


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


def block_mean_t(net, day, block=1):
    """t-statistic of the block MEANS, every block with at least one trade counting once. When a few
    blocks hold most of the trades (a rule that fires on panic days) the trade-weighted statistic of
    cluster_t rejects a zero mean too often; this one does not depend on the block sizes. The gates
    use the smaller of the two. Returns (mean of the block means, t, number of blocks)."""
    net = np.asarray(net, float)
    if net.size < 2:
        return (float(net.mean()) if net.size else float("nan")), 0.0, int(net.size)
    u, inv = np.unique(np.asarray(day) // max(int(block), 1), return_inverse=True)
    m = np.bincount(inv, weights=net) / np.bincount(inv)
    G = len(u)
    sd = m.std(ddof=1) if G > 1 else 0.0
    return float(m.mean()), (float(m.mean() / (sd / np.sqrt(G))) if sd > 0 else 0.0), int(G)


def _has_value(cell):
    try:
        cell.cell_contents
        return True
    except ValueError:
        return False


def _is_number(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, (bool, np.bool_))


def _code_names(code):
    names = set(code.co_names)
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            names |= _code_names(c)
    return names


def _code_numbers(code):
    out = []
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            out += _code_numbers(c)
        elif _is_number(c):
            out.append(c)
        elif isinstance(c, (tuple, frozenset)):
            out += [x for x in c if _is_number(x)]
    return out


def _stable(v):
    """A text of v that does not change between processes (numbers, strings and containers of them)."""
    if v is None or isinstance(v, (bool, int, float, str, np.integer, np.floating)):
        return repr(v if not isinstance(v, (np.integer, np.floating)) else v.item())
    if isinstance(v, (tuple, list)):
        return "[" + ",".join(_stable(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ",".join(f"{_stable(k)}:{_stable(x)}" for k, x in sorted(v.items(), key=lambda kv: str(kv[0]))) + "}"
    return type(v).__name__


def code_hash(*fns) -> str:
    """Identity of the code of signal / gate functions: byte code, constants and names of the functions,
    of the functions they close over or call by a global name, and the numbers they hold. Two runs
    with the same hash ran the same rule text with the same numbers."""
    h, seen = hashlib.sha256(), set()

    def walk(f, depth=0):
        if f is None or depth > 6 or id(f) in seen:
            return
        seen.add(id(f))
        if isinstance(f, functools.partial):
            h.update(_stable([list(f.args), f.keywords]).encode())
            return walk(f.func, depth + 1)
        f = getattr(f, "__func__", f)
        code = getattr(f, "__code__", None)
        if code is None:
            call = getattr(type(f), "__call__", None)
            if getattr(call, "__code__", None) is not None:
                h.update(_stable({k: v for k, v in getattr(f, "__dict__", {}).items()}).encode())
                walk(call, depth + 1)
            return
        stack = [code]
        while stack:
            c = stack.pop()
            h.update(c.co_code + repr(c.co_names).encode())
            for k in c.co_consts:
                stack.append(k) if hasattr(k, "co_code") else h.update(_stable(k).encode())
        h.update(_stable([f.__defaults__, f.__kwdefaults__]).encode())
        for cell in (f.__closure__ or ()):
            if _has_value(cell):
                v = cell.cell_contents
                walk(v, depth + 1) if callable(v) and not isinstance(v, type) else h.update(_stable(v).encode())
        for name in _code_names(code):
            g = getattr(f, "__globals__", {}).get(name)
            if callable(g) and not isinstance(g, type) and (getattr(g, "__module__", "") or "").split(".")[0] not in _OWN_MODULES:
                walk(g, depth + 1)

    for f in fns:
        walk(f)
    return h.hexdigest()[:16]


def inspect_function(fn, T, N):
    """What a signal or gate function carries besides its argument. Returns (outside, literals, values):
    `outside` = panel-like data it can reach (a Feat, a Lab, a panel, an array with T or N entries
    along an axis, a pandas object), through closures, defaults, globals, attributes, containers,
    functools.partial and bound methods; `literals` = the numbers written in its code and in the
    plain functions it uses; `values` = the numbers it holds in closures, defaults and globals.
    The scan is a first filter only: what it cannot see (a file read inside the function, a class
    attribute) is caught by the shuffled cut test of check_lookahead."""
    outside, literals, values, seen = [], [], [], set()

    def data(label, v, depth):
        if depth > 8 or isinstance(v, (str, bytes, bool, type(None), types.ModuleType, type, sim.Exec)):
            return
        if _is_number(v):
            values.append(float(v))
            return
        if isinstance(v, types.FunctionType):
            func(v, depth + 1)
            return
        if id(v) in seen:
            return
        seen.add(id(v))
        if isinstance(v, (feat.Feat, Lab)):
            outside.append(f"{label}: a {type(v).__name__}")
        elif isinstance(v, np.ndarray):
            if v.ndim >= 1 and v.size >= min(T, N) and (T in v.shape or N in v.shape):
                outside.append(f"{label}: an array with one entry per panel row or code")
        elif isinstance(v, (pd.DataFrame, pd.Series, pd.Index)):
            outside.append(f"{label}: a pandas object")
        elif isinstance(v, dict):
            if "adjf" in v and "close" in v:
                outside.append(f"{label}: a panel")
            else:
                for k, x in v.items():
                    data(f"{label}[{k!r}]", x, depth + 1)
        elif isinstance(v, (list, tuple, set, frozenset)):
            for i, x in enumerate(v):
                data(f"{label}[{i}]", x, depth + 1)
        elif isinstance(v, functools.partial):
            func(v.func, depth + 1)
            data(label + " (partial arguments)", list(v.args) + list((v.keywords or {}).values()), depth + 1)
        elif isinstance(v, types.MethodType):
            func(v.__func__, depth + 1)
            data(label + ".__self__", v.__self__, depth + 1)
        elif hasattr(v, "__dict__"):
            if callable(v):
                func(getattr(type(v), "__call__", None), depth + 1)
            for k, x in vars(v).items():
                data(f"{label}.{k}", x, depth + 1)

    def func(f, depth):
        if not isinstance(f, types.FunctionType) or id(f) in seen or (f.__module__ or "").split(".")[0] in _OWN_MODULES:
            return
        seen.add(id(f))
        literals.extend(_code_numbers(f.__code__))
        for name, cell in zip(f.__code__.co_freevars, f.__closure__ or ()):
            if _has_value(cell):
                data(f"closure {name}", cell.cell_contents, depth)
        for i, v in enumerate(f.__defaults__ or ()):
            data(f"default #{i}", v, depth)
        for k, v in (f.__kwdefaults__ or {}).items():
            data(f"default {k}", v, depth)
        names = _code_names(f.__code__)
        for name in sorted(names):
            if name not in f.__globals__:
                continue
            g = f.__globals__[name]
            if isinstance(g, types.ModuleType):
                if (g.__name__ or "").split(".")[0] in _OWN_MODULES:
                    continue
                for attr in sorted(names):
                    if hasattr(g, attr):
                        data(f"{g.__name__}.{attr}", getattr(g, attr), depth + 1)
            else:
                data(f"global {name}", g, depth)

    data("the function", fn, 0)
    return outside, literals, values


def spec_check(fns, params, ex, slots, weight, max_new, extras_keys, T, N) -> dict:
    """Train gate T11 as far as one run can tell: every number of the rule is an entry of `params`
    (at most 8), the code of the signal and gate functions holds no other number than 0, 1 and -1,
    and the declared bounds hold (5..20 slots, at most 20% of equity per order, at most 10 rows,
    one fixed target between 3% and 5%)."""
    listed = [float(v) for v in (params or {}).values() if _is_number(v)]
    known = lambda x: any(abs(float(x) - v) <= 1e-12 * max(1.0, abs(v)) for v in listed)
    literals, held = [], []
    for fn in fns:
        if fn is not None:
            _, lit, val = inspect_function(fn, T, N)
            literals += [x for x in lit if x not in ALLOWED_LITERALS]
            held += val
    used = [("target", ex.target), ("max_days", ex.max_days), ("slots", slots)]
    used += [("stop", ex.stop)] if ex.stop is not None else []
    used += [("off", ex.off)] if ex.entry in ("loo", "limit") and "off" not in extras_keys else []
    used += [("weight", weight)] if weight is not None else []
    used += [("max_new", max_new)] if max_new is not None else []
    unlisted = sorted({k for k, v in used if not known(v)}) + sorted({f"value {v:g}" for v in held if not known(v)})
    w = weight if weight is not None else 1.0 / slots
    bounds = []
    if not (BOUNDS["slots"][0] <= slots <= BOUNDS["slots"][1]):
        bounds.append(f"slots {slots}")
    if w > BOUNDS["weight_max"] + 1e-12:
        bounds.append(f"weight {w:g}")
    if ex.max_days > BOUNDS["max_days_max"]:
        bounds.append(f"max_days {ex.max_days}")
    if not (BOUNDS["target"][0] - 1e-12 <= ex.target <= BOUNDS["target"][1] + 1e-12):
        bounds.append(f"target {ex.target:g}")
    if "target" in extras_keys:
        bounds.append("per-signal target")
    return {"n_params": len(listed), "literals": sorted(set(float(x) for x in literals)), "unlisted": unlisted, "bounds": bounds,
            "ok": bool(len(listed) <= MAX_PARAMS and not literals and not unlisted and not bounds)}


def trade_stats(dates, r: dict, sel=None) -> dict:
    """Statistics of the filled trades (or of the subset `sel`, a bool array over the signals). Percent
    fields are in percent; nothing is rounded."""
    f = r["filled"] if sel is None else (r["filled"] & sel)
    net = r["net"][f]
    if net.size == 0:
        return {"n_signals": int(len(f)), "n": 0}
    et = r["entry_t"][f]
    blk = block_rows(r["exec"]["max_days"])
    mean, t = cluster_t(net, et, blk)
    _, t_day = cluster_t(net, et)
    bm_mean, bm_t, n_blocks = block_mean_t(net, et, blk)
    rs = np.bincount(r["reason"][f], minlength=len(sim.REASONS))
    win = net > 0
    yrs = dates[et].astype("datetime64[Y]").astype(int) + 1970
    by_year = {int(y): [int((yrs == y).sum()), float(net[yrs == y].mean()) * 100] for y in np.unique(yrs)}
    u_, c_ = np.unique(r["sig_t"], return_counts=True)
    per_day = dict(zip(u_.tolist(), c_.tolist()))
    k_ = np.array([per_day[int(x)] for x in r["sig_t"][f]])
    crowd = {}
    for lo, hi in ((1, 3), (4, 10), (11, 30), (31, 10 ** 9)):
        mk = (k_ >= lo) & (k_ <= hi)
        if mk.any():
            crowd[f"{lo}-{hi if hi < 10 ** 9 else 'up'}"] = [int(mk.sum()), float(net[mk].mean()) * 100]
    gains = r["gross"][f][r["gross"][f] > 0].sum()
    return {
        "n_signals": int(len(f)), "n": int(net.size), "fill_rate": float(r["filled"].mean()),
        "mean_net_pct": mean * 100, "t_cluster": t, "t_day": t_day,
        "block_mean_pct": bm_mean * 100, "t_block_mean": bm_t, "t_gate": min(t, bm_t),
        "blocks": n_blocks, "median_net_pct": float(np.median(net)) * 100,
        "sd_net_pct": float(net.std()) * 100,
        "win_rate": float(win.mean()), "target_rate": float((rs[sim.R_TARGET] + rs[sim.R_TARGET_GAP]) / net.size),
        "avg_win_pct": float(net[win].mean()) * 100 if win.any() else 0.0,
        "avg_loss_pct": float(net[~win].mean()) * 100 if (~win).any() else 0.0,
        "worst_pct": float(net.min()) * 100, "p01_pct": float(np.quantile(net, 0.01)) * 100,
        "share_below_m10": float((net < -0.10).mean()),
        "day1_target_rate": float(r["day1_target"][f].mean()),
        "day1_share_of_gains": float(r["gross"][f][r["day1_target"][f]].sum() / max(gains, 1e-12)),
        "avg_days": float(r["days"][f].mean()), "entry_days": int(len(np.unique(et))),
        "unfinished": int(rs[sim.R_OPEN_END]), "reopen_exits": int(r["reopen_exit"][f].sum()),
        "reasons": {sim.REASONS[i]: int(rs[i]) for i in range(len(sim.REASONS)) if rs[i]},
        "by_signals_per_day": crowd, "by_year": by_year,
        "years_positive": int(sum(1 for v in by_year.values() if v[1] > 0)), "years": len(by_year),
    }


class Lab:
    def __init__(self, panel_dir, log=None, family="", start=DEFAULT_START, end=None, tail=TAIL, account=K0, floor=True,
                 scratch=False, allow_sealed=False):
        """log: the trial log (JSON lines); every run of the lab is appended to it. A lab without a log
        needs scratch=True (tests and diagnostics): the gate tools refuse a scratch lab.
        end: last date of the period (None = the panel's last row). The panel is CUT there before
        anything is computed, so no later row can reach a signal, a fill or a statistic. Signal days
        run from `start` to `tail` rows before the cut; the portfolio and the benchmark are measured
        from `start` to the cut. floor=False switches the floor universe off (scratch labs only).
        A panel that still holds rows after TRAIN_END once it is cut opens only with allow_sealed=True,
        which dtlab.sealed alone passes."""
        if log is None and not scratch:
            raise ValueError("a Lab needs a trial log (log=PATH); pass scratch=True for tests and diagnostics")
        if not floor and not scratch:
            raise ValueError("the floor universe can be switched off in a scratch lab only")
        P = panel.load(panel_dir)
        if end is not None:
            t_end = int(np.searchsorted(np.asarray(P["dates"]), np.datetime64(end), side="right")) - 1
            if t_end < 0:
                raise ValueError(f"no panel row on or before {end}")
            if t_end < len(P["dates"]) - 1:
                P = panel.truncate(P, t_end)
        if np.asarray(P["dates"])[-1] > np.datetime64(TRAIN_END) and not allow_sealed:
            raise ValueError(f"this panel holds rows after {TRAIN_END}: sealed data opens only through dtlab.sealed")
        self.P = P
        self.F = feat.Feat(self.P)
        self.dates = self.F.dates
        self.T = self.F.T
        self.start_t = int(np.searchsorted(self.dates, np.datetime64(start)))
        self.end_t = self.T - 1 - tail
        self.tail = tail
        self.floor = bool(floor)
        self.scratch = bool(scratch)
        self.outside_floor = 0                            # signals dropped by the floor universe in the last signals() call
        self.log = Path(log) if log else None
        self.family = family
        self.account = account
        self.panel_dir = Path(panel_dir)
        self._panel_hash = None

    def panel_hash(self) -> str:
        if self._panel_hash is None:
            self._panel_hash = panel.fingerprint(self.panel_dir)
        return self._panel_hash

    # ---- look-ahead check --------------------------------------------------------------------
    def check_lookahead(self, sig, gate=None, n_cuts=40, back=2, seed=0, lookback=420, shuffle=True) -> dict:
        """Rebuild the signal (and the gate) on panels cut at `n_cuts` days and compare the last
        back+1 rows of every cut with the full run: the mask exactly, the score and the extras to
        1e-4, and the ORDER of each day's signals by score exactly (the portfolio uses the score
        only to rank a day's signals, so a term too small for the value comparison could otherwise
        still decide the ranking of equal scores).
        shuffle: the code columns of every cut panel are put in a random order first (the code
        labels stay where they were). A function of its argument alone returns the same answer in
        the new order; one that reads later rows, or panel data from anywhere else (a global, a
        closure, a file, a table keyed by code or by column), does not. A rule that breaks exact
        ties by column order fails too and must be given a strict score.
        Cut days: half are drawn from the days that HAVE signals in the full run (in proportion to
        their number, plus the densest day), half from the days that have none - a look-ahead that
        removes every signal of a day shows only on a day without signals. n_cuts=None cuts at
        EVERY day of the period (the check of a nomination). A peek that changes few days can be
        missed by a sample; no sample is a proof.
        lookback: rows of history kept before each cut day (None = all). A signal that needs more
        history than that (a window longer than about 400 rows, or a level accumulated from the first
        row) differs for that reason alone: check it with lookback=None.
        Returns {"ok", "cuts", "signal_days_cut", "quiet_days_cut", "signals_compared", "problems"}."""
        N = self.F.N
        for fn, what in ((sig, "signal"), (gate, "gate")):
            bad = inspect_function(fn, self.T, N)[0] if fn is not None else []
            if bad:
                raise ValueError(f"the {what} function reaches panel data outside its argument ({'; '.join(bad[:3])}); "
                                 "compute everything from F")
        full = sig(self.F)
        fm = np.asarray(full[0], bool)
        fg = np.asarray(gate(self.F), bool) if gate is not None else None
        rows = np.arange(self.start_t, self.end_t + 1)
        cnt = fm[rows].sum(axis=1).astype(float)
        rng = np.random.default_rng(seed)
        sig_days, quiet = rows[cnt > 0], rows[cnt == 0]
        if n_cuts is None:
            pick = set(rows.tolist())
        else:
            k = max(int(n_cuts), 2)
            kq = min(quiet.size, k // 2)
            ks = min(sig_days.size, k - kq)
            kq = min(quiet.size, k - ks)
            pick = set(rng.choice(quiet, kq, replace=False).tolist()) if kq else set()
            if ks:
                w = cnt[cnt > 0]
                pick |= set(rng.choice(sig_days, ks, replace=False, p=w / w.sum()).tolist())
                pick.add(int(rows[np.argmax(cnt)]))
        def cut_at(t, keep, perm):
            """Problems and number of signals compared for the panel cut at day t with `keep` rows of history."""
            Pt = panel.truncate(self.P, t, keep)
            back_ = lambda x: np.asarray(x)                # output of the cut run, in the full panel's column order
            if perm is not None:
                inv = np.argsort(perm)
                Pt = {k: (np.ascontiguousarray(np.asarray(v)[:, perm]) if getattr(v, "ndim", 0) == 2 else v) for k, v in Pt.items()}
                back_ = lambda x, inv=inv: np.asarray(x)[:, inv]
            Ft = feat.Feat(Pt)
            cut = sig(Ft)
            lo = max(self.start_t, t - back)
            o = t + 1 - Ft.T                              # row of the full panel at row 0 of the cut one
            cs_ = slice(lo - o, t + 1 - o)
            a, b = back_(np.asarray(cut[0], bool))[cs_], fm[lo:t + 1]
            if not np.array_equal(a, b):
                dt, dn = np.nonzero(a != b)
                return [{"cut": str(self.dates[t]), "what": "mask", "cells": int(dt.size),
                         "first": [str(self.dates[lo + dt[0]]), str(self.P["codes"][dn[0]])]}], 0
            probs = []
            pairs = [("score", cut[1], full[1])] + [(k, cut[2][k], full[2][k]) for k in (cut[2] if len(cut) > 2 else {})]
            for what, x, y in pairs:
                xr, yr = back_(np.asarray(x, float))[cs_], np.asarray(y, float)[lo:t + 1]
                if b.any() and not np.allclose(xr[b], yr[b], rtol=1e-4, atol=1e-6, equal_nan=True):
                    probs.append({"cut": str(self.dates[t]), "what": what, "cells": int(b.sum())})
                elif what == "score":
                    for i in range(b.shape[0]):               # the order the portfolio would walk the day's signals in
                        c = np.nonzero(b[i])[0]
                        if c.size > 1 and not np.array_equal(np.lexsort((c, -xr[i, c])), np.lexsort((c, -yr[i, c]))):
                            probs.append({"cut": str(self.dates[t]), "what": "rank", "cells": int(c.size), "first": [str(self.dates[lo + i])]})
                            break
            if gate is not None and not np.array_equal(np.asarray(gate(Ft), bool)[cs_], fg[lo:t + 1]):
                probs.append({"cut": str(self.dates[t]), "what": "gate", "cells": 1})
            return probs, int(b.sum())

        # A cut that keeps little history is several times cheaper and proves the same thing when its
        # output equals the full run's. When it differs (the rule needs more history, or it peeks)
        # the cut is repeated with `lookback` rows, and that result counts.
        short = SHORT_LOOKBACK if (lookback is None or lookback > SHORT_LOOKBACK) else None
        compared, problems, long_cuts, short_missed = 0, [], 0, 0
        for t in sorted(pick):
            perm = rng.permutation(N) if shuffle else None
            probs = None
            if short is not None and short_missed < 2:
                probs, n = cut_at(t, short, perm)
                short_missed += bool(probs)
            if probs is None or probs:
                probs, n = cut_at(t, lookback, perm)
                long_cuts += 1
            compared += n
            problems += probs
        n_sig = int(sum(1 for t in pick if fm[t].any()))
        return {"ok": not problems, "cuts": len(pick), "signal_days_cut": n_sig, "quiet_days_cut": len(pick) - n_sig,
                "signals_compared": compared, "shuffled": bool(shuffle), "every_day": n_cuts is None, "long_history_cuts": long_cuts,
                "problems": problems[:5]}

    # ---- pieces ------------------------------------------------------------------------------
    def signals(self, sig, F=None):
        """Signal cells (ti, ni) inside the signal window and the floor universe, their scores and
        extras; F: features to build them on (default: the lab's). The number of signals the floor
        removed is left in `self.outside_floor`."""
        F = self.F if F is None else F
        out = sig(F)
        m = np.array(out[0], bool)
        m[: self.start_t] = False
        m[self.end_t + 1:] = False
        n_raw = int(m.sum())
        if self.floor:
            m &= np.asarray(F.universe(), bool)
        self.outside_floor = n_raw - int(m.sum())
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

    def bench_totals(self, t0, t1) -> dict:
        """Total return of the three index benchmarks over the days t0..t1 (capital in place before t0)."""
        return {k: float(np.prod(1.0 + self.F.index_ret(m)[t0:t1 + 1]) - 1.0) for m, k in ((0, "blend"), (1, "kospi"), (2, "kosdaq"))}

    def required_bench(self, single_market, t0, t1) -> float:
        """The index return a candidate has to beat over t0..t1: the 50/50 blend for every candidate
        and, for a candidate that trades one market only, that market's index as well."""
        b = self.bench_totals(t0, t1)
        return max(b["blend"], b["kospi"] if single_market == 1 else b["kosdaq"] if single_market == 2 else b["blend"])

    # ---- evaluation --------------------------------------------------------------------------
    def run(self, name, sig, ex: sim.Exec, params=None, slots=10, weight=None, max_new=None, gate=None,
            variants=("C2", "E0"), check=True, portfolio=True, keep=False, note="", start_shift=0, skip_codes=None,
            kind="run", account=None, check_lookback=420, signal_features=None) -> dict:
        """gate: optional function F -> bool vector [T] (True = orders allowed); day d's orders see the
        gate value of their signal day. check: True = look-ahead check on 40 cut days, an int = that
        many cut days, None = every day of the period, False = skipped (the trial log records which). The
        check runs every time: nothing is reused between runs. check_lookback: see check_lookahead.
        params: every number of the rule (thresholds, windows, order offset, target, stop, days,
        slots, weight, orders per day); see spec_check. signal_features: a Feat on another panel of
        the same shape from which the signals and the gate are built, while fills, portfolio and
        statistics stay on the lab's panel (the closing-auction noise test). kind: what the run is
        for ("run" = a trial; the gate tools write "neighbour", "target", "staggered", "noise",
        "final"...). EVERY run is appended to the trial log; its id is the hash of everything that
        defines it: code, numbers, order rules, account, excluded codes, start, period and panel."""
        t0 = time.time()
        if self.tail < ex.max_days + 5:
            raise ValueError(f"tail={self.tail} rows cannot finish trades of max_days={ex.max_days}: build the Lab with tail >= {ex.max_days + 5}")
        la = None
        if check is not False:                            # True: 40 cut days; an int: that many; None: every day of the period
            n_cuts = 40 if check is True else (None if check is None else int(check))
            code = code_hash(sig, gate)                   # the cut days depend on the rule's code, not on the name of the run
            la = self.check_lookahead(sig, gate, n_cuts=n_cuts, seed=zlib.crc32(code.encode()), lookback=check_lookback)
            if not la["ok"]:
                if self.log:                              # a failed check is a look at the data too
                    self.log.parent.mkdir(parents=True, exist_ok=True)
                    with self.log.open("a") as fh:
                        fh.write(json.dumps({"kind": "lookahead-failed", "name": name, "family": self.family, "code": code,
                                             "params": params or {}, "problems": la["problems"][:5]}, ensure_ascii=False, default=str) + "\n")
                raise ValueError(f"look-ahead check FAILED for {name}: the signal of a day changes when later rows are removed or the "
                                 f"code columns are shuffled (if it needs more than {check_lookback} rows of history, pass "
                                 f"check_lookback=None): {la['problems']}")
            la = {k: v for k, v in la.items() if k != "problems"}
        account = account or self.account
        w = weight if weight is not None else 1.0 / slots
        SF = self.F if signal_features is None else signal_features
        ti, ni, sc, extras = self.signals(sig, SF)
        g = None
        if gate is not None:
            gv = np.asarray(gate(SF), bool)
            g = gv.copy() if ex.entry == "moc" else np.concatenate([[False], gv[:-1]])
        s0, e1 = self.start_t + start_shift, self.T - 1
        pkw = dict(slots=slots, start_t=s0, end_t=e1, tvmed=self.F.tvmed(20), weight=w, max_new=max_new,
                   gate=g, initial=account, skip_codes=skip_codes)
        spec = {"family": self.family, "params": params or {}, "exec": asdict(ex), "slots": slots, "weight": w,
                "max_new": max_new, "gated": gate is not None, "code": code_hash(sig, gate), "account": float(account),
                "skip_codes": sorted(int(c) for c in skip_codes) if skip_codes is not None else None, "start_shift": int(start_shift),
                "period": [str(self.dates[s0]), str(self.dates[self.end_t]), str(self.dates[e1])], "floor": self.floor,
                "noise": signal_features is not None,
                "panel": self.panel_hash() if (self.log or not self.scratch) else None}
        out = dict(spec, name=name, kind=kind, id=hashlib.sha1(json.dumps(spec, sort_keys=True, default=str).encode()).hexdigest()[:12],
                   note=note, lookahead=la,
                   outside_floor=self.outside_floor,
                   spec_check=spec_check((sig, gate), params, ex, slots, weight, max_new, set(extras), self.T, self.F.N))
        r = self.simulate(ti, ni, ex, sim.BASE, extras, account * w)
        out["trades"] = trade_stats(self.dates, r)
        res = {"BASE": r}
        pfs = {}
        if portfolio and r["filled"].any():
            pf = port.run(self.P, r, sc, **pkw)
            pfs["BASE"] = pf
            m = port.metrics(self.dates, pf["equity"], s0, e1, self.F.index_ret(0), pf["invested"], initial=account)
            out["portfolio"] = dict(m)
            out["taken"] = trade_stats(self.dates, r, pf["taken"])
            eq = pf["equity"]
            yrs = self.dates.astype("datetime64[Y]").astype(int) + 1970
            by = {}
            for y in np.unique(yrs[s0:]):
                ix = np.nonzero(yrs == y)[0]
                ix = ix[ix >= s0]
                base = eq[ix[0] - 1] if ix[0] > s0 else pf["initial"]
                by[int(y)] = float(eq[ix[-1]] / base - 1)
            out["portfolio"]["by_year"] = by
            tk = np.nonzero(pf["taken"])[0]
            mk = np.asarray(self.P["market"])[r["entry_t"][tk], r["n"][tk]]
            share1 = float((mk == 1).mean()) if tk.size else 0.5
            single = 1 if share1 >= SINGLE_MARKET else 2 if share1 <= 1 - SINGLE_MARKET else 0
            bt = self.bench_totals(s0, e1)
            req = self.required_bench(single, s0, e1)
            out["portfolio"].update({"share_kospi": share1, "single_market": single, "bench_kospi_total": bt["kospi"],
                                     "bench_kosdaq_total": bt["kosdaq"], "bench_req_total": req,
                                     "bench_req_cagr": float((1 + req) ** (1 / m["years"]) - 1)})
            pt = port.pnl_tables(self.dates, r, pf)
            tot = pt["total"]
            top = lambda d: sum(sorted(d.values(), reverse=True)[:5])
            krw = pf["notional"][tk] * r["net"][tk]
            out["concentration"] = {
                "profit_krw": tot, "ex_top5_codes_krw": tot - top(pt["by_code"]),
                "ex_top5_days_krw": tot - top(pt["by_day"]),
                "max_month_share": max(pt["by_month"].values()) / tot if tot > 0 and pt["by_month"] else None,
                "max_code_share": max(pt["by_code"].values()) / tot if tot > 0 and pt["by_code"] else None,
                "by_market_krw": {int(k): float(krw[mk == k].sum()) for k in (1, 2) if (mk == k).any()},
                "top5_codes": [str(self.P["codes"][c]) for c in sorted(pt["by_code"], key=pt["by_code"].get, reverse=True)[:5]],
                "top5_code_columns": [int(c) for c in sorted(pt["by_code"], key=pt["by_code"].get, reverse=True)[:5]],
            }
            out["variants"] = {}
            for v in variants:
                rv = self.simulate(ti, ni, ex, sim.VARIANTS[v], extras, account * w)
                pv = port.run(self.P, rv, sc, **pkw)
                mv = port.metrics(self.dates, pv["equity"], s0, e1, initial=account)
                tv = trade_stats(self.dates, rv, pv["taken"])
                same = pf["taken"] & rv["filled"]                      # the BASE portfolio's trades, repriced under this variant
                out["variants"][v] = {"n": tv.get("n", 0), "mean_net_pct": tv.get("mean_net_pct"), "t_cluster": tv.get("t_cluster"),
                                      "same_trades_mean_pct": float(rv["net"][same].mean()) * 100 if same.any() else None,
                                      "total": mv["total"], "cagr": mv["cagr"], "mdd": mv["mdd"]}
                res[v] = rv
                pfs[v] = pv
            out["phi"] = {"used": PHI, "zero_at": phi_star(out["taken"], out["variants"])} if "E0" in out["variants"] else None
            out["gates"] = quick_gates(out)
            if keep:
                out["_pf"] = pf
        out["seconds"] = time.time() - t0
        if self.log:
            self.log.parent.mkdir(parents=True, exist_ok=True)
            with self.log.open("a") as fh:
                fh.write(json.dumps({k: v for k, v in out.items() if not k.startswith("_")}, ensure_ascii=False, default=str) + "\n")
        if keep:
            out["_trades"], out["_score"], out["_res"], out["_pfs"] = r, sc, res, pfs
        return out


MIN_BLOCKS = 25      # fewer blocks with trades than this in a sealed period: inconclusive
SHORT_LOOKBACK = 140   # rows of history of the cheap first try of a look-ahead cut


def quick_gates(out: dict) -> dict:
    """The train-gate criteria that one run can answer (T1-T9 and T11 of the pre-registration; T10 and
    T12-T14 need gates.train_report). True = met. Exact values are compared, nothing is rounded.
    "index" (total return above the index the candidate has to beat) is not part of "all": it is
    needed for the "beats the index" label only."""
    tk, pf, var, con = out.get("taken", {}), out.get("portfolio", {}), out.get("variants", {}), out.get("concentration", {})
    if not tk.get("n"):
        return {"all": False}
    by_t, by_nav = tk.get("by_year", {}), pf.get("by_year", {})
    yrs = [y for y in GATE_YEARS if y in by_nav]
    g = {
        "T1": tk["n"] >= 400 and tk["entry_days"] >= 200 and all(by_t.get(y, [0])[0] >= 30 for y in GATE_YEARS),
        "T2": tk["mean_net_pct"] >= 0.30,
        "T3": tk["t_gate"] >= T3_MIN,
        "T4": "C2" in var and _same(var, "C2") > 0 and var["C2"]["total"] > 0,
        "T5": "E0" in var and _blend(tk, var) > 0,
        "T6": len(yrs) == len(GATE_YEARS) and sum(by_nav[y] > 0 for y in yrs) >= 5 and min(by_nav[y] for y in yrs) >= -0.10,
        "T7": pf["mdd"] >= -0.20,
        "T8": pf["total"] > 0 and pf.get("xB", -1.0) >= 0,
        "T9": con.get("ex_top5_codes_krw", -1) > 0 and con.get("ex_top5_days_krw", -1) > 0
              and (con.get("max_month_share") is not None and con["max_month_share"] <= 0.25)
              and min(con.get("by_market_krw", {0: -1}).values()) >= 0,
        "T11": bool(out.get("spec_check", {}).get("ok")),
    }
    return _close(g, "T", index=pf["total"] > pf["bench_req_total"])


def _close(g: dict, prefix: str, **extra) -> dict:
    g = {k: bool(v) for k, v in g.items()}
    g["all"] = all(g.values())
    g["n_met"] = int(sum(v for k, v in g.items() if k.startswith(prefix)))
    g.update({k: bool(v) for k, v in extra.items()})
    return g


def _same(var, v):
    """Mean net return (%) of the BASE portfolio's trades repriced under variant v; a large negative number when missing."""
    x = var.get(v, {}).get("same_trades_mean_pct")
    return x if x is not None else -99.0


def _blend(tk, var):
    """Taken-trade mean when the share PHI of the entry-day target fills that only BASE counts is lost."""
    return (1 - PHI) * tk["mean_net_pct"] + PHI * _same(var, "E0")


def _stress15(tk, var):
    """Taken-trade mean at one and a half times the cost stress: halfway between BASE and C2."""
    return 0.5 * tk["mean_net_pct"] + 0.5 * _same(var, "C2")


def phi_star(tk, var):
    """Share of the entry-day target fills counted by BASE only at which the taken-trade mean is zero
    (None when E0 is not below BASE: the result does not depend on those fills)."""
    e0 = var.get("E0", {}).get("same_trades_mean_pct")
    if e0 is None or tk["mean_net_pct"] <= e0:
        return None
    return float(tk["mean_net_pct"] / (tk["mean_net_pct"] - e0))


def valid_gates(out: dict, train_mean_pct: float, neighbors_positive: float | None = None, close_noise: bool | None = None) -> dict:
    """The validation gates V1-V8 of the pre-registration for one run on the validation period (run with
    variants C2 and E0). train_mean_pct: the candidate's taken-trade mean on TRAIN. neighbors_positive:
    share of the plateau neighbours with a positive taken-trade mean on this period (V6; None = not
    run, the gate is then False). close_noise: result of the T14 test on this period for a
    closing-auction candidate (V8; None for other candidates, the gate is then left out).
    "index": total return above the index (the "beats the index" label; not part of "all")."""
    tk, pf, var, con = out.get("taken", {}), out.get("portfolio", {}), out.get("variants", {}), out.get("concentration", {})
    if not tk.get("n"):
        return {"all": False, "index": False}
    by = pf.get("by_year", {})
    ys = [by[y] for y in (2022, 2023, 2024) if y in by]
    g = {
        "V1": tk["n"] >= 150 and tk["entry_days"] >= 60 and tk["blocks"] >= MIN_BLOCKS,
        "V2": tk["mean_net_pct"] > 0 and tk["t_gate"] >= 2.0 and tk["mean_net_pct"] >= 0.4 * train_mean_pct,
        "V3": "C2" in var and _stress15(tk, var) > 0 and "E0" in var and _blend(tk, var) > 0,
        "V4": pf["total"] > 0 and pf["mdd"] >= -0.20,
        "V5": len(ys) == 3 and sum(v > 0 for v in ys) >= 2 and min(ys) >= -0.08,
        "V6": neighbors_positive is not None and neighbors_positive >= 0.70,
        "V7": con.get("ex_top5_codes_krw", -1) > 0,
    }
    if close_noise is not None:
        g["V8"] = bool(close_noise)
    return _close(g, "V", index=pf["total"] > pf["bench_req_total"])


def hold_gates(out: dict, lcb_mean_pct: float) -> dict:
    """The hold-out gates H1-H7 for the single run on the hold-out period. lcb_mean_pct: the 5% lower
    bound of the taken-trade mean from the block bootstrap (gates.boot_mean_lcb, the blocks of T3).
    "inconclusive" is True when H1 fails: the result is then neither a pass nor a fail.
    "index": total return above the index (the "beats the index" label; not part of "all")."""
    tk, pf, var, con = out.get("taken", {}), out.get("portfolio", {}), out.get("variants", {}), out.get("concentration", {})
    if not tk.get("n"):
        return {"all": False, "inconclusive": True, "index": False}
    by = pf.get("by_year", {})
    ys = [by[y] for y in (2025, 2026) if y in by]
    g = {
        "H1": tk["n"] >= 150 and tk["entry_days"] >= 60 and tk["blocks"] >= MIN_BLOCKS,
        "H2": tk["mean_net_pct"] > 0 and lcb_mean_pct > 0 and tk["t_gate"] >= 1.65,
        "H3": "C2" in var and _stress15(tk, var) > 0,
        "H4": "E0" in var and _blend(tk, var) > 0,
        "H5": pf["total"] > 0 and pf["mdd"] >= -0.25,
        "H6": pf.get("xB", -1.0) > 0 and len(ys) == 2 and not all(v < 0 for v in ys) and min(ys) >= -0.12,
        "H7": con.get("ex_top5_codes_krw", -1) > 0,
    }
    g = _close(g, "H", index=pf["total"] > pf["bench_req_total"])
    g["inconclusive"] = not g["H1"]
    return g


def brief(res: dict) -> str:
    t, tk, p, v, g = res["trades"], res.get("taken", {}), res.get("portfolio", {}), res.get("variants", {}), res.get("gates", {})
    if not t.get("n"):
        return f"{res['name']}: no trades"
    f = lambda x, d=2: "-" if x is None else f"{x:.{d}f}"
    pc = lambda x: "-" if x is None else f"{x * 100:.1f}%"
    failed = ",".join(k for k, ok in g.items() if k.startswith("T") and not ok)
    n_gates = sum(1 for k in g if k.startswith("T"))
    idx = "" if "index" not in g else (" index:yes" if g["index"] else " index:no")
    return (f"{res['name']}: all-signals n={t['n']} mean={f(t['mean_net_pct'])}% t={f(t['t_cluster'])} | taken n={tk.get('n')} "
            f"mean={f(tk.get('mean_net_pct'))}% t={f(tk.get('t_gate'))} win={f(tk.get('win_rate'))} tgt={f(tk.get('target_rate'))} "
            f"days={f(tk.get('avg_days'), 1)} worst={f(tk.get('worst_pct'), 1)}% | cagr={pc(p.get('cagr'))} mdd={pc(p.get('mdd'))} "
            f"sharpe={f(p.get('sharpe'))} expo={f(p.get('exposure'))} total={pc(p.get('total'))} index={pc(p.get('bench_req_total'))} "
            f"xB={pc(p.get('xB'))} | C2 total={pc(v.get('C2', {}).get('total'))} E0 mean={f(v.get('E0', {}).get('mean_net_pct'))}% "
            f"| one-run gates {g.get('n_met')}/{n_gates}" + (f" fail[{failed}]" if failed else " ALL") + idx)
