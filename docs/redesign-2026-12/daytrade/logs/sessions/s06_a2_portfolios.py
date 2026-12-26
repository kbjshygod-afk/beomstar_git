"""Session 6, family A form 2 as portfolios: intraday drop on a crowded day, opening limit below the close next
day, target sell, time exit. 20 orders a day at 5% each."""
from labcommon import *
L = open_lab("A")

def make(p):
    def sig(F):
        m = (F.intra <= p["drop"]) & F.universe()
        m = m & F.day(m.sum(axis=1) >= p["crowd"])
        return m, -F.intra
    return dict(sig=sig, ex=Exec("loo", off=p["off"], target=p["target"], stop=p.get("stop"), max_days=p["max_days"]), slots=p["slots"])

base = {"drop": -0.06, "crowd": 12, "off": -0.02, "target": 0.04, "max_days": 3, "slots": 20}
runs = [("A2 base (intra-6 c12 off2 t4 d3 s20)", base)]
runs += [(f"A2 crowd{c}", dict(base, crowd=c)) for c in (8, 10, 15, 18)]
runs += [("A2 stop7", dict(base, stop=0.07)), ("A2 crowd15 stop7", dict(base, crowd=15, stop=0.07)), ("A2 off3", dict(base, off=-0.03)),
         ("A2 drop-5", dict(base, drop=-0.05)), ("A2 drop-7", dict(base, drop=-0.07)), ("A2 d2", dict(base, max_days=2)), ("A2 d5", dict(base, max_days=5)),
         ("A2 slots10", dict(base, slots=10)), ("A2 t3", dict(base, target=0.03)), ("A2 t5", dict(base, target=0.05))]
for name, p in runs:
    cfg = make(p)
    r = L.run(name, cfg["sig"], cfg["ex"], params=p, slots=cfg["slots"])
    tk = r.get("taken", {})
    print(line(name, r) + f" | tg {tk.get('t_gate', float('nan')):+.2f} blocks {tk.get('blocks')} expo {r.get('portfolio', {}).get('exposure', float('nan')):.3f}", flush=True)
