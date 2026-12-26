"""Second look at the combinations that passed stage 2 of combo_lab.py. python tools/combo_check.py DATA_ROOT combo.json OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import combo_lab as cl  # noqa: E402

X = [r for r in json.load(open(sys.argv[2])) if r["pass2"]]; out = []
for m in sorted({r["market"] for r in X}):
    dates, codes, o, h, l, c, v, U, cost = cl.load(m); ds = {str(d)[:10]: i for i, d in enumerate(dates)}; col = {k: i for i, k in enumerate(codes)}
    O, H, L, C = (z.to_numpy() for z in (o, h, l, c)); F = c.ffill().to_numpy()
    for r in (r for r in X if r["market"] == m):
        tp, sl, n = cl.EXITS[r["exit"]]; tr, busy, bad = [], {}, 0
        for d, k, net, ex in r["trades"]:
            e, j = ds[d], col[k]; b = O[e, j]; px = None                     # the same trade walked one day at a time
            for q in range(e, e + n):
                if not np.isfinite(C[q, j]): continue
                if q > e and np.isfinite(O[q, j]) and (O[q, j] <= b * (1 - sl) or O[q, j] >= b * (1 + tp)): px = O[q, j]; break
                if L[q, j] / b - 1 <= -sl: px = b * (1 - sl); break
                if H[q, j] / b - 1 >= tp: px = b * (1 + tp); break
            else: q = e + n - 1; px = F[q, j]
            bad += abs(px / b - 1 - cost[e] - net) > 1e-6
            if busy.get(j, -1) >= e: continue                                # already holding this stock
            busy[j] = q; tr.append((pd.Timestamp(d), k, net, net - cost[e], ex, q - e + 1))
        t = pd.DataFrame(tr, columns=["d", "k", "net", "net2", "ex", "days"]); ym = t.d.dt.to_period("M"); g = (t.net - t.net.mean()).groupby(ym).sum(); G = len(g); gx = (t.ex - t.ex.mean()).groupby(ym).sum()
        top = t.groupby("k").net.sum().nlargest(5).index; w = t.net > 0; day = t.groupby("d").size(); T = lambda x, g: float(x.mean() / ((g @ g * G / (G - 1)) ** .5 / len(x)))
        z = {"market": m, "rule": r["rule"], "exit": r["exit"], "n": len(t), "mismatch": int(bad), "win": w.mean(), "net": t.net.mean(), "net_cost2": t.net2.mean(), "avg_win": t.net[w].mean(), "avg_loss": t.net[~w].mean(), "worst": t.net.min(), "days": t.days.mean(),
             "t": T(t.net, g), "t_excess": T(t.ex, gx), "ex_top5": t[~t.k.isin(top)].net.mean(), "winA": w[t.d < "2020"].mean(), "winB": w[t.d >= "2020"].mean(), "netA": t.net[t.d < "2020"].mean(), "netB": t.net[t.d >= "2020"].mean(),
             "signal_days": len(day), "busiest_day": int(day.max()), "day_mean": t.groupby("d").net.mean().mean(), "years": {int(y): [int(len(s)), round(float((s > 0).mean()), 3), round(float(s.mean()), 4)] for y, s in t.groupby(t.d.dt.year).net}}
        out.append(z); print(json.dumps(z, ensure_ascii=False, default=lambda x: round(float(x), 4)))
json.dump(out, open(sys.argv[3], "w"), ensure_ascii=False, indent=1, default=float)
