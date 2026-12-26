"""Session 1: one-variable tables. Signal-day features in bins, for one representative style per entry type."""
from common import *

T = F.close.shape[0]
c, ref = F.close, None
def f(x): return B.f(x)
def d(v): return B.day(v)

feats = {
    "r1":          (f(F.r1),            [-1, -.10, -.07, -.05, -.03, -.01, .01, .03, .05, .10, 1]),
    "ret3":        (f(F.ret(3)),        [-1, -.15, -.10, -.06, -.03, 0, .03, .06, .10, .20, 9]),
    "ret5":        (f(F.ret(5)),        [-1, -.20, -.12, -.07, -.03, 0, .03, .07, .12, .25, 9]),
    "ret20":       (f(F.ret(20)),       [-1, -.30, -.20, -.10, -.05, 0, .05, .10, .20, .40, 9]),
    "ret60":       (f(F.ret(60)),       [-1, -.40, -.25, -.12, 0, .12, .25, .50, 1.0, 99]),
    "gap":         (f(F.gap),           [-1, -.05, -.03, -.015, -.005, .005, .015, .03, .05, 1]),
    "intra":       (f(F.intra),         [-1, -.08, -.05, -.03, -.01, .01, .03, .05, .08, 1]),
    "clv":         (f(F.clv),           [0, .1, .25, .5, .75, .9, 1.0001]),
    "rng":         (f(F.rng),           [0, .02, .03, .045, .06, .08, .12, 1]),
    "rsi3":        (f(F.rsi(3)),        [0, 5, 10, 20, 35, 65, 80, 90, 95, 100.01]),
    "close/ma20":  (f(F.close / F.ma(20) - 1), [-1, -.20, -.12, -.07, -.03, 0, .03, .07, .12, .25, 9]),
    "close/ma60":  (f(F.close / F.ma(60) - 1), [-1, -.25, -.15, -.07, 0, .07, .15, .30, 9]),
    "close/hh250": (f(F.close / F.hh(250) - 1), [-1, -.6, -.45, -.3, -.2, -.1, -.05, -.02, 0.0001]),
    "close/ll250": (f(F.close / F.ll(250) - 1), [-.0001, .03, .08, .15, .3, .6, 1.0, 99]),
    "vol20":       (f(F.vol(20)),       [0, .015, .02, .027, .035, .045, .06, 1]),
    "amt/tvmed20": (f(F.amount / F.tvmed(20)), [0, .4, .7, 1.0, 1.5, 2.5, 4, 8, 1e9]),
    "tvmed20(bn)": (f(F.tvmed(20)) / 1e9, [3, 5, 8, 15, 30, 80, 1e6]),
    "marcap(tn)":  (f(F.marcap) / 1e12,  [0, .1, .2, .4, 1, 3, 10, 1e4]),
    "market":      (f(F.market).astype(float), [0.5, 1.5, 2.5]),
    "mkt_ret":     (d(F.mkt_ret(0)),    [-1, -.03, -.02, -.01, -.004, .004, .01, .02, 1]),
    "breadth20":   (d(F.breadth(20)),   [0, .2, .3, .4, .5, .6, .7, .8, 1.0001]),
}
styles = ["moo_t4_d2", "moo_t4_s7_d3", "moc_on", "moc_t4_d2", "moc_t5_s7_d5", "loo2_t4_s7_d3", "loo4_t4_s7_d3", "lim3_t4_s7_d3", "lim5_t4_s7_d3"]
for name, (x, edges) in feats.items():
    print(f"--- {name}  bins {edges}")
    for s in styles:
        row(name, s, x, edges)
print("looks", B.looks)
