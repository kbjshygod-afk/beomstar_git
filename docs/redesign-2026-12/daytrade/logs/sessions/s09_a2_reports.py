"""Session 9: train-gate reports of the family A form 2 configurations that passed the single-run gates
(crowd 8 / 12 / 15, with and without a 7% close stop). Usage: s09_a2_reports.py TAG crowd[:stop] ..."""
import json
from labcommon import *
tag, items = sys.argv[1], sys.argv[2:]
L = lab.Lab(os.environ["DTLAB_PANEL"], log=HERE.parent / f"trials-A-{tag}.jsonl", family="A")

def make(p):
    def sig(F):
        m = (F.intra <= p["drop"]) & F.universe()
        m = m & F.day(m.sum(axis=1) >= p["crowd"])
        return m, -F.intra
    return dict(sig=sig, ex=Exec("loo", off=p["off"], target=p["target"], stop=p.get("stop"), max_days=p["max_days"]), slots=p["slots"])

for it in items:
    c, _, s = it.partition(":")
    p = {"drop": -0.06, "crowd": int(c), "off": -0.02, "target": 0.04, "max_days": 3, "slots": 20}
    if s:
        p["stop"] = float(s)
    name = f"A2 crowd{c}" + (f" stop{s}" if s else "")
    rep = gates.train_report(L, make, p, name=name, cuts=100)
    json.dump(rep, open(HERE.parent / f"report-A2-c{c}{'-s' + s if s else ''}.json", "w"), indent=1, default=str, ensure_ascii=False)
    g, tk, pf = rep["gates"], rep["taken"], rep["portfolio"]
    print(name, "| all", g["all"], "miss", [k for k, v in g.items() if k.startswith("T") and not v], f"| n {tk['n']} d {tk['entry_days']} mean {tk['mean_net_pct']:+.2f} tg {tk['t_gate']:+.2f} "
          f"cagr {pf['cagr'] * 100:+.1f}% mdd {pf['mdd'] * 100:+.1f}% | lcb mean {rep['lcb_mean_net_pct']:+.2f} lcb cagr base {rep['lcb_cagr_base'] * 100:+.2f}% c2 {rep['lcb_cagr_c2'] * 100:+.2f}% "
          f"| placebo p95 {rep['placebo']['placebo_p95_pct']:+.2f} stag min {rep['staggered']['min']:+.2f}", flush=True)
