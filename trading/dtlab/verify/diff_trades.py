"""Trade by trade: sim.simulate against ref_sim.simulate on about 140,000 signals and many order rules."""
import multiprocessing as mp
from diff_common import *

ti, ni, grp = sample()
rng0 = np.random.default_rng(7)
ENTRIES = [("moo", 0.0), ("loo", -0.02), ("loo", -0.05), ("loo", 0.0), ("loo", 0.02), ("limit", -0.03), ("limit", -0.07), ("limit", 0.0), ("moc", 0.0)]
CFG = []
for i in range(216):
    e, off = ENTRIES[i % len(ENTRIES)]
    CFG.append(dict(entry=e, off=off, target=[0.03, 0.04, 0.05, 0.99][(i // 9) % 4], stop=[None, 0.05, 0.07, 0.03][(i // 36) % 4],
                    max_days=int(rng0.choice([1, 2, 3, 5, 10])), time_exit=str(rng0.choice(["moc", "moo"])),
                    cost=["BASE", "C2", "E0", "WORST", "TOUCH", "C0"][i % 6 if (i // 9) % 2 == 0 else (i // 9) % 6],
                    order=[1e7, 3e7, None][i % 3], per_signal=(i % 5 == 0)))
    if e == "moc" and CFG[-1]["max_days"] == 1 and CFG[-1]["time_exit"] == "moc":
        CFG[-1]["time_exit"] = "moo"                       # the engine refuses a sale in the buying auction
IMP = {q: np.asarray(L.impact(ti, ni, q), np.float64) for q in (1e7, 3e7)}
FL = ("entry_px", "exit_px", "gross", "net")


def one(k):
    c = CFG[k]
    rng = np.random.default_rng(1000 + k)
    off = tgt = None
    if c["per_signal"]:
        if c["entry"] in ("loo", "limit"):
            off = rng.choice([-0.08, -0.04, -0.02, -0.01, 0.0] + ([0.01, 0.03] if c["entry"] == "loo" else []), ti.size)
        tgt = rng.choice([0.03, 0.035, 0.04, 0.05], ti.size)
    imp = None if c["order"] is None else IMP[c["order"]]
    ex = sim.Exec(c["entry"], off=c["off"], target=c["target"], stop=c["stop"], max_days=c["max_days"], time_exit=c["time_exit"])
    cs = sim.VARIANTS[c["cost"]]
    t0 = time.time(); a = sim.simulate(L.P, ti, ni, ex, cs, off=off, target=tgt, impact=imp); ta = time.time() - t0
    t0 = time.time(); b = R.simulate(P, ti, ni, asdict(ex), asdict(cs), off=off, target=tgt, impact=imp); tb = time.time() - t0
    fa, fb = np.asarray(a["filled"], bool), np.asarray(b["filled"], bool)
    res = {"k": k, "cfg": c, "n": int(ti.size), "filled_a": int(fa.sum()), "filled_b": int(fb.sum()), "sec": [round(ta, 2), round(tb, 2)],
           "fill_mismatch": int((fa != fb).sum())}
    both = fa & fb
    bad = fa != fb
    for f in ("entry_t", "exit_t", "days"):
        d = both & (np.asarray(a[f]) != np.asarray(b[f])); res[f] = int(d.sum()); bad |= d
    d = both & (REASON[np.asarray(a["reason"])] != np.asarray(b["reason"])); res["reason"] = int(d.sum()); bad |= d
    for f in ("day1_target", "reopen_exit"):
        d = both & (np.asarray(a[f], bool) != np.asarray(b[f], bool)); res[f] = int(d.sum()); bad |= d
    for f in FL:
        x, y = np.asarray(a[f], np.float64), np.asarray(b[f], np.float64)
        tol = 1e-8 * np.maximum(np.abs(y), 1.0) if f.endswith("px") else 1e-9
        d = both & ~(np.abs(x - y) <= tol); res[f] = int(d.sum()); bad |= d
        res[f + "_maxdiff"] = float(np.nanmax(np.abs(x - y)[both])) if both.any() else 0.0
    res["any"] = int(bad.sum())
    res["by_group"] = [int((bad & (grp == g)).sum()) for g in range(3)]
    idx = np.nonzero(bad)[0][:6]
    res["examples"] = [{"i": int(i), "t": int(ti[i]), "date": str(L.dates[ti[i]]), "code": str(P["codes"][ni[i]]), "grp": int(grp[i]),
                        "a": {f: (float(a[f][i]) if f in FL else int(a[f][i])) for f in ("filled", "entry_t", "exit_t") + FL} | {"reason": str(REASON[a["reason"][i]])},
                        "b": {f: (float(b[f][i]) if f in FL else int(b[f][i])) for f in ("filled", "entry_t", "exit_t") + FL} | {"reason": str(b["reason"][i])},
                        "off": None if off is None else float(off[i]), "target": None if tgt is None else float(tgt[i])} for i in idx]
    return res


if __name__ == "__main__":
    print("signals", ti.size, "by group", np.bincount(grp).tolist(), "configs", len(CFG), flush=True)
    t0 = time.time(); out = []
    with mp.get_context("fork").Pool(4) as pool:
        for r in pool.imap_unordered(one, range(len(CFG))):
            out.append(r)
            if r["any"] or len(out) % 24 == 0:
                print(len(out), "cfg", r["k"], {k: v for k, v in r["cfg"].items()}, "filled", r["filled_a"], r["filled_b"], "mismatch", r["any"], r["by_group"], flush=True)
    out.sort(key=lambda r: r["k"])
    json.dump(out, open(OUT / "trades_diff.json", "w"), indent=1, default=str)
    tot = sum(r["n"] for r in out); fill = sum(r["filled_a"] for r in out); bad = sum(r["any"] for r in out)
    print("DONE comparisons", tot, "filled trades", fill, "mismatching signals", bad, "configs with a mismatch", sum(r["any"] > 0 for r in out),
          "seconds", round(time.time() - t0), flush=True)
    for f in ("fill_mismatch", "entry_t", "exit_t", "days", "reason", "day1_target", "reopen_exit") + FL:
        print("  ", f, sum(r[f] for r in out))
    print("   max abs diff", {f: max(r[f + "_maxdiff"] for r in out) for f in FL})
