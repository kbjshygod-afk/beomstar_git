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


def anystock(D, s, e, x):
    """Net return of buying every stock of day s's universe at the same open and selling at the same close."""
    m = D.U[s] & D.can_buy[e]
    g = float(np.nanmean(D.ac[x, m] / D.ao[e, m]))
    return g * (1 - .0025 - hl.COM - D.tax[x]) / (1 + .0025 + hl.COM) - 1


def trades(D, ev, H):
    """ev: (filing date, column). Entry = open of the first trading day AFTER the filing date."""
    out, busy, T = [], {}, len(D.dates)
    for day, n in sorted(ev):
        e = int(np.searchsorted(D.dates, np.datetime64(day), side="right")); s = e - 1
        if s < 1 or e + H - 1 >= T or not D.U[s, n] or not D.can_buy[e, n] or busy.get(n, -1) >= e:
            continue
        x = e + H - 1; busy[n] = x
        ep, px, q = D.ao[e, n], D.ac[x, n], x
        if not D.trd[x, n]:                                    # halted at the exit: next open within 20 days, else -30%
            q = next((d for d in range(x + 1, min(x + 21, T)) if np.isfinite(D.ao[d, n])), None)
            px, q = (D.ao[q, n], q) if q else (D.ac[x, n] * .7, x)
        f = lambda sl: px * (1 - sl - hl.COM - D.tax[q]) / (ep * (1 + sl + hl.COM)) - 1
        out.append((str(D.dates[e]), n, f(.0025), f(.005), anystock(D, s, e, x), H))
    return out


def main():
    P = panel.load(sys.argv[1]); D = hl.Data(P); col = {c: i for i, c in enumerate(P["codes"])}
    assert str(D.dates[-1]) <= "2024-06-28"
    if "--check" in sys.argv:                                  # random filings must earn the market minus costs
        g = np.random.default_rng(0); d = D.dates[(D.dates >= np.datetime64("2015-01-01")) & (D.dates < np.datetime64("2024-05-01"))]
        for H in (5, 20):
            report(f"random H{H}", trades(D, [(str(g.choice(d)), int(g.integers(len(col)))) for _ in range(20000)], H))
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
