"""Portfolio runs of the exploration (train panel only). Every run is appended to ../trials-<family>.jsonl by the lab."""
import os, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4] / "trading"))
from dtlab import lab, gates
from dtlab.sim import Exec
np.seterr(all="ignore")


def open_lab(family):
    return lab.Lab(os.environ["DTLAB_PANEL"], log=HERE.parent / f"trials-{family}.jsonl", family=family)


def line(name, r):
    if "portfolio" not in r:
        return f"{name[:44]:44s} no portfolio: {str({k: v for k, v in r.items() if not k.startswith('_')})[:200]}"
    t, p, g = r["taken"], r["portfolio"], r["gates"]
    v = r.get("variants", {})
    miss = ",".join(k for k, x in g.items() if k.startswith("T") and not x)
    by = " ".join(f"{str(y)[2:]}:{x * 100:+.0f}" for y, x in p.get("by_year", {}).items())
    return (f"{name[:44]:44s} n {t['n']:5d} d {t['entry_days']:4d} mean {t['mean_net_pct']:+5.2f} t {t['t_cluster']:+5.2f} C2 {v.get('C2', {}).get('mean_net_pct', float('nan')):+5.2f} "
            f"E0 {v.get('E0', {}).get('mean_net_pct', float('nan')):+5.2f} | cagr {p['cagr'] * 100:+5.1f}% mdd {p['mdd'] * 100:+5.1f}% inv {p.get('avg_invested', float('nan')):.2f} | miss [{miss}] | {by}")
