"""Session 3, family A as portfolios: one-day drop, opening limit below the close, target sell, close stop."""
from labcommon import *
L = open_lab("A")

def make(p):
    def sig(F):
        x = F.r1 if p.get("kind", "r1") == "r1" else F.intra
        m = (x <= p["drop"]) & F.universe()
        return m, -x
    return dict(sig=sig, ex=Exec("loo", off=p["off"], target=p["target"], stop=p["stop"], max_days=p["max_days"]), slots=p["slots"])

base = {"drop": -0.07, "off": -0.03, "target": 0.04, "stop": 0.07, "max_days": 3, "slots": 30}
runs = [("A1 r1-7 off3 t4 s7 d3 slots30", base), ("A1 slots20", dict(base, slots=20)), ("A1 slots10", dict(base, slots=10)),
        ("A1 off2", dict(base, off=-0.02)), ("A1 off4", dict(base, off=-0.04)), ("A1 drop-5", dict(base, drop=-0.05)),
        ("A1 intra-6", dict(base, drop=-0.06, kind="intra")), ("A1 intra-6 off2", dict(base, drop=-0.06, kind="intra", off=-0.02))]
for name, p in runs:
    cfg = make(p)
    q = {k: v for k, v in p.items() if k != "kind"}
    r = L.run(name + (" intra" if p.get("kind") == "intra" else ""), cfg["sig"], cfg["ex"], params=q, slots=cfg["slots"])
    if name == runs[0][0]:
        print({k: (list(v) if isinstance(v, dict) else v) for k, v in r.items() if not k.startswith("_")}.keys())
        print("portfolio keys", list(r["portfolio"]))
    print(line(name, r), flush=True)
