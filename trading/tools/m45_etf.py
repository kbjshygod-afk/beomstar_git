"""Methods 4-3 (KOSDAQ overnight) and 5 (asset rotation).   python tools/m45_etf.py ETF_DIR OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

D = {f.stem: pd.read_csv(f, index_col=0, parse_dates=True) for f in Path(sys.argv[1]).glob("*.csv")}
t = lambda x: float(x.mean() / x.std(ddof=1) * len(x) ** .5)
mon = lambda r: (1 + r).groupby([r.index.year, r.index.month]).prod() - 1
OUT = []


def overnight(code):
    d = D[code]; d = d[(d["Volume"] > 0) & (d["Open"] > 0)]
    f = d["Adj Close"] / d["Close"]; o, c = d["Open"] * f, d["Close"] * f
    on, day = o.shift(-1) / c - 1, c / c.shift(1) - 1
    on, day = on.iloc[1:-1], day.iloc[1:-1]
    for n, m in (("매일", day == day), ("당일 상승", day > 0), ("당일 하락", day < 0)):
        r = {k: mon(on.where(m).sub(x).fillna(0)) for k, x in (("1x", .001), ("2x", .002))}
        g, r1 = on[m], r["1x"]; y = r1.index.get_level_values(0); hold = mon(day)
        o1 = {"name": f"{code} {n}", "n": int(m.sum()), "gross": g.mean(), "gross_A": g[g.index < "2020"].mean(), "gross_B": g[g.index >= "2020"].mean(), "win": (g > .001).mean(), "month": r1.mean(), "t": t(r1),
              "A": r1[y < 2020].mean(), "B": r1[y >= 2020].mean(), "month_2x": r["2x"].mean(), "hold_month": hold.mean(), "worst_month": r1.min()}
        o1["gates"] = {"month1": o1["month"] >= .01, "halves": min(o1["A"], o1["B"]) > 0, "cost2": o1["month_2x"] > 0, "t2.5": o1["t"] >= 2.5, "beats": o1["month"] > o1["hold_month"]}
        OUT.append(o1)
        print(f"{o1['name']:18} n{o1['n']} 하루 {o1['gross']:+.3%} (A {o1['gross_A']:+.3%} B {o1['gross_B']:+.3%}) 월 {o1['month']:+.2%} t{o1['t']:.1f} A {o1['A']:+.2%} B {o1['B']:+.2%} 2x {o1['month_2x']:+.2%} 보유 {o1['hold_month']:+.2%} FAIL {[k for k, v in o1['gates'].items() if not v]}")


def rotation(name, codes, drop=None):
    codes = [c for c in codes if c != drop]
    adj = lambda k, c: D[c][k] * D[c]["Adj Close"] / D[c]["Close"]
    c = pd.DataFrame({x: adj("Close", x) for x in codes}).ffill(); o = pd.DataFrame({x: adj("Open", x) for x in codes}).bfill(limit=5)
    start = max(D[x].index[0] for x in codes if x != "261240.KS"); c, o = c[c.index >= start], o[o.index >= start]
    k = [c.index.year, c.index.month]
    me, mo = c.groupby(k).last(), o.groupby(k).first()
    nxt = mo.shift(-1); nxt.iloc[-1] = me.iloc[-1]
    ret = nxt / mo - 1                                                     # month i: first open -> next first open
    res = []
    for L in (3, 6, 12):
        for K in (1, 2):
            s = (me / me.shift(L) - 1).shift(1)                             # known at the end of month i-1
            w = ((s.rank(axis=1, ascending=False) <= K) & (s > 0)).astype(float).iloc[13:] / K
            r = ret.iloc[13:].fillna(0)
            turn = w.diff().abs().sum(axis=1); turn.iloc[0] = w.iloc[0].sum()
            net = {m: (w * r).sum(axis=1) - turn * x for m, x in (("1x", .001), ("2x", .002))}
            av = ret.iloc[13:].notna(); eq = (r * av).sum(axis=1) / av.sum(axis=1)
            tr = []
            for a in w:                                                   # one holding = consecutive months of an asset
                g = 1.0; h = 0
                for p, q in zip(w[a] > 0, r[a]):
                    if p: g *= 1 + q; h = 1
                    elif h: tr.append(g * .998 - 1); g, h = 1.0, 0
                if h: tr.append(g * .998 - 1)
            x, half = net["1x"], len(eq) // 2; cg = lambda z: float((1 + z).prod() ** (12 / len(z)) - 1)
            dd = lambda z: float(((1 + z).cumprod() / (1 + z).cumprod().cummax() - 1).min())
            res.append({"name": f"{name} L{L} K{K}" + (f" -{drop}" if drop else ""), "months": len(x), "from": str(x.index[0]), "trades": len(tr), "trade_mean": float(np.mean(tr)), "cagr": cg(x), "mdd": dd(x), "eq_cagr": cg(eq), "eq_mdd": dd(eq),
                        "A": cg(x.iloc[:half]), "B": cg(x.iloc[half:]), "cagr_2x": cg(net["2x"]), "t_excess": t(x - eq), "best": max(codes, key=lambda a: (w[a] * r[a]).sum())})
    return res


for q in ("229200.KS", "069500.KS"):
    overnight(q)
for name, codes in (("국내", ["069500.KS", "132030.KS", "148070.KS", "261240.KS"]), ("미국", ["SPY", "EFA", "TLT", "GLD", "DBC"])):
    for i, x in enumerate(rotation(name, codes)):
        x["ex_best_cagr"] = rotation(name, codes, x["best"])[i]["cagr"]
        x["gates"] = {"mean1": x["trade_mean"] >= .01, "months100": x["months"] >= 100, "halves": min(x["A"], x["B"]) > 0, "cost2": x["cagr_2x"] > 0, "beats": x["cagr"] > x["eq_cagr"], "t2.5": x["t_excess"] >= 2.5, "ex_best": x["ex_best_cagr"] > 0}
        OUT.append(x)
        print(f"{x['name']:12} {x['from']} {x['months']}개월 {x['trades']}건 평균 {x['trade_mean']:+.2%} 연 {x['cagr']:+.2%} mdd {x['mdd']:.0%} | 동일비중 {x['eq_cagr']:+.2%} {x['eq_mdd']:.0%} t{x['t_excess']:.1f} | A {x['A']:+.2%} B {x['B']:+.2%} 최고제외 {x['ex_best_cagr']:+.2%} FAIL {[k for k, v in x['gates'].items() if not v]}")
json.dump(OUT, open(sys.argv[2], "w"), ensure_ascii=False, indent=1, default=lambda v: bool(v) if isinstance(v, np.bool_) else float(v))
