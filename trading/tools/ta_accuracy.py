"""How often are RSI(14) and Bollinger(20, 2) signals right? Data to 2024-06-28 only.
    python tools/ta_accuracy.py DATA_ROOT OUT.json
Signal at the close, entry at the next open, exit at the close 5 / 20 trading days later. Each signal is a fresh
crossing. 'base' = every member stock on the same day; excess is averaged per day and clustered by month."""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patterns as pt  # noqa: E402

COST = {"SP500": .002, "KOSPI": .007, "KOSDAQ": .007}


def job(m):
    x = pd.read_pickle(pt.R / ("snap" if m[0] == "K" else "us") / f"{m}.pkl.xz", compression="xz")
    days = x["bench"].loc[:"2024-06-28"].index
    fr = {k: f.loc[:"2024-06-28"] for k, f in x["frames"].items()}
    g = lambda k: pd.DataFrame({c: f[k] for c, f in fr.items() if len(f)}).reindex(days).astype(float)
    c, o, v = g("close"), g("open"), g("volume")
    ok = (o > 0) & (v > 0)
    c, o = c.where(ok), o.where(ok)
    U = pd.DataFrame(np.asarray(pt.members(m, days, c.columns)), days, c.columns) & c.notna()
    U.loc[days < "2015-01-01"] = False
    d = c.diff()
    rsi = 100 - 100 / (1 + d.clip(lower=0).ewm(alpha=1 / 14, min_periods=60).mean() / (-d.clip(upper=0)).ewm(alpha=1 / 14, min_periods=60).mean())
    ma, sd = c.rolling(20).mean(), c.rolling(20).std(ddof=0)
    up = c > c.rolling(200).mean()
    cross = lambda a: a & ~a.shift(1, fill_value=False)
    S = {"RSI 30 아래로(과매도 매수)": cross(rsi < 30), "RSI 70 위로(과매수)": cross(rsi > 70),
         "밴드 하단 이탈(반등 매수)": cross(c < ma - 2 * sd), "밴드 상단 돌파": cross(c > ma + 2 * sd),
         "RSI<30 + 하단 이탈": cross((rsi < 30) & (c < ma - 2 * sd)), "상승추세 중 하단 이탈": cross(c < ma - 2 * sd) & up}
    out = []
    for H in (5, 20):
        r = (c.shift(-H) / o.shift(-1) - 1).where(U)
        r = r.where(r.abs() < 3)
        base_day = r.mean(axis=1); up_day = (r > 0).where(r.notna()).mean(axis=1)
        for n, s in S.items():
            q = r.where(s); k = q.count(axis=1); a = q.stack().dropna()
            ex = (q.sub(base_day, axis=0)).mean(axis=1).dropna()
            e = (ex - ex.mean()).groupby([ex.index.year, ex.index.month]).sum(); G = len(e)
            t = float(ex.mean() / ((e @ e * G / (G - 1)) ** .5 / len(ex)))
            y = a.index.get_level_values(0) < "2020"
            out.append({"market": m, "signal": n, "H": H, "n": len(a), "up": float((a > 0).mean()), "base_up": float((up_day * k).sum() / k.sum()), "mean": float(a.mean()), "base": float((base_day * k).sum() / k.sum()),
                        "net": float(a.mean() - COST[m]), "netA": float(a[y].mean() - COST[m]), "netB": float(a[~y].mean() - COST[m]), "median": float(a.median()), "excess_day": float(ex.mean()), "t": t})
    return out


if __name__ == "__main__":
    with Pool(3) as p:
        rows = sum(p.map(job, ["SP500", "KOSPI", "KOSDAQ"]), [])
    json.dump(rows, open(sys.argv[2], "w"), ensure_ascii=False, indent=0)
    for z in rows:
        print(f"{z['market']:6} H{z['H']:2} {z['signal']:18} n{z['n']:6} 오름 {z['up']:.1%} (보통 {z['base_up']:.1%}) 평균 {z['mean']:+.2%} (보통 {z['base']:+.2%}) 비용뺀 {z['net']:+.2%} A{z['netA']:+.2%} B{z['netB']:+.2%} 초과/일 {z['excess_day']:+.2%} t{z['t']:.1f}")
