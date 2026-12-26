"""Method 3 of docs/redesign-2026-12/methods: buy the open after a filing, sell the close H days later.
    python tools/m3_filings.py PANEL list.jsonl OUT.json      (--check runs on made-up filings instead)"""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hold_lab as hl  # noqa: E402
from dtlab import panel  # noqa: E402
from m4_trend import report  # noqa: E402

KINDS = {"자사주": (r"자기주식취득", r"결과|해지|자회사"), "무상증자": (r"무상증자결정", r"유무상|자회사"),
         "공급계약": (r"단일판매.*체결", r"해지|자회사"), "주식소각": (r"주식소각결정", r"자회사")}


def kind(name):
    if name.startswith("["):
        return None
    n = re.sub(r"\s", "", name)
    return next((k for k, (y, no) in KINDS.items() if re.search(y, n) and not re.search(no, n)), None)


EXITS = {}


def exits(D, x):
    """Sale price and row for every stock at the close of row x. Halted: next open within 20 days, else -30%."""
    if x not in EXITS:
        px, q = D.ac[x] * np.where(D.trd[x], 1, .7), np.full(D.ac.shape[1], x)
        late = np.isfinite(D.ao[x + 1:x + 21])
        if len(late):
            j = np.flatnonzero(~D.trd[x] & late.any(axis=0)); q[j] = x + 1 + late[:, j].argmax(axis=0); px[j] = D.ao[q[j], j]
        EXITS[x] = px, q
    return EXITS[x]


def trades(D, ev, H):
    """ev: (filing date, column). Entry = open of the first trading day AFTER the filing date. The comparison is
    the mean of every stock of the same day's universe, bought and sold the same way at the same cost."""
    out, busy, T, any_ = [], {}, len(D.dates), {}
    for day, n in sorted(ev):
        e = int(np.searchsorted(D.dates, np.datetime64(day), side="right")); s = e - 1
        if s < 1 or e + H - 1 >= T or not D.U[s, n] or not D.can_buy[e, n] or busy.get(n, -1) >= e:
            continue
        x = e + H - 1; busy[n] = x
        px, q = exits(D, x)
        f = lambda i, sl: px[i] * (1 - sl - hl.COM - D.tax[q[i]]) / (D.ao[e, i] * (1 + sl + hl.COM)) - 1
        if e not in any_:
            any_[e] = float(np.nanmean(f(np.flatnonzero(D.U[s] & D.can_buy[e]), .0025)))
        out.append((str(D.dates[e]), n, f(n, .0025), f(n, .005), any_[e], H))
    return out


def main():
    P = panel.load(sys.argv[1]); D = hl.Data(P); col = {c: i for i, c in enumerate(P["codes"])}
    assert str(D.dates[-1]) <= "2024-06-28"
    if "--check" in sys.argv:                                  # random filings must earn the market minus costs
        g = np.random.default_rng(0); d = D.dates[(D.dates >= np.datetime64("2015-01-01")) & (D.dates < np.datetime64("2024-05-01"))]
        for H in (5, 20):
            report(f"random H{H}", trades(D, [(str(g.choice(d)), int(g.integers(len(col)))) for _ in range(80000)], H))
        return
    ev = {}
    for x in map(json.loads, open(sys.argv[2])):
        k = kind(x["report_nm"]); r = x["rcept_dt"]
        if k and x["stock_code"] in col and r <= "20240628":
            ev.setdefault(k, set()).add((f"{r[:4]}-{r[4:6]}-{r[6:]}", col[x["stock_code"]]))
    print({k: len(v) for k, v in ev.items()})
    json.dump([report(f"{k} H{H}", trades(D, v, H)) for k, v in ev.items() for H in (5, 20)], open(sys.argv[3], "w"), ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
    main()
