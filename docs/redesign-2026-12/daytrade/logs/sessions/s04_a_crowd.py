"""Session 4, family A: the crowd effect (number of signals on the day), holding rule and the gate's t
(the smaller of the trade-weighted and the block-mean statistic). At most 20 orders a day."""
from common import *
f = B.f
r1, intra, tv = f(F.r1), f(F.intra), f(F.tvmed(20))
def crowd(m):                       # number of signals of the day, at each cell
    return np.bincount(B.ti, weights=m.astype(float), minlength=B.F.close.shape[0])[B.ti]
styles = ["loo2_t4_d1", "loo3_t4_d1", "loo4_t4_d1", "loo2_t4_s7_d3", "loo3_t4_s7_d3", "loo4_t4_s7_d3", "loo3_t3_d1", "loo3_t5_d1", "loo3_t4_d2"]
for cn, m in {"r1<=-5": r1 <= -.05, "r1<=-7": r1 <= -.07, "r1<=-10": r1 <= -.10, "intra<=-6": intra <= -.06}.items():
    c = crowd(m)
    sc = -(r1 if cn.startswith("r1") else intra)
    for lo in (1, 5, 10, 20, 40):
        for K in (10, 20):
            sub = topk(m & (c >= lo), sc, K)
            cells = []
            for s in styles:
                r = one(f"A {cn} crowd>={lo} top{K}", s, sub)
                cells.append(f"{r.get('mean', float('nan')):+5.2f}/{r.get('t_gate', float('nan')):+4.1f}/{r.get('n', 0):4d}/{r.get('entry_days', 0):3d}")
            print(f"{cn:10s} c>={lo:2d} K{K:2d} | " + " | ".join(cells), flush=True)
print("cells: mean % / gate t / trades / entry days; columns:", styles)
print("looks", B.looks)
