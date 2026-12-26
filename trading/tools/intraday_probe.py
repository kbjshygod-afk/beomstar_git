"""Intraday timing probe (research only; nothing here reads or writes the ledger, rules or signals).

Daily bars cannot answer two questions of the fill model in dtlab/SPEC.md:
  1. After a buy in the opening auction, a target sell order can only be sent once the fill is known.
     How often does the day's high reach the target ONLY before the sell order rests in the book?
  2. A closing-auction buy needs its signal at about 15:20. How far is the 15:19 price from the
     closing-auction price?
This tool downloads Yahoo 1-minute (about 30 days) and 5-minute (about 60 days) bars of liquid
Korean stocks and writes one row per (code, session) of price RATIOS and volume shares only (no raw
prices):

    python tools/intraday_probe.py --data DATA --out OUT [--codes tools/intraday_codes.txt] [--limit N]

--data is accepted for the research workflow's calling convention and is not read.
"""
import argparse
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

TAUS = {"1m": (0, 1, 2, 3, 5, 10, 15, 30, 60), "5m": (0, 5, 10, 15, 30, 60)}
OPEN_MIN, AUCTION_MIN, CLOSE_MIN = 9 * 60, 15 * 60 + 20, 15 * 60 + 35


def download(symbols, tries=4, **kw):
    import yfinance as yf
    last = None
    for k in range(tries):
        try:
            df = yf.download(tickers=symbols, group_by="ticker", auto_adjust=False, progress=False, threads=True, **kw)
            if df is not None and len(df):
                return df
        except Exception as e:  # noqa: BLE001 - Yahoo throttles now and then
            last = e
        time.sleep(15 * (k + 1))
    print(f"  download failed for {len(symbols)} symbols: {last}", flush=True)
    return None


def sessions(bars: pd.DataFrame, interval: str):
    """Rows of ratios for one symbol. `bars`: Open High Low Close Volume, tz-aware index."""
    bars = bars.dropna(subset=["Open", "High", "Low", "Close"])
    if bars.empty:
        return []
    idx = bars.index.tz_convert("Asia/Seoul") if bars.index.tz is not None else bars.index.tz_localize("UTC").tz_convert("Asia/Seoul")
    bars = bars.set_axis(idx)
    minute = idx.hour * 60 + idx.minute
    bars = bars[(minute >= OPEN_MIN) & (minute <= CLOSE_MIN)]
    out, prev_close = [], None
    for day, g in bars.groupby(bars.index.date):
        m = np.asarray(g.index.hour * 60 + g.index.minute) - OPEN_MIN
        o, h, lo, c, v = (g[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "Volume"))
        if len(g) < 20 or not np.isfinite(o[0]) or o[0] <= 0:
            prev_close = c[-1] if len(g) else prev_close
            continue
        op = o[0]
        cont = m < (AUCTION_MIN - OPEN_MIN)                 # continuous session, before the closing auction
        row = {"date": str(day), "interval": interval, "bars": int(len(g)), "first_min": int(m[0]), "last_min": int(m[-1]),
               "gap": (op / prev_close - 1) if prev_close else np.nan,
               "r1519": (c[cont][-1] / prev_close - 1) if (prev_close and cont.any()) else np.nan,
               "rclose": (c[-1] / prev_close - 1) if prev_close else np.nan,
               "lo": lo.min() / op, "cl": c[-1] / op, "p1519": (c[cont][-1] / op) if cont.any() else np.nan,
               "amount": float(np.nansum(c * v)), "vol": float(np.nansum(v)),
               "v_first": float(v[0] / v.sum()) if v.sum() > 0 else np.nan,
               "v_last": float(v[~cont].sum() / v.sum()) if v.sum() > 0 else np.nan,
               "hi_first_bar": h[0] / op, "lo_first_bar": lo[0] / op}
        for tau in TAUS[interval]:
            k = m >= tau
            row[f"hi{tau}"] = (h[k].max() / op) if k.any() else np.nan
            row[f"lo{tau}"] = (lo[k].min() / op) if k.any() else np.nan
        # the high of the continuous session after tau, and separately the closing-auction price
        row["hi_cont"] = (h[cont].max() / op) if cont.any() else np.nan
        out.append(row)
        prev_close = c[-1]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--codes", default=str(Path(__file__).with_name("intraday_codes.txt")))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--chunk", type=int, default=40)
    a = ap.parse_args()
    syms = [s for s in Path(a.codes).read_text().split() if s and not s.startswith("#")]
    if a.limit:
        syms = syms[: a.limit]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    # 1-minute bars: at most 7 days a request, inside the last 30 days. 5-minute bars: 60 days.
    plans = [("5m", {"period": "60d", "interval": "5m"})]
    for k in range(4):
        end = now - timedelta(days=7 * k) + timedelta(days=1 if k == 0 else 0)
        start = now - timedelta(days=7 * (k + 1))
        if (now - start).days > 29:
            start = now - timedelta(days=29)
        plans.append(("1m", {"start": start.strftime("%Y-%m-%d"), "end": end.strftime("%Y-%m-%d"), "interval": "1m"}))
    rows, stats = [], {}
    for interval, kw in plans:
        tag = f"{interval} {kw.get('period') or kw.get('start') + '..' + kw.get('end')}"
        got = 0
        for i in range(0, len(syms), a.chunk):
            chunk = syms[i:i + a.chunk]
            df = download(chunk, **kw)
            if df is None:
                continue
            for s in chunk:
                try:
                    sub = df[s] if isinstance(df.columns, pd.MultiIndex) else df
                except KeyError:
                    continue
                rs = sessions(sub, interval)
                for r in rs:
                    r["code"] = s
                rows.extend(rs)
                got += bool(rs)
            print(f"{tag}: {min(i + a.chunk, len(syms))}/{len(syms)} symbols, {len(rows)} rows", flush=True)
            time.sleep(1.0)
        stats[tag] = got
    res = pd.DataFrame(rows)
    if res.empty:
        print("no data", flush=True)
        sys.exit(1)
    res = res.drop_duplicates(subset=["code", "date", "interval"], keep="last")
    num = res.select_dtypes("float").columns
    res[num] = res[num].round(5)
    res.to_csv(out / "intraday_probe.csv.gz", index=False, compression="gzip")
    print(f"rows {len(res)}; symbols with data {stats}; sessions by interval:", flush=True)
    print(res.groupby("interval").agg(codes=("code", "nunique"), days=("date", "nunique"), rows=("date", "size")).to_string(), flush=True)
    report(res, daily_bars(syms, a.chunk))


def daily_bars(syms, chunk):
    """Official daily bars (the close is the closing-auction price, which the intraday bars lack)."""
    rows = []
    for i in range(0, len(syms), chunk):
        part = syms[i:i + chunk]
        df = download(part, period="4mo", interval="1d")
        if df is None:
            continue
        for s in part:
            try:
                sub = (df[s] if isinstance(df.columns, pd.MultiIndex) else df).dropna(subset=["Close"])
            except KeyError:
                continue
            if sub.empty:
                continue
            d = pd.DataFrame({"code": s, "date": [str(x.date()) for x in sub.index], "d_open": sub["Open"].to_numpy(float),
                              "d_high": sub["High"].to_numpy(float), "d_close": sub["Close"].to_numpy(float),
                              "d_vol": sub["Volume"].to_numpy(float)})
            d["d_prev"] = d["d_close"].shift(1)
            rows.append(d)
        time.sleep(1.0)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def q(x, ps=(.01, .05, .25, .5, .75, .95, .99)):
    x = pd.Series(x).dropna()
    return f"n {len(x)}, mean {x.mean():+.5f}, sd {x.std():.5f}, mean abs {x.abs().mean():.5f}, " + \
        ", ".join(f"p{int(p * 100):02d} {x.quantile(p):+.4f}" for p in ps) if len(x) else "n 0"


def report(res, daily):
    """Aggregates for the log (the run artifact holds the rows)."""
    pd.set_option("display.width", 250)
    for interval, g in res.groupby("interval"):
        g = g[(g["first_min"] <= (0 if interval == "5m" else 1)) & (g["amount"] >= 3e9)]
        print(f"== {interval}: {len(g)} sessions of {g['code'].nunique()} codes on {g['date'].nunique()} days "
              f"({g['date'].min()}..{g['date'].max()}), traded value >= 3bn, first trade in the first bar", flush=True)
        for name, sub in (("all", g), ("value < 10bn", g[g["amount"] < 1e10]), ("value >= 10bn", g[g["amount"] >= 1e10]),
                          ("gap <= -2%", g[g["gap"] <= -0.02]), ("gap <= -4%", g[g["gap"] <= -0.04]), ("gap >= +2%", g[g["gap"] >= 0.02])):
            for lv in (1.02, 1.03, 1.04, 1.05):
                hit = sub[sub["hi0"] >= lv]
                if len(hit) < 30:
                    continue
                line = ", ".join(f"{t}m {1 - (hit[f'hi{t}'] >= lv).mean():.4f}" for t in TAUS[interval][1:])
                print(f"  [{name}] high >= open+{round((lv - 1) * 100)}%: {len(hit)} of {len(sub)} sessions; reached ONLY before -> {line}", flush=True)
        print(f"  share of the day's volume in the first bar: {q(g['v_first'], (.1, .25, .5, .75, .9))}", flush=True)
        print(f"     value < 10bn: {q(g[g['amount'] < 1e10]['v_first'], (.1, .25, .5, .75, .9))}", flush=True)
        print(f"  last bar minute counts (minutes after 09:00): {g['last_min'].value_counts().head(5).to_dict()}", flush=True)
        if daily.empty:
            continue
        m = g.merge(daily, on=["code", "date"], how="inner")
        m = m[(m["d_open"] > 0) & (m["d_prev"] > 0)]
        px1519 = m["p1519"] * m["d_open"]                    # ratios are to the intraday open; rescale with the official open
        m["auc"] = m["d_close"] / px1519 - 1                 # move from the last price before 15:20 to the official close
        m["r_1519"] = px1519 / m["d_prev"] - 1
        m["r_cl"] = m["d_close"] / m["d_prev"] - 1
        ok = (m["auc"].abs() < 0.15) & ((m["hi0"] * m["d_open"]) <= m["d_high"] * 1.003)
        print(f"  merged with daily bars: {len(m)} sessions, {int(ok.sum())} consistent; daily high above the intraday high by > 0.3%: "
              f"{((m['d_high'] > m['hi0'] * m['d_open'] * 1.003)).mean():.4f}", flush=True)
        m = m[ok]
        print(f"  closing-auction move (official close / last price before 15:20 - 1): {q(m['auc'])}", flush=True)
        for lo, hi in ((-1, -0.10), (-0.10, -0.05), (-0.05, -0.02), (-0.02, 0.02), (0.02, 0.05), (0.05, 0.10), (0.10, 1)):
            b = m[(m["r_1519"] > lo) & (m["r_1519"] <= hi)]
            if len(b) >= 20:
                print(f"     day's change at 15:19 in ({lo:+.2f}, {hi:+.2f}]: {q(b['auc'], (.05, .5, .95))}", flush=True)
        for thr in (-0.10, -0.07, -0.05, -0.03):
            a1, a2 = m["r_1519"] <= thr, m["r_cl"] <= thr
            if a1.sum() >= 20:
                print(f"     signal 'down {abs(thr):.0%} or more': at 15:19 {int(a1.sum())}, at the close {int(a2.sum())}, both {int((a1 & a2).sum())} "
                      f"(kept {(a1 & a2).sum() / a1.sum():.3f}, missed {((~a1) & a2).sum() / max(a2.sum(), 1):.3f})", flush=True)
        for thr in (0.05, 0.10, 0.15):
            a1, a2 = m["r_1519"] >= thr, m["r_cl"] >= thr
            if a1.sum() >= 20:
                print(f"     signal 'up {thr:.0%} or more': at 15:19 {int(a1.sum())}, at the close {int(a2.sum())}, both {int((a1 & a2).sum())} "
                      f"(kept {(a1 & a2).sum() / a1.sum():.3f}, missed {((~a1) & a2).sum() / max(a2.sum(), 1):.3f})", flush=True)
        vshare = 1 - m["vol"] / m["d_vol"].where(m["d_vol"] > 0)
        print(f"  share of the day's volume not in the intraday bars (closing auction and after): {q(vshare, (.1, .25, .5, .75, .9))}", flush=True)


if __name__ == "__main__":
    main()
