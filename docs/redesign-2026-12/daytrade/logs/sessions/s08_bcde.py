"""Session 8, families B, C, D, E: two-condition forms, 10 and 20 orders a day chosen before the fill."""
from common import *
f, d = B.f, B.day
r1, intra, ret3, ret5, ret20, ret60, rsi3, clv, tv = f(F.r1), f(F.intra), f(F.ret(3)), f(F.ret(5)), f(F.ret(20)), f(F.ret(60)), f(F.rsi(3)), f(F.clv), f(F.tvmed(20))
ma20, ma60, hh250 = f(F.close / F.ma(20) - 1), f(F.close / F.ma(60) - 1), f(F.close / F.hh(250) - 1)
mkt, br = d(F.mkt_ret(0)), d(F.breadth(20))
amt = f(F.amount / F.tvmed(20))
ALL = np.ones(B.n_cells, bool)
def crowd(m):
    return np.bincount(B.ti, weights=m.astype(float), minlength=B.F.close.shape[0])[B.ti]
c5, c6i = crowd(r1 <= -.05), crowd(intra <= -.06)

def block(title, conds, styles, score):
    print(f"--- {title}; columns {styles}")
    for cn, m in conds.items():
        for K in (10, 20):
            sub = topk(m, score, K)
            cells = []
            for s in styles:
                r = one(f"{title[:1]} {cn} top{K}", s, sub)
                cells.append(f"{r.get('mean', float('nan')):+5.2f}/{r.get('t_gate', float('nan')):+4.1f}/{r.get('n', 0):5d}/{r.get('entry_days', 0):4d}")
            print(f"{cn:34s} K{K:2d} | " + " | ".join(cells), flush=True)

up = (ma60 > 0) & (ret60 > .10)
block("B pullback in an uptrend (moo)", {
    "up & rsi3<10": up & (rsi3 < 10), "up & rsi3<5": up & (rsi3 < 5), "up & ret3<=-8": up & (ret3 <= -.08), "up & ret5<=-10": up & (ret5 <= -.10),
    "up & r1<=-5": up & (r1 <= -.05), "ret60>30 & ret5<=-10": (ret60 > .30) & (ret5 <= -.10), "near high(-10) & ret3<=-6": (hh250 > -.10) & (ret3 <= -.06),
    "up & ma20<-5": up & (ma20 < -.05), "up & rsi3<10 & amt<0.7": up & (rsi3 < 10) & (amt < .7)},
    ["moo_t4_d1", "moo_t4_d2", "moo_t4_s7_d3", "moo_t5_s7_d5"], -ret3)
block("C market crash day basket (moo)", {
    "mkt<=-2": mkt <= -.02, "mkt<=-3": mkt <= -.03, "breadth<=0.2": br <= .2, "crowd(r1<=-5)>=60": c5 >= 60, "crowd>=120": c5 >= 120,
    "mkt<=-2 & r1<=-5": (mkt <= -.02) & (r1 <= -.05), "crowd>=60 & r1<=-7": (c5 >= 60) & (r1 <= -.07), "mkt<=-2 & liquid": (mkt <= -.02) & (tv >= 3e10)},
    ["moo_t4_d1", "moo_t4_d2", "moo_t4_s7_d3", "moo_t5_s7_d5"], -r1)
block("D day limit below the close", {
    "all": ALL, "up & rsi3<10": up & (rsi3 < 10), "r1<=-5": r1 <= -.05, "r1>=+5 (pullback after a jump)": r1 >= .05, "r1>=+10": r1 >= .10,
    "intra<=-6 & crowd>=12": (intra <= -.06) & (c6i >= 12), "mkt<=-2": mkt <= -.02, "near high(-5) & r1<0": (hh250 > -.05) & (r1 < 0)},
    ["lim3_t4_s7_d3", "lim5_t4_s7_d3"], -r1)
block("E closing auction buy (moc)", {
    "r1<=-7": r1 <= -.07, "r1<=-10": r1 <= -.10, "r1<=-5 & clv<0.1": (r1 <= -.05) & (clv < .1), "r1<=-5 & clv>0.5": (r1 <= -.05) & (clv > .5),
    "intra<=-6 & crowd>=12": (intra <= -.06) & (c6i >= 12), "mkt<=-2": mkt <= -.02, "mkt<=-3": mkt <= -.03, "crowd(r1<=-5)>=60": c5 >= 60,
    "r1>=+5 & clv>0.9": (r1 >= .05) & (clv > .9), "r1>=+10 & clv>0.9": (r1 >= .10) & (clv > .9), "up & rsi3<10": up & (rsi3 < 10)},
    ["moc_on", "moc_t3_d2", "moc_t4_d2", "moc_t4_s7_d3", "moc_t5_s7_d5"], -r1)
print("cells: mean % / gate t / trades / entry days")
print("looks", B.looks)
