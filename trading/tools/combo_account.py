"""The KOSDAQ candidate in one account with at most 10 (or 20) stocks, lowest RSI first. python tools/combo_account.py DATA_ROOT OUT.json"""
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import combo_lab as cl  # noqa: E402

warnings.simplefilter("ignore"); np.seterr(all="ignore")
dates, codes, o, h, l, c, v, U, cost = cl.load("KOSDAQ"); O, H, L, C = (z.to_numpy() for z in (o, h, l, c)); F = c.ffill().to_numpy(); T = len(dates); Y = pd.DatetimeIndex(dates)
sd = c.rolling(20).std(ddof=0); d = c.diff(); rsi = 100 - 100 / (1 + d.clip(lower=0).ewm(alpha=1 / 14, min_periods=60).mean() / (-d.clip(upper=0)).ewm(alpha=1 / 14, min_periods=60).mean())
k = (100 * (c - l.rolling(14).min()) / (h.rolling(14).max() - l.rolling(14).min())).rolling(3).mean()
b = (rsi < 30) & (c < c.rolling(20).mean() - 2 * sd) & (k < 20); sig = (b & ~b.shift(1, fill_value=False)).to_numpy() & U; RS = rsi.to_numpy(); s0 = int(np.searchsorted(dates, np.datetime64("2015-01-01"))); out = []


def run(tp, sl, days, slots, mult=1.):
    cash, pos, eq, tr = 1., {}, [], []
    for t in range(s0, T):
        ct = cost[t] * mult
        for j in list(pos):                                           # sells; proceeds are free the next day
            e, bp, amt = pos[j]; px = None
            if np.isfinite(C[t, j]):
                if t > e and tp and np.isfinite(O[t, j]) and not bp * (1 - sl) < O[t, j] < bp * (1 + tp): px = O[t, j]
                elif tp and L[t, j] <= bp * (1 - sl): px = bp * (1 - sl)
                elif tp and H[t, j] >= bp * (1 + tp): px = bp * (1 + tp)
                elif t - e >= days - 1: px = C[t, j]
            elif t - e > 40: px = F[t, j] * .7                        # halted for good
            if px is not None: pos[j] = (e, bp, amt, px / bp - ct)
        new = [j for j in np.flatnonzero(sig[t - 1] & np.isfinite(O[t])) if j not in pos]; val = cash + sum(p[2] * F[t - 1, j] / p[1] if p[0] < t else p[2] for j, p in pos.items())
        for j in sorted(new, key=lambda j: RS[t - 1, j])[:max(0, slots - len(pos))]:
            a = min(val / slots, cash)
            if a < val / slots * .2: break
            cash -= a; bp = O[t, j]; px = None
            if tp and L[t, j] <= bp * (1 - sl): px = bp * (1 - sl)
            elif tp and H[t, j] >= bp * (1 + tp): px = bp * (1 + tp)
            pos[j] = (t, bp, a) if px is None else (t, bp, a, px / bp - ct)
        for j in [j for j, p in pos.items() if len(p) == 4]:
            p = pos.pop(j); cash += p[2] * p[3]; tr.append((dates[p[0]], codes[j], p[3] - 1))
        eq.append(cash + sum(p[2] * F[t, j] / p[1] for j, p in pos.items()))
    q = pd.Series(eq, Y[s0:]); x = pd.DataFrame(tr, columns=["d", "k", "net"]); g = lambda s: (s.iloc[-1] / s.iloc[0]) ** (252 / len(s)) - 1; y = q.resample("YE").last(); y = y / y.shift(1).fillna(1) - 1
    top = x.groupby("k").net.sum().nlargest(5).index
    z = {"exit": f"+{tp:.0%}/-{sl:.0%}" if tp else f"{days}일 보유", "slots": slots, "cost_x": mult, "n": len(x), "win": (x.net > 0).mean(), "net": x.net.mean(), "ex5": x[~x.k.isin(top)].net.mean(), "worst": x.net.min(), "cagr": g(q), "cagrA": g(q[:"2019"]), "cagrB": g(q["2020":]), "mdd": (q / q.cummax() - 1).min(), "years": {i.year: round(float(a), 3) for i, a in y.items()}}
    out.append(z); print(json.dumps(z, ensure_ascii=False, default=lambda a: round(float(a), 4)))


for a in ((.05, .10, 10), (None, None, 10)):
    for n in (10, 20): run(*a, n)
    run(*a, 10, 2.)
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1, default=float)
sub = lambda i: np.nanmean(np.where(U[i], C[i] / C[i - 1] - 1, np.nan)); m = np.cumprod([1 + np.nan_to_num(sub(i)) for i in range(s0, T)]); m = pd.Series(m, Y[s0:]); print("코스닥 바닥 기준 전 종목 동일가중(비용 없음) CAGR", round(m.iloc[-1] ** (252 / len(m)) - 1, 4), "MDD", round((m / m.cummax() - 1).min(), 3))
