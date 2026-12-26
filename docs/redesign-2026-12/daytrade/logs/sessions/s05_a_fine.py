"""Session 5, family A: finer grid of the drop threshold and the crowd threshold, 20 orders a day."""
from common import *
f = B.f
r1, intra = f(F.r1), f(F.intra)
def crowd(m):
    return np.bincount(B.ti, weights=m.astype(float), minlength=B.F.close.shape[0])[B.ti]
styles = ["loo2_t4_s7_d3", "loo3_t4_s7_d3", "loo2_t4_d3", "loo3_t4_d3", "loo2_t5_s10_d5", "loo1_t4_s7_d3"]
conds = {f"intra<={x}": intra <= x / 100 for x in (-5, -6, -7)} | {f"r1<={x}": r1 <= x / 100 for x in (-5, -6, -7)}
for cn, m in conds.items():
    c = crowd(m)
    sc = -(r1 if cn.startswith("r1") else intra)
    for lo in (8, 10, 12, 15, 18, 20, 25):
        sub = topk(m & (c >= lo), sc, 20)
        cells = []
        for s in styles:
            r = one(f"A {cn} crowd>={lo} top20", s, sub)
            cells.append(f"{r.get('mean', float('nan')):+5.2f}/{r.get('t_gate', float('nan')):+4.1f}/{r.get('n', 0):4d}/{r.get('entry_days', 0):3d}")
        print(f"{cn:10s} c>={lo:2d} | " + " | ".join(cells), flush=True)
print("cells: mean % / gate t / trades / entry days; columns:", styles)
print("looks", B.looks)
