"""Long-term mixes in KRW, monthly to 2024-06. docs/redesign-2026-12/longterm/CHECK.md   python tools/longterm_mix.py"""
import json
import time

import numpy as np
import pandas as pd
import yfinance as yf

END = "2024-06-29"


def px(t, col="Adj Close"):
    d = yf.Ticker(t).history(start="2004-11-01", end=END, auto_adjust=False)
    d.index = pd.to_datetime(d.index.strftime("%Y-%m-%d")); time.sleep(1)
    print(t, len(d), d.index[0].date(), d.index[-1].date())
    return d[col].groupby([d.index.year, d.index.month]).last()


fx = px("KRW=X", "Close"); us, bond, gold = (px(t) * fx for t in ("SPY", "IEF", "GLD"))
k2, ki = px("069500.KS").pct_change(), px("^KS11", "Close").pct_change()
R = pd.DataFrame({"us": us.pct_change(), "kr": k2.reindex(ki.index).fillna(ki), "bond": bond.pct_change(), "gold": gold.pct_change()}).loc[(2005, 1):]
assert R.notna().all().all() and R.index[-1] == (2024, 6), R[R.isna().any(axis=1)]
MIX = {"A 미국100": (1, 0, 0, 0), "B 미국80 한국20": (.8, .2, 0, 0), "C 60/10/20/10": (.6, .1, .2, .1), "D 40/10/35/15": (.4, .1, .35, .15), "E 한국100": (0, 1, 0, 0)}
out = {"assets_cagr": {c: float((1 + R[c]).prod() ** (12 / len(R)) - 1) for c in R}, "months": len(R)}
for name, w in MIX.items():
    w = np.array(w); h = w.copy(); r = []
    for (y, m), x in zip(R.index, R.to_numpy()):
        c = 0
        if m == 1:
            v = h.sum(); c = .001 * np.abs(h / v - w).sum(); h = w * v * (1 - c)
        b = h.sum(); h = h * (1 + x) * (1 - .001 / 12); r.append(h.sum() / b * (1 - c) - 1)
    r = np.array(r); e = np.cumprod(1 + r); full = np.r_[1, e]; dd = full / np.maximum.accumulate(full) - 1
    longest = cur = 0
    for z in dd: cur = cur + 1 if z < 0 else 0; longest = max(longest, cur)
    o = {"cagr": e[-1] ** (12 / len(r)) - 1, "mdd": dd.min(), "underwater_months": longest, "still_under": bool(dd[-1] < 0), "worst12m": min(full[i + 12] / full[i] - 1 for i in range(len(r) - 11)),
         "saving_multiple_all": sum(full[-1] / full[i] for i in range(len(r))) / len(r)}
    for n in (5, 10):
        q = np.array([(full[i + 12 * n] / full[i]) ** (1 / n) - 1 for i in range(len(r) - 12 * n + 1)])
        s = np.array([np.mean(full[i + 12 * n] / full[i:i + 12 * n]) for i in range(len(r) - 12 * n + 1)])
        o[f"y{n}"] = {"windows": len(q), "min": q.min(), "median": np.median(q), "loss_share": (q < 0).mean(), "save_min": s.min(), "save_median": np.median(s), "save_loss_share": (s < 1).mean()}
    out[name] = o
print("RESULT_JSON"); print(json.dumps(out, ensure_ascii=False, default=float))
