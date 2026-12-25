"""Session 2, family A (opening limit buy below the previous close after a drop): condition x order style x
number of orders a day x ranking. Orders are chosen before the fill is known."""
from common import *
f = B.f
r1, intra, ret3, tv = f(F.r1), f(F.intra), f(F.ret(3)), f(F.tvmed(20))
conds = {"all": np.ones(B.n_cells, bool), "r1<=-5": r1 <= -.05, "r1<=-7": r1 <= -.07, "intra<=-6": intra <= -.06,
         "ret3<=-10": ret3 <= -.10, "r1<=-7|ret3<=-12": (r1 <= -.07) | (ret3 <= -.12)}
styles = ["loo2_t4_d1", "loo3_t4_d1", "loo4_t4_d1", "loo5_t4_d1", "loo2_t4_s7_d3", "loo3_t4_s7_d3", "loo4_t4_s7_d3",
          "loo3_t4_d3", "loo3_t3_d1", "loo3_t5_d1", "loo3_t5_s10_d5"]
scores = {"drop": -r1, "liq": tv}
print("signals per day:", {c: round(float(m.sum()) / 1586, 1) for c, m in conds.items()})
for c, m in conds.items():
    for sn, sc in scores.items():
        for K in (10, 30):
            sub = topk(m, sc, K)
            cells = []
            for s in styles:
                r = one(f"A {c} top{K} by {sn}", s, sub)
                cells.append(f"{r.get('mean', float('nan')):+5.2f}/{r.get('t', float('nan')):+4.1f}/{r.get('n', 0):5d}")
            print(f"{c:17s} {sn:4s} K{K:2d} | " + " | ".join(cells), flush=True)
print("columns:", styles)
print("looks", B.looks)
