"""Result bank for exploration on the TRAIN panel: every universe cell (signal day, code) simulated once
per execution style under BASE / C2 / E0. A candidate condition is then a boolean mask over these cells.

    python3 tools/dtlab_bank.py PANEL_DIR OUT_DIR [style ...]

Looking at a condition's result is a trial: tools/dtlab_scan.py logs every look.
"""
import sys, time, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from dtlab import lab, sim
from dtlab.sim import Exec

ACCOUNT, WEIGHT = 1.0e8, 0.1
STYLES = {
    # opening-auction buys ('moo')
    "moo_t3_d1":      Exec("moo", target=0.03, stop=None, max_days=1),
    "moo_t4_d1":      Exec("moo", target=0.04, stop=None, max_days=1),
    "moo_t5_d1":      Exec("moo", target=0.05, stop=None, max_days=1),
    "moo_t4_d2":      Exec("moo", target=0.04, stop=None, max_days=2),
    "moo_t4_s7_d3":   Exec("moo", target=0.04, stop=0.07, max_days=3),
    "moo_t5_s7_d5":   Exec("moo", target=0.05, stop=0.07, max_days=5),
    # closing-auction buys ('moc'): overnight only, then with a target on the following days
    "moc_on":         Exec("moc", target=0.30, stop=None, max_days=1, time_exit="moo"),
    "moc_t3_d2":      Exec("moc", target=0.03, stop=None, max_days=2),
    "moc_t4_d2":      Exec("moc", target=0.04, stop=None, max_days=2),
    "moc_t5_d2":      Exec("moc", target=0.05, stop=None, max_days=2),
    "moc_t4_s7_d3":   Exec("moc", target=0.04, stop=0.07, max_days=3),
    "moc_t5_s7_d5":   Exec("moc", target=0.05, stop=0.07, max_days=5),
    # opening-auction limit buys ('loo') and day limit buys below the close
    "loo2_t4_d1":     Exec("loo", off=-0.02, target=0.04, stop=None, max_days=1),
    "loo2_t4_s7_d3":  Exec("loo", off=-0.02, target=0.04, stop=0.07, max_days=3),
    "loo4_t4_s7_d3":  Exec("loo", off=-0.04, target=0.04, stop=0.07, max_days=3),
    "lim3_t4_s7_d3":  Exec("limit", off=-0.03, target=0.04, stop=0.07, max_days=3),
    "lim5_t4_s7_d3":  Exec("limit", off=-0.05, target=0.04, stop=0.07, max_days=3),
}
# family A grid: opening limit buys at several depths, targets and holding rules (added before session 2)
for _o in (1, 2, 3, 4, 5, 6):
    STYLES.setdefault(f"loo{_o}_t4_d1", Exec("loo", off=-_o / 100, target=0.04, stop=None, max_days=1))
    STYLES.setdefault(f"loo{_o}_t4_s7_d3", Exec("loo", off=-_o / 100, target=0.04, stop=0.07, max_days=3))
for _o in (2, 3, 4):
    STYLES[f"loo{_o}_t3_d1"] = Exec("loo", off=-_o / 100, target=0.03, stop=None, max_days=1)
    STYLES[f"loo{_o}_t5_d1"] = Exec("loo", off=-_o / 100, target=0.05, stop=None, max_days=1)
    STYLES[f"loo{_o}_t4_d2"] = Exec("loo", off=-_o / 100, target=0.04, stop=None, max_days=2)
    STYLES[f"loo{_o}_t4_d3"] = Exec("loo", off=-_o / 100, target=0.04, stop=None, max_days=3)
    STYLES[f"loo{_o}_t5_s10_d5"] = Exec("loo", off=-_o / 100, target=0.05, stop=0.10, max_days=5)
KEEP = ("filled", "entry_t", "exit_t", "net", "gross", "reason", "days", "day1_target", "reopen_exit", "entry_px", "exit_px")


def main(argv):
    panel_dir, out = argv[0], Path(argv[1])
    names = argv[2:] or list(STYLES)
    out.mkdir(parents=True, exist_ok=True)
    L = lab.Lab(panel_dir, family="bank", tail=15, scratch=True)
    U = np.array(L.F.universe(), bool)
    U[: L.start_t] = False
    U[L.end_t + 1:] = False
    ti, ni = np.nonzero(U)
    imp = L.impact(ti, ni, ACCOUNT * WEIGHT)
    np.savez(out / "cells.npz", ti=ti, ni=ni, impact=imp)
    print(f"cells {ti.size:,}  days {L.end_t - L.start_t + 1}  ({str(L.dates[L.start_t])[:10]} .. {str(L.dates[L.end_t])[:10]})", flush=True)
    for s in names:
        ex = STYLES[s]
        t0 = time.time()
        d = {}
        for v in ("BASE", "C2", "E0"):
            r = sim.simulate(L.P, ti, ni, ex, sim.VARIANTS[v], impact=imp)
            for k in KEEP:
                a = r[k]
                d[f"{v}_{k}"] = a.astype(np.float32) if a.dtype == np.float64 and k in ("net", "gross") else a
        np.savez(out / f"{s}.npz", **d)
        f = d["BASE_filled"]
        print(f"{s:16s} filled {f.mean():.4f}  mean net BASE {d['BASE_net'][f].mean() * 100:7.3f}%  C2 {d['C2_net'][d['C2_filled']].mean() * 100:7.3f}%  "
              f"E0 {d['E0_net'][d['E0_filled']].mean() * 100:7.3f}%  gross {d['BASE_gross'][f].mean() * 100:7.3f}%  {time.time() - t0:5.1f}s", flush=True)
    sj = out / "styles.json"
    done = json.load(open(sj)) if sj.exists() else {}
    done.update({s: {k: getattr(STYLES[s], k) for k in ("entry", "off", "target", "stop", "max_days", "time_exit")} for s in names})
    json.dump(done, open(sj, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
