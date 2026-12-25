"""Differential test of the engine (staged dtlab.sim / dtlab.port) against the blind reference
(verify/ref_sim.py, written from SPEC.md only). Shared set-up."""
import sys, json, time
from dataclasses import asdict
import numpy as np
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from dtlab import lab, sim, port            # the engine under test
from dtlab.verify import ref_sim as R       # the reference
PANEL = os.environ["DTLAB_PANEL"]           # a panel directory (the train panel)
OUT = Path(os.environ.get("DTLAB_OUT", "."))
L = lab.Lab(PANEL, scratch=True)
P = {k: np.asarray(v) for k, v in L.P.items()}       # in memory
T, N = P["close"].shape
REASON = np.array(sim.REASONS)


def sample(seed=20261225, n_univ=60000, n_any=40000, n_stress=40000):
    rng = np.random.default_rng(seed)
    U = np.asarray(L.F.universe(), bool)
    trd = P["tradable"].astype(bool)
    ut, un = np.nonzero(U[L.start_t:L.end_t + 1]); ut = ut + L.start_t
    a = rng.choice(ut.size, n_univ, replace=False)
    bt, bn = np.nonzero(trd[25:]); bt = bt + 25
    b = rng.choice(bt.size, n_any, replace=False)
    pres = P["present"].astype(bool)
    special = (pres & ~trd) | P["reopen"].astype(bool) | (P["step"] != 1.0)
    last = T - 1 - np.argmax(pres[::-1], axis=0)
    for n in np.nonzero(pres.any(axis=0) & (last < T - 1))[0]:
        special[max(last[n] - 3, 0):last[n] + 1, n] = True                       # the last rows of a code that leaves
    special |= trd & (P["high"] == P["low"]) & (P["close"] < P["ref"] * 0.9)     # locked at a low price all day
    special |= trd & (P["high"] == P["low"]) & (P["close"] > P["ref"] * 1.1)     # ... or at a high one
    mk = P["market"]
    special[1:] |= pres[1:] & pres[:-1] & (mk[1:] != mk[:-1])                    # market transfer
    special[-3:] = True                                                          # the end of the panel
    fut = np.zeros_like(special)
    for k in range(0, 13):
        fut[:T - k] |= special[k:]
    ct, cn = np.nonzero(fut & trd)
    c = rng.choice(ct.size, min(n_stress, ct.size), replace=False)
    ti = np.concatenate([ut[a], bt[b], ct[c]]); ni = np.concatenate([un[a], bn[b], cn[c]])
    grp = np.concatenate([np.zeros(a.size, int), np.ones(b.size, int), np.full(c.size, 2)])
    return ti, ni, grp
