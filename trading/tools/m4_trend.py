"""Method 4 of docs/redesign-2026-12/methods: new 250-day highs, held until the trend breaks.
    python tools/m4_trend.py PANEL COIN_DIR OUT.json"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
A0, B0, END = "2015-01-01", "2020-01-01", "2024-06-28"


def report(name, tr, keep=True):
    """tr: entry date, code, net, net at double cost, market return over the same days."""
    d = pd.DataFrame(tr, columns=["date", "code", "net", "net2", "mkt", "days"]); d["date"] = pd.to_datetime(d["date"])
    def t(x):
        e = (x - x.mean()).groupby([d.date.dt.year, d.date.dt.month]).sum(); g = len(e)
        return float(x.mean() / ((e @ e * g / (g - 1)) ** .5 / len(x)))
    a, b = d[d.date < B0].net, d[d.date >= B0].net
    top = d.groupby("code").net.sum().nlargest(5).index
    y = d.groupby(d.date.dt.year).net.mean()
    o = {"name": name, "n": len(d), "mean": d.net.mean(), "median": d.net.median(), "win": (d.net > 0).mean(), "avg_win": d.net[d.net > 0].mean(), "avg_loss": d.net[d.net <= 0].mean(),
         "worst": d.net.min(), "days": d.days.mean(), "t": t(d.net), "A": a.mean(), "B": b.mean(), "nA": len(a), "nB": len(b), "mean_2x": d.net2.mean(), "market": d.mkt.mean(),
         "excess": (d.net - d.mkt).mean(), "t_excess": t(d.net - d.mkt), "ex_top5": d[~d.code.isin(top)].net.mean(), "years": {int(k): round(v, 4) for k, v in y.items()}}
    o = {k: float(v) if isinstance(v, np.floating) else v for k, v in o.items()}
    o["gates"] = {"mean1": o["mean"] >= .01, "n100": o["n"] >= 100, "halves": min(o["A"], o["B"]) > 0, "cost2": o["mean_2x"] > 0, "beats": o["excess"] > 0, "top5": o["ex_top5"] > 0, "t2.5": o["t"] >= 2.5}
    print(f"{name:26} n{o['n']:5} mean {o['mean']:+.2%} med {o['median']:+.2%} win {o['win']:.0%} +{o['avg_win']:.1%}/{o['avg_loss']:.1%} worst {o['worst']:.0%} {o['days']:.0f}d t{o['t']:.1f} | A {o['A']:+.2%} B {o['B']:+.2%} | 2x {o['mean_2x']:+.2%} "
          f"mkt {o['market']:+.2%} ex {o['excess']:+.2%} t{o['t_excess']:.1f} | exTop5 {o['ex_top5']:+.2%} FAIL {[k for k, v in o['gates'].items() if not v]}")
    return o


def kosdaq(path):
    import hold_lab as hl
    from dtlab import feat, panel
    P = panel.load(path); D = hl.Data(P); F = feat.Feat(P)
    U = D.U & (np.asarray(P["market"]) == 2)
    ac, T = D.ac, len(D.dates)
    c = pd.DataFrame(ac)
    hi = c.rolling(250, min_periods=200).max().to_numpy()
    r1 = np.asarray(F.r1, float)
    ma = {n: c.rolling(n).mean().to_numpy() for n in (20, 50)}
    ok = np.zeros_like(U); ok[1:] = U[:-1] & np.isfinite(r1[1:])
    on = np.where(ok, np.nan_to_num(r1), 0).sum(1) / np.maximum(ok.sum(1), 1); lvl = np.cumprod(1 + on)
    s0 = int(np.searchsorted(D.dates, np.datetime64(A0)))
    out = []
    for N, S, nosurge in itertools.product((20, 50), (.07, .10), (False, True)):
        sig = U & (ac >= hi) & ~(nosurge & (r1 >= .07))
        tr = []
        for n in np.flatnonzero(sig[s0:].any(0)):
            free = s0
            for t in np.flatnonzero(sig[:, n]):
                if t < free or t + 1 >= T or not D.can_buy[t + 1, n]:
                    continue
                e = t + 1; ep = D.ao[e, n]
                x = None
                for d in range(e, min(e + 60, T)):
                    if ac[d, n] < ma[N][d, n] or ac[d, n] < ep * (1 - S) or d == min(e + 60, T) - 1:
                        x = d + 1; break
                q = x
                while q < T and q < x + 20 and not np.isfinite(D.ao[q, n]):
                    q += 1
                if x >= T: q, px = T - 1, ac[T - 1, n]
                elif q >= T or not np.isfinite(D.ao[q, n]): q, px = min(q, T - 1), ac[x - 1, n] * .7
                else: px = D.ao[q, n]
                f = lambda s: px * (1 - s - hl.COM - D.tax[q]) / (ep * (1 + s + hl.COM)) - 1
                tr.append((str(D.dates[e]), n, f(.0025), f(.005), lvl[q - 1] / lvl[e - 1] - 1, q - e))
                free = q
        out.append(report(f"KOSDAQ N{N} S{S:.0%} {'급등제외' if nosurge else '전체'}", tr))
    return out


def coins(folder):
    c = {}
    for f in sorted(Path(folder).glob("*.csv")):
        try:
            c[f.stem.upper()] = pd.read_csv(f, usecols=["time", "PriceUSD"], parse_dates=["time"]).dropna().set_index("time")["PriceUSD"]
        except ValueError:
            print("no price column:", f.stem)
    c = pd.DataFrame(c).loc["2014-01-01":END]
    lvl = np.cumprod(1 + (c / c.shift(1) - 1).mean(axis=1).fillna(0)).to_numpy()
    hi, v, idx = c.rolling(250).max().to_numpy(), c.to_numpy(), c.index
    out = []
    for N in (20, 50):
        ma = c.rolling(N).mean().to_numpy(); tr = []
        for n, k in enumerate(c.columns):
            free = int(np.searchsorted(idx, pd.Timestamp(A0)))
            for t in np.flatnonzero(v[:, n] >= hi[:, n]):
                if t < free or t + 1 >= len(v): continue
                e = x = t + 1
                while x < len(v) - 1 and not v[x, n] < ma[x, n]: x += 1
                x = min(x + 1, len(v) - 1); g = v[x, n] / v[e, n]
                tr.append((idx[e], k, g * (1 - .003) - 1, g * (1 - .006) - 1, lvl[x] / lvl[e] - 1, x - e)); free = x
        out.append(report(f"COIN N{N} all {len(c.columns)}", tr)); out.append(report(f"COIN N{N} BTC only", [x for x in tr if x[1] == "BTC"]))
    return out


if __name__ == "__main__":
    r = coins(sys.argv[2]) + kosdaq(sys.argv[1])
    json.dump(r, open(sys.argv[3], "w"), ensure_ascii=False, indent=1, default=str)
