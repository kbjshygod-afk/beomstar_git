"""Which patterns repeat in each market? One fixed list, the same for all markets, data to 2024-06-28 only.
    python tools/patterns.py DATA_DIR OUT.json      (DATA_DIR: snap/, us/, cm/)
A pattern repeats when its sign is the same in 2015-2019 and in 2020-2024H1, |t| >= 1.5 in both, and it survives a
5% false-discovery limit over all tests. Every signal day counts once; errors are clustered by month (averaging monthly means would
hide the losses of months with many signals)."""
import json
import sys
import warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")
END, A0, B0 = "2024-06-28", "2015-01-01", "2020-01-01"
HOLD = (1, 3, 5, 10, 20)
COST = {"KOSPI": .0070, "KOSDAQ": .0070, "SP500": .0020, "NDX100": .0020, "CRYPTO": .0030}      # stocks, round trip
R = Path(sys.argv[1])


def est(s):
    """Mean over days (every day counts once) and its t value with errors clustered by month."""
    n = len(s)
    if n < 10:
        return 0.0, 0.0
    mu = float(s.mean())
    e = (s - mu).groupby([s.index.year, s.index.month]).sum().to_numpy()
    g = len(e)
    se = (e @ e * g / max(g - 1, 1)) ** .5 / n
    return mu, float(mu / se) if se > 0 else 0.0


def judge(day, val):
    """val: one number per day (NaN when the pattern is absent)."""
    s = pd.Series(val, day).loc[A0:END].dropna()
    y = s.groupby(s.index.year).mean()
    (m, t), (a, ta), (b, tb) = est(s), est(s[s.index < B0]), est(s[s.index >= B0])
    return {"days": len(s), "mean": m, "t": t, "A": a, "tA": ta, "B": b, "tB": tb, "years_pos": f"{int((y > 0).sum())}/{len(y)}"}


def index_patterns(name, d):
    c, o = d["close"], d["open"]
    r = c / c.shift(1) - 1
    day = d.index
    out = []
    base = r.expanding(250).mean().shift(1)                       # the usual day, known beforehand
    def add(p, mask, h=0, val=None):
        v = val if val is not None else (r - base if h == 0 else (c.shift(-h) / c - 1) - base * h)
        raw = r if h == 0 else c.shift(-h) / c - 1
        j = judge(day, np.where(mask, v, np.nan))
        k = pd.Series(np.where(mask, raw if val is None else val, np.nan), day).loc[A0:END]
        out.append({"market": name, "kind": "index", "pattern": p, "hold": max(h, 1), "raw": float(k.mean()), **j})
    if (o != c).any():
        add("밤사이(종가→시가)", np.ones(len(d), bool), val=(o / c.shift(1) - 1).to_numpy())
        add("장중(시가→종가)", np.ones(len(d), bool), val=(c / o - 1).to_numpy())
    for w, n in enumerate("월화수목금" + ("토일" if name in ("BTC", "ETH") else "")):
        add(f"{n}요일", day.dayofweek == w)
    pm = pd.Series(day.to_period("M"), day)
    k1 = pm.groupby(pm).cumcount().to_numpy(); k2 = pm.groupby(pm).cumcount(ascending=False).to_numpy()
    add("월말 1일+월초 3일", (k1 < 3) | (k2 < 1))
    add("11~4월", np.isin(day.month, (11, 12, 1, 2, 3, 4)))
    sd = r.rolling(60).std().shift(1)
    ma = c.rolling(200).mean()
    add("전일 200일선 위", (c > ma).shift(1, fill_value=False).to_numpy())
    add("전일 200일선 아래", (c < ma).shift(1, fill_value=False).to_numpy())
    for h in (1, 5, 10):
        add("하루 −2σ 급락 뒤", (r < -2 * sd).to_numpy(), h)
        add("하루 +2σ 급등 뒤", (r > 2 * sd).to_numpy(), h)
        add("3일 연속 하락 뒤", ((r < 0) & (r.shift(1) < 0) & (r.shift(2) < 0)).to_numpy(), h)
        add("5일 −2.5σ 하락 뒤", (c / c.shift(5) - 1 < -2.5 * sd * 5 ** .5).to_numpy(), h)
        add("250일 신고가 뒤", (c >= c.rolling(250).max()).to_numpy(), h)
    return out


def members(name, days, cols):
    f = {"KOSPI": R / "snap/KOSPI_membership.csv.gz", "KOSDAQ": R / "snap/KOSDAQ_membership.csv.gz", "SP500": R / "us/SP500_membership.csv"}.get(name)
    if f is None:
        return np.ones((len(days), len(cols)), bool)
    m = pd.read_csv(f); m.columns = ["date", "codes"] + list(m.columns[2:])
    m["date"] = pd.to_datetime(m["date"]); m = m[m.date <= END].drop_duplicates("date", keep="last").set_index("date").sort_index()
    ix = {str(c).split(".K")[0].replace(".", "-"): i for i, c in enumerate(cols)}
    u = np.zeros((len(m), len(cols)), bool)
    for i, s in enumerate(m["codes"]):
        for x in str(s).split(","):
            j = ix.get(x.strip().replace(".", "-"))
            if j is not None:
                u[i, j] = True
    pos = m.index.searchsorted(days, "right") - 1
    return np.where(pos[:, None] >= 0, u[np.maximum(pos, 0)], False)


def stock_patterns(name, fr, days):
    g = lambda k: pd.DataFrame({c: f[k] for c, f in fr.items()}).reindex(days).astype(float)
    c, o, h, l, v = (g(k) for k in ("close", "open", "high", "low", "volume"))
    bad = (o <= 0) | (v <= 0) | o.isna()
    o = o.mask(bad); c = c.mask(c <= 0)
    r = c / c.shift(1) - 1
    lim = .31 if name in ("KOSPI", "KOSDAQ") else 1.0
    U = pd.DataFrame(members(name, days, list(c.columns)), days, c.columns) & c.notna() & ~bad & (c.notna().rolling(250).sum() >= 200) & ~(r.abs() > lim).rolling(20).max().fillna(0).astype(bool)
    av = v.rolling(20).mean().shift(1)
    r5, up = c / c.shift(5) - 1, c > c.rolling(200, min_periods=150).mean()
    rk = lambda x: x.where(U).rank(axis=1, pct=True)
    vol = r.rolling(20).std()
    down3 = (r < 0) & (r.shift(1) < 0) & (r.shift(2) < 0)
    big = .07 if name != "SP500" else .05
    P = {"20일 신고가+거래량 2배": (c > h.rolling(20).max().shift(1)) & (v > 2 * av),
         "250일 신고가": c >= c.rolling(250, min_periods=200).max(),
         "20일 신저가 이탈": c < l.rolling(20).min().shift(1),
         f"하루 급락(−{big:.0%})": r <= -big, f"하루 급등(+{big:.0%})": r >= big,
         "갭상승 3% 뒤 양봉": (o / c.shift(1) - 1 >= .03) & (c > o),
         "상승추세 속 3일 연속 하락": down3 & up,
         "1주 수익률 하위 10%": rk(r5) <= .1, "1주 수익률 상위 10%": rk(r5) > .9,
         "12-1개월 강한 상위 10%": rk(c.shift(21) / c.shift(252) - 1) > .9,
         "변동성 수축(자기 1년 하위 10%)": vol <= vol.rolling(250, min_periods=200).quantile(.1),
         "변동성 낮은 10%": rk(vol) <= .1,
         "고가 마감+거래량 3배": ((c - l) >= .8 * (h - l)) & (v > 3 * av) & (r > 0)}
    out = []
    buy = o.shift(-1)
    for hd in HOLD:
        fw = (c.ffill(limit=20).shift(-hd) / buy - 1).where(U)
        fw = fw.clip(upper=3)
        b = fw.mean(axis=1)
        for p, m in P.items():
            x = fw.where(m & U)
            net = x.mean(axis=1) - COST[name]
            q = x.loc[A0:END].stack().dropna()
            out.append({"market": name, "kind": "stock", "pattern": p, "hold": hd, "n": len(q), "raw": float(q.mean()), "net": float(q.mean() - COST[name]), "win_net": float((q > COST[name]).mean()),
                        "hit5": float((q >= .05).mean()), "net_days": judge(days, net.to_numpy()), "market_same_days": float(b.where(x.notna().any(axis=1)).loc[A0:END].mean()),
                        **judge(days, (x.mean(axis=1) - b).to_numpy())})
    return out


def job(m):
    if m == "CRYPTO":
        fr = {}
        for f in sorted((R / "cm").glob("*.csv")):
            try:
                x = pd.read_csv(f, usecols=["time", "PriceUSD"], parse_dates=["time"]).dropna().set_index("time")["PriceUSD"].loc["2014":END]
            except ValueError:
                continue
            fr[f.stem.upper()] = pd.DataFrame({"open": x, "close": x})
        return sum((index_patterns(k, fr[k]) for k in ("BTC", "ETH") if k in fr), [])
    x = pd.read_pickle(R / ("snap" if m[0] == "K" else "us") / f"{m}.pkl.xz", compression="xz")
    b = x["bench"].loc[:END].astype(float)
    return index_patterns(m, b) + stock_patterns(m, {k: f.loc[:END] for k, f in x["frames"].items() if len(f.loc[:END])}, b.index)


def main():
    with Pool(4) as p:
        rows = sum(p.map(job, ["SP500", "KOSDAQ", "KOSPI", "NDX100", "CRYPTO"], chunksize=1), [])
    pv = np.array([2 * stats.norm.sf(abs(x["t"])) for x in rows])
    o = np.argsort(pv); k = np.flatnonzero(pv[o] <= .05 * np.arange(1, len(pv) + 1) / len(pv))
    cut = pv[o][k[-1]] if len(k) else 0
    for x, q in zip(rows, pv):
        x["fdr"] = bool(q <= cut); x["repeats"] = bool(q <= cut and x["A"] * x["B"] > 0 and min(abs(x["tA"]), abs(x["tB"])) >= 1.5)
    json.dump(rows, open(sys.argv[2], "w"), ensure_ascii=False, indent=0)
    print("tests", len(rows), "pass FDR", sum(x["fdr"] for x in rows), "repeat", sum(x["repeats"] for x in rows))
    for x in sorted([x for x in rows if x["repeats"]], key=lambda x: (x["market"], x["kind"], x["pattern"], x["hold"])):
        e = f" n{x['n']} net{x['net']:+.2%} 승{x['win_net']:.0%} 5%+{x['hit5']:.0%} netB{x['net_days']['B']:+.2%}" if x["kind"] == "stock" else ""
        print(f"{x['market']:7}{x['pattern']} {x['hold']}일 raw{x['raw']:+.2%} 차이{x['mean']:+.2%} t{x['t']:.1f} A{x['A']:+.2%}({x['tA']:.1f}) B{x['B']:+.2%}({x['tB']:.1f}) {x['years_pos']}{e}")


if __name__ == "__main__":
    main()
