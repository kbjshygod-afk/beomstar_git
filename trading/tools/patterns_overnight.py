"""Overnight against intraday, with the members' own opening prices, split by the state known at the close.
    python tools/patterns_overnight.py DATA_DIR OUT.json"""
import json, sys
from multiprocessing import Pool
import numpy as np, pandas as pd
import patterns as p


def job(m):
    x = pd.read_pickle(p.R / ("snap" if m[0] == "K" else "us") / f"{m}.pkl.xz", compression="xz")
    b = x["bench"].loc[:p.END].astype(float); d = b.index; fr = {k: f.loc[:p.END] for k, f in x["frames"].items()}
    g = lambda k: pd.DataFrame({c: f[k] for c, f in fr.items()}).reindex(d).astype(float)
    o, c, v = g("open"), g("close"), g("volume")
    U = pd.DataFrame(p.members(m, d, list(c.columns)), d, c.columns) & (v > 0) & (o > 0)
    ok = U & U.shift(1, fill_value=False)
    on = (o / c.shift(1) - 1).where(ok); it = (c / o - 1).where(ok)
    on, it = on.where(on.abs() < .31).mean(axis=1), it.where(it.abs() < .31).mean(axis=1)
    r = b.close / b.close.shift(1) - 1; ma = b.close.rolling(200).mean()
    S = {"전체": np.ones(len(d), bool), "전날 지수 상승": r.shift(1) > 0, "전날 지수 하락": r.shift(1) < 0, "전날 −1% 이하": r.shift(1) <= -.01,
         "200일선 위": (b.close > ma).shift(1, fill_value=False), "200일선 아래": (b.close < ma).shift(1, fill_value=False), "금→월": pd.Series(d.dayofweek == 0, d)}
    out = []
    for k, s in S.items():
        for n, z in (("밤사이", on), ("장중", it), ("지수 밤사이", b.open / b.close.shift(1) - 1)):
            out.append({"market": m, "state": k, "part": n, **p.judge(d, np.where(s, z, np.nan))})
    return out


if __name__ == "__main__":
    with Pool(4) as q:
        rows = sum(q.map(job, ["SP500", "KOSDAQ", "KOSPI", "NDX100"]), [])
    json.dump(rows, open(sys.argv[2], "w"), ensure_ascii=False, indent=0)
    for x in rows:
        print(f"{x['market']:7}{x['state']} {x['part']}: {x['mean']:+.3%} t{x['t']:.1f} A{x['A']:+.3%} B{x['B']:+.3%}(t{x['tB']:.1f}) 일수{x['days']} {x['years_pos']}")
