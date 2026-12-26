"""Official index closes (KOSPI, KOSDAQ) aligned to a panel's dates, saved as ix1.npy / ix2.npy.

    python -m dtlab.index --panel PANEL_DIR --snap SNAP_DIR [--extra KOSPI=file.csv KOSDAQ=file.csv]

SNAP_DIR holds the swing engine's data snapshots (KOSPI.pkl.xz, KOSDAQ.pkl.xz; key 'bench' = the index
bars). `--extra` adds later closes from a csv with columns date, benchmark_close (the swing engine's
equity.csv). Only dates inside the panel are used, so a panel cut at a date never receives later index
values. A panel day without an index value is filled by chaining the panel's own cap-weighted market
return (feat.Feat.mkt_ret), and the number of such days is printed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import feat, panel

MARKETS = {"KOSPI": 1, "KOSDAQ": 2}


def aligned(dates: np.ndarray, close: pd.Series, proxy_ret: np.ndarray) -> tuple[np.ndarray, int]:
    s = close[~close.index.duplicated(keep="last")].sort_index()
    v = np.array(s.reindex(pd.DatetimeIndex(dates)).to_numpy(float), copy=True)
    filled = 0
    if np.isnan(v[0]):
        first = int(np.argmax(~np.isnan(v)))
        for t in range(first - 1, -1, -1):            # back-fill the head with the proxy
            v[t] = v[t + 1] / (1 + proxy_ret[t + 1])
            filled += 1
    for t in range(1, len(v)):
        if np.isnan(v[t]):
            v[t] = v[t - 1] * (1 + proxy_ret[t])
            filled += 1
    return v, filled


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panel", required=True)
    ap.add_argument("--snap", required=True)
    ap.add_argument("--extra", nargs="*", default=[])
    a = ap.parse_args(argv)
    P = panel.load(a.panel)
    F = feat.Feat(P)
    dates = np.asarray(P["dates"])
    extra = dict(x.split("=", 1) for x in a.extra)
    for name, m in MARKETS.items():
        b = pd.read_pickle(Path(a.snap) / f"{name}.pkl.xz", compression="xz")["bench"]["close"].astype(float)
        b.index = pd.to_datetime(b.index)
        if name in extra:
            e = pd.read_csv(extra[name], parse_dates=["date"]).set_index("date")["benchmark_close"].astype(float)
            b = pd.concat([b, e[e.index > b.index.max()]])
        b = b[b.index <= pd.Timestamp(dates[-1])]
        v, filled = aligned(dates, b, F.mkt_ret(m, "cap"))
        np.save(Path(a.panel) / f"ix{m}.npy", v)
        r = v[1:] / v[:-1] - 1
        c = float(np.corrcoef(r, F.mkt_ret(m, "cap")[1:])[0, 1])
        print(f"{name}: {len(v)} days, {filled} filled from the panel proxy, last {v[-1]:.2f} on {dates[-1]}, "
              f"daily-return correlation with the panel proxy {c:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
