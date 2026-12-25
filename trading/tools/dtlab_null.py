"""Null calibration: random universe entries must earn about minus the round-trip cost under every
execution style, and the block-clustered t must behave like a t under a zero-mean signal."""
import sys, json
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
import numpy as np
from dtlab import lab, sim
from dtlab.sim import Exec

L = lab.Lab(sys.argv[1], family="null", scratch=True)   # usage: python3 tools/dtlab_null.py PANEL_DIR
F = L.F
U = F.universe()
rng = np.random.default_rng(7)
rows = np.arange(L.start_t, L.end_t + 1)
print('universe/day', round(float(U[rows].sum(axis=1).mean()), 1), 'rows', rows.size)

def draw(k):
    ti, ni = [], []
    for t in rows:
        pool = np.nonzero(U[t])[0]
        if pool.size:
            pick = rng.choice(pool, size=min(k, pool.size), replace=False)
            ti.append(np.full(pick.size, t)); ni.append(pick)
    return np.concatenate(ti), np.concatenate(ni)

ti, ni = draw(12)
imp = L.impact(ti, ni, 1e7)
print('signals', ti.size, 'impact term mean %.4f%% median %.4f%%' % (np.nanmean(imp) * 100, np.nanmedian(imp) * 100))
out = {}
for name, ex in (("moo t4 d3", Exec("moo", target=0.04, max_days=3)), ("moo t4 d1", Exec("moo", target=0.04, max_days=1)),
                 ("moo t99 d1 (no target)", Exec("moo", target=0.99, max_days=1)), ("moo t99 d3", Exec("moo", target=0.99, max_days=3)),
                 ("moc t99 d2", Exec("moc", target=0.99, max_days=2)), ("moc t4 d3", Exec("moc", target=0.04, max_days=3)),
                 ("loo -2% t4 d3", Exec("loo", off=-0.02, target=0.04, max_days=3)), ("limit -3% t4 d3", Exec("limit", off=-0.03, target=0.04, max_days=3)),
                 ("moo t4 s5 d5", Exec("moo", target=0.04, stop=0.05, max_days=5)), ("moo t5 d5 moo-exit", Exec("moo", target=0.05, max_days=5, time_exit="moo"))):
    row = {}
    for v in ("C0", "BASE", "E0", "C2", "TOUCH"):
        r = sim.simulate(L.P, ti, ni, ex, sim.VARIANTS[v], impact=imp)
        f = r["filled"]
        row[v] = round(float(r["net"][f].mean()) * 100, 3)
        if v == "BASE":
            g = float(r["gross"][f].mean()) * 100
            st = lab.trade_stats(L.dates, r)
            row.update(n=int(f.sum()), fill=round(float(f.mean()), 3), gross=round(g, 3), t_block=st["t_cluster"], t_day=st["t_day"],
                       tgt=st["target_rate"], d1=st["day1_target_rate"], days=st["avg_days"])
    out[name] = row
    print(f"{name:26s}", json.dumps(row))
