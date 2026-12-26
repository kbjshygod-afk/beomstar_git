"""Bonus issues (method 3): the new shares can only be sold once they are listed. Redo the 20-day trades that way.
    python tools/m3_bonus_check.py PANEL list.jsonl OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hold_lab as hl  # noqa: E402
from dtlab import panel  # noqa: E402
from m3_filings import exits, kind, trades  # noqa: E402
from m4_trend import report  # noqa: E402

P = panel.load(sys.argv[1]); D = hl.Data(P); col = {c: i for i, c in enumerate(P["codes"])}
assert str(D.dates[-1]) <= "2024-06-28"
ev = {(f"{r[:4]}-{r[4:6]}-{r[6:]}", col[x["stock_code"]]) for x in map(json.loads, open(sys.argv[2]))
      if kind(x["report_nm"]) == "무상증자" and x["stock_code"] in col and (r := x["rcept_dt"]) <= "20240628"}
tr = trades(D, ev, 20)
adj, st, T = np.asarray(P["adjf"], float), np.asarray(P["stocks"], float), len(D.dates)
idx = {str(d): i for i, d in enumerate(D.dates)}
out, days = [], []
for d, n, r, r2, mk, H in tr:
    e = idx[d]; x = e + 19; a = adj[x, n] / adj[e, n]
    if a < 1.02:                                                   # no ex-rights day inside the holding
        out.append((d, n, r, r2, mk, H)); continue
    k = e + int(np.flatnonzero(np.abs(adj[e:x + 1, n] / adj[e, n] - a) < 1e-9)[0])
    f = np.flatnonzero(st[k:min(k + 60, T), n] > st[e, n] * (1 + (a - 1) * .5))   # share count steps up on listing
    q = min(k + (int(f[0]) if len(f) else 25), T - 1); days.append(q - e)
    while q < T - 1 and not np.isfinite(D.ao[q, n]): q += 1
    px, qo = exits(D, x); w = (a - 1) / a if q > x else 0

    def net(s):
        g = lambda p, i: p * (1 - s - hl.COM - D.tax[i])
        new = g(D.ao[q, n] if np.isfinite(D.ao[q, n]) else D.ac[q, n], q) if w else 0
        return ((1 - w) * g(px[n], qo[n]) + w * new) / (D.ao[e, n] * (1 + s + hl.COM)) - 1
    out.append((d, n, net(.0025), net(.005), mk, max(H, q - e)))
print("ex-rights inside", len(days), "of", len(tr), "median day of listing", np.median(days))
json.dump([report("무상증자 H20 as computed first", tr), report("무상증자 H20 new shares sold at listing", out)],
          open(sys.argv[3], "w"), ensure_ascii=False, indent=1, default=str)
