"""Indicator combinations of docs/redesign-2026-12/combo/PLAN.md.
    python tools/combo_lab.py DATA_ROOT OUT.json"""
import itertools
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
EXITS = {"5일 보유": (None, None, 5), "10일 보유": (None, None, 10), "+3/-3": (.03, .03, 10), "+5/-5": (.05, .05, 10),
         "+5/-3": (.05, .03, 10), "+3/-5": (.03, .05, 10), "+5/-10": (.05, .10, 10)}


def load(m):
    if m == "SP500":
        import patterns as pt
        x = pd.read_pickle(pt.R / "us/SP500.pkl.xz", compression="xz")
        days = x["bench"].loc[:"2024-06-28"].index
        g = lambda k: pd.DataFrame({c: f[k] for c, f in x["frames"].items() if len(f)}).reindex(days).astype(float)
        o, h, l, c, v = map(g, ("open", "high", "low", "close", "volume"))
        ok = (o > 0) & (v > 0); o, h, l, c, v = (z.where(ok) for z in (o, h, l, c, v))
        U = np.asarray(pt.members(m, days, c.columns)) & c.notna().to_numpy()
        return days.to_numpy(), list(c.columns), o, h, l, c, v, U, np.full(len(days), .002)
    import hold_lab as hl
    from dtlab import panel
    P = panel.load(Path(sys.argv[1]) / "redesign3/sealed/valid"); D = hl.Data(P); adj = np.asarray(P["adjf"], float)
    U = D.U & (np.asarray(P["market"]) == {"KOSPI": 1, "KOSDAQ": 2}[m]); keep = U.any(0)
    f = lambda k: pd.DataFrame(np.where(D.trd, np.asarray(P[k], float) * adj, np.nan)[:, keep])
    v = pd.DataFrame(np.where(D.trd, np.asarray(P["volume"], float) / adj, np.nan)[:, keep])
    buy = D.can_buy[:, keep]
    o = f("open").where(buy)                                   # cannot buy at the upper limit or while halted
    return D.dates, list(np.asarray(P["codes"])[keep]), o, f("high"), f("low"), f("close"), v, U[:, keep], D.tax + 2 * (.0025 + hl.COM)


def conditions(h, l, c, v):
    ma = {n: c.rolling(n).mean() for n in (5, 20, 60, 120)}
    sd = c.rolling(20).std(ddof=0); lo, up = ma[20] - 2 * sd, ma[20] + 2 * sd; w = 4 * sd / ma[20]
    d = c.diff(); a = 1 / 14
    rsi = 100 - 100 / (1 + d.clip(lower=0).ewm(alpha=a, min_periods=60).mean() / (-d.clip(upper=0)).ewm(alpha=a, min_periods=60).mean())
    mid = lambda n: (h.rolling(n).max() + l.rolling(n).min()) / 2
    te, ki = mid(9), mid(26); sa, sb = ((te + ki) / 2).shift(26), mid(52).shift(26)
    top, bot = np.maximum(sa, sb), np.minimum(sa, sb)
    macd = c.ewm(span=12, min_periods=60).mean() - c.ewm(span=26, min_periods=60).mean(); hist = macd - macd.ewm(span=9).mean()
    k = 100 * (c - l.rolling(14).min()) / (h.rolling(14).max() - l.rolling(14).min()); k = k.rolling(3).mean(); dd = k.rolling(3).mean()
    x = lambda p, q: (p > q) & (p.shift(1) <= (q.shift(1) if hasattr(q, "shift") else q))
    va = v / v.rolling(20).mean().shift(1)
    return {"이평": {"정배열(20>60>120)": (ma[20] > ma[60]) & (ma[60] > ma[120]), "종가>120일선": c > ma[120], "종가<20일선": c < ma[20],
                   "5/20 골든크로스": x(ma[5], ma[20]), "20일선 상향돌파": x(c, ma[20]), "역배열": (ma[20] < ma[60]) & (ma[60] < ma[120])},
            "RSI": {"RSI<30": rsi < 30, "RSI<40": rsi < 40, "RSI 30 회복": x(rsi, 30), "RSI 50~70": (rsi > 50) & (rsi < 70), "RSI>70": rsi > 70},
            "볼린저": {"하단 이탈": c < lo, "하단 회복": x(c, lo), "상단 돌파": c > up, "밴드 폭 축소": w <= w.rolling(120).quantile(.2)},
            "일목": {"구름 위": c > top, "구름 아래": c < bot, "전환>기준": te > ki, "구름 상향돌파": x(c, top)},
            "MACD": {"MACD 골든크로스": x(hist, 0), "MACD 히스토그램 증가": hist > hist.shift(1), "MACD>0": macd > 0},
            "스토캐스틱": {"스토 과매도(<20)": k < 20, "스토 20 이하 골든크로스": x(k, dd) & (k < 25), "스토 과매수(>80)": k > 80},
            "거래량": {"거래량 1.5배": va > 1.5, "거래량 0.7배 이하": va < .7}}


def outcomes(o, h, l, c, cost):
    """Net return of buying the next open, for every exit. NaN when there is no entry or the path is cut off."""
    T, N = c.shape; O, H, L, C = (z.to_numpy() for z in (o, h, l, c)); F = c.ffill().to_numpy(); out = {}
    oo = np.full((T, N), np.nan); oo[:-1] = O[1:]
    raw = {k: z for k, z in (("o", np.where(np.isfinite(C), np.nan_to_num(O, nan=np.nan), np.nan)),)}
    for name, (tp, sl, days) in EXITS.items():
        r = np.full((T, N), np.nan); done = ~np.isfinite(oo)
        for j in range(1, days + 1):
            s = np.full((T, N), np.nan); hi, lw, op, cl = s.copy(), s.copy(), s.copy(), s
            hi[:-j], lw[:-j], op[:-j], cl[:-j] = H[j:], L[j:], raw["o"][j:], F[j:]
            if tp:
                g = np.where(np.isfinite(op), op / oo - 1, np.nan) if j > 1 else np.zeros((T, N))
                for hit, val in ((g <= -sl, g), (g >= tp, g), (lw / oo - 1 <= -sl, -sl), (hi / oo - 1 >= tp, tp)):
                    z = hit & ~done; r[z] = val[z] if isinstance(val, np.ndarray) else val; done |= z
            if j == days:
                z = ~done; r[z] = (cl / oo - 1)[z]
        r[T - 11:] = np.nan; r[np.abs(r) > 3] = np.nan
        ct = np.append(cost[1:], cost[-1])[:, None]
        out[name] = r - ct
    return out


def job(m):
    dates, codes, o, h, l, c, v, U, cost = load(m)
    fam = conditions(h, l, c, v); R = outcomes(o, h, l, c, cost)
    U = U & (dates >= np.datetime64("2015-01-01"))[:, None]; U[0] = False
    ti, ni = np.nonzero(U); yr = dates.astype("datetime64[Y]").astype(int)[ti] + 1970; A = yr < 2020
    now = {(f, k): z.to_numpy()[ti, ni] for f, q in fam.items() for k, z in q.items()}
    was = {(f, k): z.to_numpy()[ti - 1, ni] for f, q in fam.items() for k, z in q.items()}
    net, exc, base = {}, {}, {}
    for e, r in R.items():
        y = r[ti, ni]; ok = np.isfinite(y); cnt = np.bincount(ti[ok], minlength=len(dates))
        day = np.bincount(ti[ok], y[ok], len(dates)) / np.maximum(cnt, 1); wd = np.bincount(ti[ok], y[ok] > 0, len(dates)) / np.maximum(cnt, 1)
        net[e], exc[e], base[e] = y, y - day[ti], wd[ti]
    rows, tried = [], 0
    for size in (2, 3):
        for fs in itertools.combinations(fam, size):
            for ks in itertools.product(*(fam[f] for f in fs)):
                key = list(zip(fs, ks)); a, b = now[key[0]].copy(), was[key[0]].copy()
                for q in key[1:]: a &= now[q]; b &= was[q]
                I = np.flatnonzero(a & ~b); IA = I[A[I]]; tried += len(EXITS)
                if len(IA) < 200 or len(np.unique(ti[IA])) < 100: continue
                for e in EXITS:
                    y = net[e][IA]; g = np.isfinite(y)
                    if g.sum() < 200: continue
                    y, x = y[g], exc[e][IA][g]; ys = [y[yr[IA][g] == k].mean() if (yr[IA][g] == k).any() else -1 for k in range(2015, 2020)]
                    rows.append({"market": m, "rule": " + ".join(ks), "exit": e, "nA": len(y), "winA": (y > 0).mean(), "baseA": base[e][IA][g].mean(), "netA": y.mean(), "exA": x.mean(), "yearsA": int(sum(k > 0 for k in ys)), "I": I})
    good = sorted((r for r in rows if r["netA"] >= .003 and r["exA"] > 0 and r["yearsA"] >= 4), key=lambda r: -r["winA"])[:400]
    for r in good:                                              # second period: computed here, looked at only for the shortlist
        I = r["I"]; J = I[~A[I]]; e = r["exit"]; r["sig"] = set((m + str(i) for i in I[A[I]].tolist())); y = net[e][J]; g = np.isfinite(y)
        r.update(nB=int(g.sum()), winB=(y[g] > 0).mean(), baseB=base[e][J][g].mean(), netB=y[g].mean(), exB=exc[e][J][g].mean())
        K = I[np.isfinite(net[e][I])]
        r["trades"] = [(str(dates[ti[i] + 1])[:10], codes[ni[i]], float(net[e][i]), float(exc[e][i])) for i in K]; del r["I"]
    q = [r["winA"] for r in rows]
    return tried, len(rows), sum(r["netA"] > 0 for r in rows), good


def main():
    with Pool(3) as p: res = p.map(job, ["KOSPI", "KOSDAQ", "SP500"])
    for m, z in zip(("KOSPI", "KOSDAQ", "SP500"), res): print(m, "tried", z[0], "enough trades", z[1], "positive after cost 2015-19", z[2], "pass stage 1", len(z[3]))
    short = []
    for r in sorted((r for z in res for r in z[3]), key=lambda r: -r["winA"]):
        if all(len(r["sig"] & s["sig"]) <= .8 * min(len(r["sig"]), len(s["sig"])) for s in short): short.append(r)
        if len(short) == 20: break
    for r in short:
        del r["sig"]; r["win"] = (r["winA"] * r["nA"] + r["winB"] * r["nB"]) / (r["nA"] + r["nB"]); r["pass2"] = bool(r["netB"] > 0 and r["exB"] > 0)
        print(f"{r['market']:6} {r['exit']:7} {r['rule']:52} | A n{r['nA']:5} 승률 {r['winA']:.1%} (보통 {r['baseA']:.1%}) 순 {r['netA']:+.2%} 초과 {r['exA']:+.2%} | B n{r['nB']:5} 승률 {r['winB']:.1%} (보통 {r['baseB']:.1%}) 순 {r['netB']:+.2%} 초과 {r['exB']:+.2%} {'통과' if r['pass2'] else ''}")
    json.dump(short, open(sys.argv[2], "w"), ensure_ascii=False, default=float)


if __name__ == "__main__":
    main()
