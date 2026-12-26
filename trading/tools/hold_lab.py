"""Holding-period study (docs/redesign-2026-12/holding/prereg.md): rank stocks at the close, buy at the next
open, re-rank every H trading days. Five staggered start days are averaged.

    python tools/hold_lab.py scan --panel DIR --start 2015-07-01 --log FILE.jsonl
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dtlab import feat, panel  # noqa: E402

HS, KS, NS = (5, 10, 20, 40, 60), (10, 20, 30), (0, 60, 120, 200)
COM, HAIRCUT = 0.00015, 0.30
SLIP = {"BASE": 0.0025, "C2": 0.0050}
VARS = ("mom12", "mom6", "mom3", "rev1m", "rev1w", "high52", "lowvol60", "lowvol120", "small", "lowturn", "lowmax")
TAX = [("1900-01-01", .0030), ("2019-06-03", .0025), ("2021-01-01", .0023), ("2023-01-01", .0020)]   # floor 0.20%


class Data:
    def __init__(self, P: dict):
        F = feat.Feat(P)
        self.dates = np.asarray(P["dates"]).astype("datetime64[D]")
        self.U = F.universe()
        adj = np.asarray(P["adjf"], np.float64)
        trd = np.asarray(P["tradable"])
        self.trd = trd
        self.ao = np.where(trd, np.asarray(P["open"], np.float64) * adj, np.nan)
        ac = np.where(np.asarray(P["present"]), np.asarray(P["close"], np.float64) * adj, np.nan)
        self.ac = pd.DataFrame(ac).ffill().to_numpy()
        self.can_buy = trd & (np.asarray(P["open"], np.float64) < np.nan_to_num(F.upper, nan=0.0))
        self.tax = np.zeros(len(self.dates))
        for d, x in TAX:
            self.tax[self.dates >= np.datetime64(d)] = x
        r = lambda k: np.asarray(F.ret(k), np.float64)
        r21 = r(21)
        with np.errstate(all="ignore"):
            raw = {"mom12": (1 + r(252)) / (1 + r21) - 1, "mom6": (1 + r(126)) / (1 + r21) - 1, "mom3": (1 + r(63)) / (1 + r21) - 1,
                   "rev1m": -r21, "rev1w": -r(5), "high52": F.close / F.hh(250), "lowvol60": -F.vol(60), "lowvol120": -F.vol(120),
                   "small": -F.marcap, "lowturn": -F.tvmean(20) / F.marcap, "lowmax": -feat.rmax(F.r1, 21)}
        self.rank = {}
        for k, v in raw.items():                      # percentile rank inside the day's universe, NaN outside
            self.rank[k] = pd.DataFrame(np.where(self.U & np.isfinite(v), v, np.nan)).rank(axis=1, pct=True).to_numpy(np.float32)
        r1 = np.asarray(F.r1, np.float64)
        ok = np.zeros_like(self.U)
        ok[1:] = self.U[:-1] & np.isfinite(r1[1:])
        n = ok.sum(axis=1)
        self.mkt = np.cumprod(1 + np.where(n > 0, np.where(ok, np.nan_to_num(r1), 0).sum(axis=1) / np.maximum(n, 1), 0))
        self.gate = {0: np.ones(len(n), bool)}
        for w in NS[1:]:
            ma = pd.Series(self.mkt).rolling(w, min_periods=w).mean().to_numpy()
            self.gate[w] = np.nan_to_num(self.mkt / ma) > 1

    def score(self, spec):
        s = self.rank[spec[0]]
        return s if len(spec) == 1 else (s + self.rank[spec[1]]) / 2


def run(D: Data, score, H, K, N, start, end, cost="BASE"):
    """score None = the comparison group (every stock of the universe). Rows start..end; returns the daily
    equity averaged over five start offsets, and the net return of every completed holding."""
    slip, gate = SLIP[cost], D.gate[N]
    eqs, trades = [], []
    for off in range(5):
        first = start + off * H // 5
        eq = np.ones(end - start + 1)
        rebs = np.arange(first, end + 1, H)            # signal rows; orders at row + 1
        names, val, cash, entry = np.empty(0, int), np.empty(0), 1.0, {}
        base = np.empty(0)                             # price the values refer to
        for j, t in enumerate(rebs):
            e = t + 1
            if e > end:
                break
            last = j == len(rebs) - 1 or rebs[j + 1] + 1 > end
            px = D.ao[e, names]
            bad = ~np.isfinite(px)
            px = np.where(bad, D.ac[t, names] * (1 - HAIRCUT), px)
            val = val * px / base
            tot = cash + val.sum()
            if gate[t]:
                if score is None:
                    pick = np.flatnonzero(D.U[t])
                    k = max(len(pick), 1)
                else:
                    c = np.flatnonzero(np.isfinite(score[t]))
                    pick = c[np.lexsort((c, -score[t, c]))[:K]]
                    k = K
                held = np.isin(pick, names[~bad])
                pick = pick[(D.can_buy[e, pick]) | held]
            else:
                pick, k = np.empty(0, int), 1
            old = np.zeros(D.U.shape[1]); old[names] = val
            new = np.zeros(D.U.shape[1]); new[pick] = tot / k
            d = new - old
            fee = np.maximum(d, 0).sum() * (slip + COM) - np.minimum(d, 0).sum() * (slip + COM + D.tax[e])
            f = 1 - fee / tot
            new *= f
            keep = set(pick.tolist())
            for n, p in zip(names.tolist(), px):
                if n not in keep:
                    trades.append((e, p * (1 - slip - COM - D.tax[e]) / (entry.pop(n) * (1 + slip + COM)) - 1))
            for n in pick.tolist():
                entry.setdefault(n, D.ao[e, n])
            names, val, base = pick, new[pick], D.ao[e, pick]
            cash = tot * f - val.sum()
            e2 = end if last else rebs[j + 1]          # value at the closes of rows e..e2
            eq[e - start:e2 - start + 1] = cash + (D.ac[e:e2 + 1, names] / base * val).sum(axis=1)
        eqs.append(eq)
        for n in names.tolist():                       # open holdings are closed at the last close
            trades.append((end, D.ac[end, n] * (1 - slip - COM - D.tax[end]) / (entry[n] * (1 + slip + COM)) - 1))
    return np.mean(eqs, axis=0), trades


def stats(D, eq, trades, start, end, bench=None):
    d = pd.DatetimeIndex(D.dates[start:end + 1])
    m = pd.Series(eq, d).groupby([d.year, d.month]).last()
    mr = (m / m.shift(1).fillna(1.0) - 1).to_numpy()
    y = pd.Series(eq, d).groupby(d.year).last()
    yr = (y / y.shift(1).fillna(1.0) - 1)
    t = np.array([x[1] for x in trades]) if trades else np.zeros(1)
    yrs = (D.dates[end] - D.dates[start]).astype(int) / 365.25
    o = {"n": len(trades), "mean": float(t.mean()), "win": float((t > 0).mean()), "worst": float(t.min()), "total": float(eq[-1] - 1),
         "cagr": float(eq[-1] ** (1 / yrs) - 1), "mdd": float((eq / np.maximum.accumulate(eq) - 1).min()),
         "years": {int(k): round(float(v), 4) for k, v in yr.items()}}
    if bench is not None:
        b = stats(D, bench[0], bench[1], start, end)
        x = mr - np.array(b["_m"])
        o |= {"bench_cagr": b["cagr"], "bench_mdd": b["mdd"], "bench_mean": b["mean"], "xs_t": float(x.mean() / x.std(ddof=1) * len(x) ** .5) if x.std() > 0 else 0.0,
              "xs_ann": float(x.mean() * 12)}
    o["_m"] = mr.tolist()
    return o


def rows(D, start, end):
    s = int(np.searchsorted(D.dates, np.datetime64(start)))
    e = len(D.dates) - 1 if end is None else int(np.searchsorted(D.dates, np.datetime64(end), "right")) - 1
    return s, e


def specs():
    return [(v,) for v in VARS] + list(itertools.combinations(VARS, 2))


def _job(sp):
    out = []
    sc = _D.score(sp)
    for H in HS:
        for K in KS:
            for N in NS:
                o = stats(_D, *run(_D, sc, H, K, N, _S, _E), _S, _E, _B[(H, N)])
                o.pop("_m")
                out.append({"spec": sp, "H": H, "K": K, "N": N, **o})
    return out


def _bench(a):
    return a, run(_D, None, a[0], 0, a[1], _S, _E)


def main():
    global _D, _S, _E, _B
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan"])
    ap.add_argument("--panel", required=True); ap.add_argument("--start", required=True); ap.add_argument("--end"); ap.add_argument("--log", required=True)
    a = ap.parse_args()
    t0 = time.time()
    _D = Data(panel.load(a.panel)); _S, _E = rows(_D, a.start, a.end)
    if str(_D.dates[_E]) > "2021-12-31":
        raise SystemExit("REFUSED: the scan is for the train period only")
    with Pool(4) as p:
        _B = dict(p.map(_bench, list(itertools.product(HS, NS)), chunksize=1))
    print("universe a day", int(np.median(_D.U[_S:_E].sum(axis=1))), "bench ready", round(time.time() - t0), "s", flush=True)
    with Pool(4) as p, open(a.log, "w") as fh:
        for out in p.imap_unordered(_job, specs(), chunksize=1):
            for o in out:
                fh.write(json.dumps(o) + "\n")
    print("done", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
