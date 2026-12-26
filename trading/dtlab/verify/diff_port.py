"""Portfolio by portfolio: port.run against ref_sim.portfolio (equity curve, taken trades, sizes)."""
from diff_common import *

F = L.F
U = np.asarray(F.universe(), bool).copy()
U[:L.start_t] = False; U[L.end_t + 1:] = False
r3, r1 = np.asarray(F.ret(3), np.float64), np.asarray(F.ret(1), np.float64)
rng = np.random.default_rng(5)
rnd = rng.random(U.shape)
score_any = np.round(rng.normal(size=U.shape), 1)                 # many exact ties
score_any[rng.random(U.shape) < 0.02] = np.nan                     # and some undefined scores
RULES = {"dip": (U & (r3 <= -0.08), -r3), "pop": (U & (r1 >= 0.05), r1), "any": (U & (rnd < 0.03), score_any),
         "thin": (U & (r3 <= -0.15), -r3)}
adv = R.adv20(P)
tv = np.asarray(F.tvmed(20), np.float64)
ok = np.isfinite(adv) & np.isfinite(tv)
print("ADV20: cells compared", int(ok.sum()), "max rel diff", float(np.max(np.abs(adv[ok] - tv[ok]) / np.maximum(tv[ok], 1.0))),
      "defined in one only", int((np.isfinite(adv) != np.isfinite(tv)).sum()), flush=True)
gate_rand = rng.random(T) < 0.6
top_cols = [int(x) for x in rng.choice(np.nonzero(U.any(axis=0))[0], 25, replace=False)]
CFG = []
ENT = [("moo", 0.0), ("loo", -0.02), ("limit", -0.03), ("moc", 0.0), ("loo", 0.01), ("limit", 0.0)]
i = 0
for rule in RULES:
    for e, off in ENT:
        CFG.append(dict(rule=rule, entry=e, off=off, target=[0.03, 0.04, 0.05][i % 3], stop=[None, 0.07, 0.05][i % 3], max_days=[1, 3, 5, 10, 2][i % 5],
                        time_exit=["moc", "moo"][i % 2], cost=["BASE", "C2", "E0", "WORST", "TOUCH", "C0"][i % 6], slots=[10, 5, 20, 7][i % 4],
                        weight=[None, 0.05, 0.2, None, 0.12][i % 5], max_new=[None, 3, None, 1][i % 4], gate=[None, "rand", None][i % 3],
                        skip=[None, None, top_cols][i % 3], initial=[1e8, 3e8, 1e7, 1e9][i % 4], shift=[0, 0, 37][i % 3]))
        if e == "moc" and CFG[-1]["max_days"] == 1 and CFG[-1]["time_exit"] == "moc":
            CFG[-1]["time_exit"] = "moo"
        i += 1
out = []
t00 = time.time()
for k, c in enumerate(CFG):
    m, sc_m = RULES[c["rule"]]
    ti, ni = np.nonzero(m)
    sc = np.asarray(sc_m[ti, ni], np.float64)
    w = c["weight"] if c["weight"] is not None else 1.0 / c["slots"]
    ex = sim.Exec(c["entry"], off=c["off"], target=c["target"], stop=c["stop"], max_days=c["max_days"], time_exit=c["time_exit"])
    cs = sim.VARIANTS[c["cost"]]
    imp = np.asarray(L.impact(ti, ni, c["initial"] * w), np.float64)
    g = gate_rand if c["gate"] else None
    s0, e1 = L.start_t + c["shift"], T - 1
    t0 = time.time()
    a = sim.simulate(L.P, ti, ni, ex, cs, impact=imp)
    pa = port.run(L.P, a, sc, slots=c["slots"], start_t=s0, end_t=e1, tvmed=F.tvmed(20), skip_codes=c["skip"], initial=c["initial"],
                  weight=w, max_new=c["max_new"], gate=g)
    ta = time.time() - t0; t0 = time.time()
    b = R.simulate(P, ti, ni, asdict(ex), asdict(cs), impact=imp)
    pb = R.portfolio(P, b, sc, c["slots"], weight=w, max_new=c["max_new"], gate=g, adv20=adv, initial=c["initial"], start_t=s0, end_t=e1,
                     skip_codes=c["skip"])
    tb = time.time() - t0
    ea, eb = np.asarray(pa["equity"], np.float64)[s0:e1 + 1], np.asarray(pb["equity"], np.float64)[s0:e1 + 1]
    tka, tkb = np.asarray(pa["taken"], bool), np.asarray(pb["taken"], bool)
    both = tka & tkb
    na, nb = np.asarray(pa["notional"], np.float64), np.asarray(pb["notional"], np.float64)
    res = {"k": k, "cfg": {x: (y if x != "skip" else (None if y is None else len(y))) for x, y in c.items()}, "signals": int(ti.size),
           "taken_a": int(tka.sum()), "taken_b": int(tkb.sum()), "taken_diff": int((tka != tkb).sum()),
           "ordered_diff": int((np.asarray(pa["ordered"], bool) != np.asarray(pb["ordered"], bool)).sum()),
           "equity_max_rel": float(np.max(np.abs(ea - eb) / np.maximum(np.abs(eb), 1.0))),
           "final_a": float(ea[-1] / c["initial"] - 1), "final_b": float(eb[-1] / c["initial"] - 1),
           "notional_max_rel": float(np.max(np.abs(na[both] - nb[both]) / np.maximum(nb[both], 1.0))) if both.any() else 0.0,
           "sec": [round(ta, 1), round(tb, 1)]}
    res["ok"] = res["taken_diff"] == 0 and res["ordered_diff"] == 0 and res["equity_max_rel"] <= 1e-6 and res["notional_max_rel"] <= 1e-6
    out.append(res)
    print(k, c["rule"], c["entry"], c["off"], "slots", c["slots"], "w", c["weight"], "max_new", c["max_new"], "gate", c["gate"], "skip", res["cfg"]["skip"],
          "init", c["initial"], "| signals", ti.size, "taken", res["taken_a"], res["taken_b"], "diff", res["taken_diff"], "ordered diff", res["ordered_diff"],
          "equity rel %.2e notional rel %.2e" % (res["equity_max_rel"], res["notional_max_rel"]), "final %.4f %.4f" % (res["final_a"], res["final_b"]),
          "OK" if res["ok"] else "MISMATCH", res["sec"], flush=True)
json.dump(out, open(OUT / "port_diff.json", "w"), indent=1, default=str)
print("DONE portfolios", len(out), "all equal", all(r["ok"] for r in out), "mismatching", [r["k"] for r in out if not r["ok"]], "seconds", round(time.time() - t00))
