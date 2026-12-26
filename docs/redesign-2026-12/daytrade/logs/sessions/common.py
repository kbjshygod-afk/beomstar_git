"""Shared set-up of the exploration sessions (train panel only). Every look goes to ../scan.jsonl.

    DTLAB_PANEL=<train panel dir> DTLAB_BANK=<bank dir> python3 s01_univariate.py
"""
import os, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4] / "trading" / "tools"))
sys.path.insert(0, str(HERE.parents[4] / "trading"))
from dtlab_scan import Bank

B = Bank(os.environ["DTLAB_PANEL"], os.environ["DTLAB_BANK"], HERE.parent / "scan.jsonl", quiet=True)
F = B.F
np.seterr(all="ignore")


def qedges(x, qs, base=None):
    v = np.asarray(x, float)
    v = v[np.isfinite(v) & (np.ones(v.size, bool) if base is None else base)]
    return np.quantile(v, qs)


def row(name, style, x, edges, base=None, score=None, cap=10):
    """One line per feature and style: for each bin n, all-signals mean, t, and the mean when at most `cap` a day are taken."""
    out = B.table(name, style, x, edges, base=base, cap=cap, score=score, show=False)
    cells = []
    for r in out:
        if r.get("n", 0) < 2:
            cells.append(f"{r.get('n', 0):6d}      -            ")
        else:
            cells.append(f"{r['n']:6d} {r['mean']:+5.2f} t{r['t']:+5.1f} c{r.get('mean_cap', float('nan')):+5.2f}")
    print(f"{name[:22]:22s} {style:14s} | " + " | ".join(cells), flush=True)
    return out


_order = np.lexsort((B.ni, B.ti))
assert (_order == np.arange(B.n_cells)).all()          # cells are sorted by signal day
_day_start = np.searchsorted(B.ti, B.ti, side="left")


def topk(mask, score, K):
    """The K highest-score signals of each signal day, chosen BEFORE the fill is known (what an order book
    of K orders a day sends). Ties by code order."""
    m = np.asarray(mask, bool)
    idx = np.nonzero(m)[0]
    sc = np.nan_to_num(np.asarray(score, float)[idx], nan=-np.inf)
    o = np.lexsort((idx, -sc, B.ti[idx]))
    d = B.ti[idx][o]
    rank = np.arange(idx.size) - np.searchsorted(d, d, side="left")
    out = np.zeros(B.n_cells, bool)
    out[idx[o[rank < K]]] = True
    return out


def one(name, style, mask, note=""):
    """All filled trades of a set of orders: mean, t, stress means, worst year. Returns the log record."""
    r = B.look(name, style, mask, note=note, cap=0, show=False)
    return r


def fmt(r):
    if r.get("n", 0) < 2:
        return f"n {r.get('n', 0)}"
    ys = [v[1] for y, v in r["by_year"].items() if int(y) >= 2016]
    return (f"n {r['n']:5d} d {r['entry_days']:4d} mean {r['mean']:+5.2f} t {r['t']:+4.1f} C2 {r.get('C2_mean', float('nan')):+5.2f} E0 {r.get('E0_mean', float('nan')):+5.2f} "
            f"win {r['win']:.2f} top10d {r['top10_days_share']:.2f} yrs+ {sum(v > 0 for v in ys)}/{len(ys)} min {min(ys):+.1f} worst {r['worst']:+.0f}")
