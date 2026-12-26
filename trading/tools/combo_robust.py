"""Is a combination tied to one day or one setting? python tools/combo_robust.py DATA_ROOT SP500|KOSDAQ"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import combo_lab as cl  # noqa: E402

m = sys.argv[2]; dates, codes, o, h, l, c, v, U, cost = cl.load(m); U = U & (dates >= np.datetime64("2015-01-01"))[:, None]; D = pd.DatetimeIndex(dates)
hold = cl.outcomes(o, h, l, c, cost)
cl.EXITS = {f"+{a}/-{b}/{n}일": (a / 100, b / 100, n) for a, b, n in ((5, 10, 10), (4, 8, 10), (6, 10, 10), (5, 7, 10), (5, 10, 7), (3, 10, 10), (5, 5, 10))}; R = cl.outcomes(o, h, l, c, cost)
main_exit = "+5/-10/10일"
def stat(name, s, r, drop=None):
    s = (s & ~s.shift(1, fill_value=False)).to_numpy() & U; y = np.where(s, r, np.nan); y = pd.DataFrame(y, D)
    base = pd.Series(np.nanmean(np.where(U, r, np.nan), 1), D)
    if drop is not None: y = y.drop(drop)
    z = y.stack().dropna(); d = z.index.get_level_values(0); a = d < "2020"; ex = z - base.reindex(d).to_numpy(); g = (z - z.mean()).groupby([d.year, d.month]).sum(); G = len(g)
    print(f"{name:44} n{len(z):5} 승률 {(z > 0).mean():.1%} 순 {z.mean():+.2%} (앞 {z[a].mean():+.2%} 뒤 {z[~a].mean():+.2%}) 초과 {ex.mean():+.2%} t{z.mean() / ((g @ g * G / (G - 1)) ** .5 / len(z)):.1f}"); return y
np.seterr(all="ignore"); import warnings; warnings.simplefilter("ignore")
ma = {n: c.rolling(n).mean() for n in (20, 50, 60, 100, 120, 200)}; sd = c.rolling(20).std(ddof=0); va = v / v.rolling(20).mean().shift(1)
d = c.diff(); rsi = 100 - 100 / (1 + d.clip(lower=0).ewm(alpha=1 / 14, min_periods=60).mean() / (-d.clip(upper=0)).ewm(alpha=1 / 14, min_periods=60).mean())
k = 100 * (c - l.rolling(14).min()) / (h.rolling(14).max() - l.rolling(14).min()); k = k.rolling(3).mean()
if m == "SP500":
    f = lambda w=2., q=.7, a=(20, 60, 120): (ma[a[0]] < ma[a[1]]) & (ma[a[1]] < ma[a[2]]) & (c < ma[20] - w * sd) & (va < q)
    V = {"밴드 1.8배": f(1.8), "밴드 2.2배": f(2.2), "거래량 0.6배": f(q=.6), "거래량 0.8배": f(q=.8), "거래량 1.0배": f(q=1.), "이평 20/50/200": f(a=(20, 50, 200)), "거래량 조건 없음": f(q=99), "이평 조건 없음": (c < ma[20] - 2 * sd) & (va < .7)}
else:
    f = lambda r=30, w=2., q=20: (rsi < r) & (c < ma[20] - w * sd) & (k < q)
    V = {"RSI 25": f(25), "RSI 35": f(35), "밴드 1.8배": f(w=1.8), "밴드 2.2배": f(w=2.2), "스토 15": f(q=15), "스토 25": f(q=25), "스토 조건 없음": f(q=101)}
b = f(); y = stat("기본", b, R[main_exit]); n = y.count(axis=1).sort_values(ascending=False); print("신호 많은 날", {str(i.date()): int(x) for i, x in n.head(5).items()})
stat("가장 몰린 하루 제외", b, R[main_exit], n.index[:1]); stat("가장 몰린 5일 제외", b, R[main_exit], n.index[:5])
for a, s in V.items(): stat(a, s, R[main_exit])
for e, r in R.items(): stat("청산 " + e, b, r)
stat("10일 단순 보유", b, hold["10일 보유"])
