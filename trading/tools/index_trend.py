"""One index rule (docs/redesign-2026-12/holding/prereg-index.md): hold the index in the month after a month-end
close above its 10-month average, else cash.   python tools/index_trend.py KOSPI.pkl.xz KOSDAQ.pkl.xz OUT.json
Needs the `arch` package (bundled S&P 500, Nasdaq and Fama-French data)."""
import json
import sys

import numpy as np
import pandas as pd

COST = 0.001


def monthly(d, w):
    """d: daily open/close. Next month's return from its first open to the following month's first open."""
    g = d.groupby([d.index.year, d.index.month])
    close, op = g["close"].last(), g["open"].first()
    last = pd.Series(d["close"].iloc[-1], index=[0])
    r = np.append(op.to_numpy()[1:], last)/op.to_numpy() - 1             # month i: its first open -> next first open
    sig = (close > close.rolling(w).mean()).to_numpy()                  # known at the end of month i
    return r[w:], sig[w - 1:-1], np.zeros(len(r) - w), list(close.index[w:])


def french(w):
    from arch.data import frenchdata
    f = frenchdata.load() / 100
    r = (f["Mkt-RF"] + f["RF"]).to_numpy()
    p = pd.Series(np.cumprod(1 + r))
    sig = (p > p.rolling(w).mean()).to_numpy()
    return r[w:], sig[w - 1:-1], f["RF"].to_numpy()[w:], [(x.year, x.month) for x in f.index[w:]]


def mdd(x):
    c = np.append(1.0, np.cumprod(1 + x))
    return float((c / np.maximum.accumulate(c) - 1).min())


def evaluate(r, sig, rf, idx):
    pos = sig.astype(int)
    prev, nxt = np.append(0, pos[:-1]), np.append(pos[1:], 0)
    net = np.where(pos == 1, 1 + r, 1 + rf) * (1 - COST * ((pos == 1) & (prev == 0))) * (1 - COST * ((pos == 1) & (nxt == 0))) - 1
    trades, cur = [], None
    for p, q, x in zip(pos, nxt, net):
        if p:
            cur = (cur or 1.0) * (1 + x)
            if not q:
                trades.append(cur - 1); cur = None
    t, n = np.array(trades), len(r)
    cg = lambda x: float(np.prod(1 + x) ** (12 / n) - 1)
    return {"months": n, "from": idx[0], "to": idx[-1], "trades": len(t), "trade_mean": float(t.mean()), "trade_median": float(np.median(t)),
            "win": float((t > 0).mean()), "worst_trade": float(t.min()), "in_market": float(pos.mean()), "total": float(np.prod(1 + net) - 1),
            "cagr": cg(net), "mdd": mdd(net), "hold_cagr": cg(r), "hold_mdd": mdd(r), "hold_total": float(np.prod(1 + r) - 1),
            "blocks": [float(np.prod(1 + x) - 1) for x in np.array_split(net, 4)]}


def main():
    from arch.data import nasdaq, sp500
    low = lambda d: d.rename(columns=str.lower)[["open", "close"]]
    kr = lambda f: pd.read_pickle(f, compression="xz")["bench"].loc[:"2024-06-28", ["open", "close"]].astype(float)
    src = {"SP500": low(sp500.load()), "NASDAQ": low(nasdaq.load()), "KOSPI": kr(sys.argv[1]), "KOSDAQ": kr(sys.argv[2])}
    out = {}
    for w in (10, 8, 12):
        for k in ("FRENCH", *src):
            o = evaluate(*(french(w) if k == "FRENCH" else monthly(src[k], w)))
            o["gates"] = {"I1": o["trade_mean"] >= .01, "I2": o["total"] > 0, "I3": abs(o["mdd"]) <= .7 * abs(o["hold_mdd"])}
            if k == "FRENCH":
                o["gates"]["I4"] = min(o["blocks"]) > 0
            out[f"{k}_{w}"] = o
            print(f"{k:7}{w:3} n{o['trades']:3} mean {o['trade_mean']:+.2%} med {o['trade_median']:+.2%} win {o['win']:.0%} worst {o['worst_trade']:+.1%} in {o['in_market']:.0%} | "
                  f"cagr {o['cagr']:+.2%} mdd {o['mdd']:.1%} | hold {o['hold_cagr']:+.2%} {o['hold_mdd']:.1%} | {o['from']}..{o['to']} fail {[g for g, v in o['gates'].items() if not v]}")
    json.dump(out, open(sys.argv[3], "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
