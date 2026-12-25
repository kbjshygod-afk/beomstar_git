"""The only entry point for nominations and for the runs on the sealed periods.

    python -m dtlab.sealed --spec CAND.py --period NOMINATE --panel TRAIN_PANEL --registry nominations.json \
        --log sealed-runs.log --out OUT_DIR
    python -m dtlab.sealed --spec CAND.py --period VALID    --panel PANEL_TO_2024-06-28 --registry ... --log ... --out ...
    python -m dtlab.sealed --spec CAND.py --period HOLD     --panel PANEL_TO_2026-12-10 ...
    python -m dtlab.sealed --spec CAND.py --period FINAL    --panel PANEL_TO_2026-12-10 ...

A candidate spec file defines NAME, FAMILY, PARAMS (a flat dict holding every number of the rule) and
make(params) -> dict(sig=..., ex=..., and any of slots, weight, max_new, gate). Its hash (the file's
bytes) is its identity: one changed character is another candidate.

Rules enforced here (pre-registration section 6):
- NOMINATE runs the full train report with the look-ahead check on every day of the period and files the
  spec in the registry only if every train gate is met. At most 3 nominations in the whole project,
  at most 2 of one family, all filed before the first sealed run: after that the list is closed;
- a sealed run needs the engine and the spec exactly as nominated (hashes), and each (spec, period)
  runs once: the run is written to the log, with the panel's hash, BEFORE anything is computed, and
  a second call for the same pair is refused, whatever happened to the first. A fix made after a
  sealed run does not give the period back;
- VALID: the nominated specs, once each. HOLD: one spec in the whole project - the one with the
  highest lower bound of the C2 annual return on VALID among the specs that passed VALID, after
  every nominated spec has had its VALID run. FINAL (section 7, judged on 2022-01-03..2026-12-10,
  with the run from 2015-07-01 attached for information): only the spec that had the HOLD run;
- after "nothing passes" on VALID, or after the HOLD run (pass, fail or inconclusive), these periods
  are closed for every other spec.
The verdict is mechanical: pass / fail / inconclusive (too few trades; not a pass).

`--dry START END [TRAIN_MEAN_PCT]` runs the same code on any window of the TRAIN panel (to test this
tool) without the registry and the run-once rule; its result is marked "dry".
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path

import numpy as np

from . import gates, lab, panel

PERIODS = {"VALID": ("2022-01-03", "2024-06-28"), "HOLD": ("2024-07-01", "2026-12-10"), "FINAL": ("2022-01-03", "2026-12-10")}
FULL_START = "2015-07-01"            # the information run attached to FINAL starts here
MAX_SPECS = {"VALID": 3, "HOLD": 1, "FINAL": 1}
MAX_PER_FAMILY = 2
FAMILIES = {"A": "loo", "B": "moo", "C": "moo", "D": "limit", "E": "moc"}    # docs/.../families.md: family -> buy order


def file_hash(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def engine_hash() -> str:
    h = hashlib.sha256()
    for f in sorted(Path(__file__).parent.glob("*.py")):
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()[:16]


def load_spec(path):
    sp = importlib.util.spec_from_file_location("dtlab_candidate_" + file_hash(path), str(path))
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    for k in ("NAME", "FAMILY", "PARAMS", "make"):
        if not hasattr(mod, k):
            raise ValueError(f"the spec file has no {k}")
    return mod


def read_log(path) -> list:
    p = Path(path)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def allowed(period: str, h: str, registry: dict, log: list) -> str | None:
    """None when the run may start, else the reason it may not."""
    noms = registry.get("nominated", [])
    if len(noms) > MAX_SPECS["VALID"]:
        return f"the registry holds {len(noms)} nominations; at most {MAX_SPECS['VALID']} are allowed"
    if h not in [n["hash"] for n in noms]:
        return "this spec is not in the registry of nominations"
    if any(x["hash"] == h and x["period"] == period for x in log):
        return f"this spec has already been run on {period}"
    done = lambda per: {x["hash"]: x for x in log if x["period"] == per and x.get("status") == "done"}
    started = lambda per: {x["hash"] for x in log if x["period"] == per}
    if len(started(period) | {h}) > MAX_SPECS[period]:
        return f"{period} has been used by {len(started(period))} spec(s) already"
    if period == "HOLD":
        v = done("VALID")
        if started("VALID") != {n["hash"] for n in noms} or set(v) != started("VALID"):
            return "every nominated spec must finish its VALID run before the hold-out is opened"
        passed = {k: x for k, x in v.items() if x.get("verdict") == "pass"}
        if not passed:
            return "nothing passed VALID: the hold-out stays sealed"
        best = max(passed, key=lambda k: passed[k]["lcb_cagr_c2"])
        if h != best:
            return "the hold-out is for the VALID passer with the highest C2 lower bound, which is another spec"
    if period == "FINAL" and h not in done("HOLD"):
        return "the final run is for the spec that had the hold-out run"
    return None


def nominate(spec_path, panel_dir, registry_path, log_path, out_dir) -> dict:
    """File a candidate. The registry entry is written only when every train gate is met."""
    spec = load_spec(spec_path)
    h, eng, reg_p = file_hash(spec_path), engine_hash(), Path(registry_path)
    registry = json.loads(reg_p.read_text()) if reg_p.exists() else {"nominated": []}
    noms = registry["nominated"]
    if read_log(log_path):
        raise SystemExit("REFUSED: a sealed run has started; the list of nominations is closed")
    if any(n["hash"] == h for n in noms):
        raise SystemExit("REFUSED: this spec is already nominated")
    if len(noms) >= MAX_SPECS["VALID"]:
        raise SystemExit(f"REFUSED: {len(noms)} nominations are filed; at most {MAX_SPECS['VALID']} are allowed")
    if sum(n["family"] == spec.FAMILY for n in noms) >= MAX_PER_FAMILY:
        raise SystemExit(f"REFUSED: family {spec.FAMILY} already has {MAX_PER_FAMILY} nominations")
    entry = spec.make(dict(spec.PARAMS))["ex"].entry
    if FAMILIES.get(spec.FAMILY) != entry:
        raise SystemExit(f"REFUSED: family {spec.FAMILY!r} with a {entry} order is not one of the registered families {FAMILIES}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    L = lab.Lab(panel_dir, log=out / "trials-nominate.jsonl", family=spec.FAMILY)
    rep = gates.train_report(L, spec.make, dict(spec.PARAMS), name=spec.NAME, cuts=None)     # None: every day of the period
    rep.update({"spec": spec.NAME, "hash": h, "engine": eng, "panel": L.panel_hash()})
    (out / f"NOMINATE_{spec.NAME}_{h}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str))
    la = rep.get("lookahead") or {}
    if not (la.get("ok") and la.get("every_day")):
        raise SystemExit("REFUSED: the look-ahead check did not cover every day of the period; nothing nominated")
    if not rep["gates"]["all"]:
        failed = ",".join(k for k, v in rep["gates"].items() if k.startswith("T") and not v)
        raise SystemExit(f"REFUSED: the train gates are not all met ({failed}); report filed, nothing nominated")
    noms.append({"name": spec.NAME, "family": spec.FAMILY, "hash": h, "engine": eng, "panel": L.panel_hash(),
                 "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "params": dict(spec.PARAMS),
                 "train_mean_pct": rep["taken"]["mean_net_pct"], "train_lcb_cagr_c2": rep["lcb_cagr_c2"],
                 "lookahead": rep["lookahead"]})
    reg_p.write_text(json.dumps(registry, ensure_ascii=False, indent=1))
    return rep


def evaluate(L, spec, period: str, train_mean_pct: float | None, split=gates.SPLIT) -> dict:
    """The run and its gates. period: 'VALID', 'HOLD' or 'FINAL' (which set of gates applies)."""
    params, cfg = dict(spec.PARAMS), spec.make(dict(spec.PARAMS))
    if period == "FINAL":
        rep = gates.final_gates(L, spec.make, params, name=spec.NAME, split=split)
        rep["verdict"] = "pass" if rep["final"]["all"] else "fail"
        rep["index"] = bool(rep["final"]["index"])
        return rep
    res = gates._run(L, spec.NAME, cfg, check=True, keep=True, params=params, variants=("C2", "E0", "WORST"), kind="sealed")
    rep = {k: v for k, v in res.items() if not k.startswith("_")}
    if "portfolio" not in res:
        rep.update({"gates": {"all": False}, "verdict": "inconclusive"})
        return rep
    tr, pf = res["_trades"], res["_pf"]
    tk = pf["taken"]
    eq_c2 = np.concatenate([[pf["initial"]], res["_pfs"]["C2"]["equity"][L.start_t:]])
    rep["lcb_cagr_c2"] = gates.boot_cagr_lcb(eq_c2, gates.span_years(L))
    rep["lcb_mean_net_pct"] = gates.boot_mean_lcb(tr["net"][tk], tr["entry_t"][tk], lab.block_rows(cfg["ex"].max_days)) * 100
    cn = gates.close_noise(L, cfg, params, centre=res) if cfg["ex"].entry == "moc" else None
    rep["close_noise"] = cn
    if period == "VALID":
        rows = []
        for k, vals in gates.auto_neighbors(params).items():
            for v in vals:
                p = dict(params, **{k: v})
                r = gates._run(L, f"{k}={v}", spec.make(p), params=p, variants=(), kind="neighbour")
                rows.append({"param": k, "value": v, "mean_net_pct": r.get("taken", {}).get("mean_net_pct"), "n": r.get("taken", {}).get("n", 0)})
        share = float(np.mean([(x["mean_net_pct"] or -1) > 0 for x in rows])) if rows else None
        rep["neighbors"], rep["neighbors_positive"] = rows, share
        g = lab.valid_gates(res, train_mean_pct, share, None if cn is None else cn["T14"])
        rep["verdict"] = "pass" if g["all"] else "fail"
    else:
        g = lab.hold_gates(res, rep["lcb_mean_net_pct"])          # the noise test is reported here, not a hold-out gate
        rep["verdict"] = "inconclusive" if g["inconclusive"] else ("pass" if g["all"] else "fail")
    rep["gates"] = g
    rep["index"] = bool(g.get("index"))
    return rep


def run_period(spec_path, period, panel_dir, registry_path=None, log_path=None, out_dir=None, dry=None) -> dict:
    spec = load_spec(spec_path)
    h, eng = file_hash(spec_path), engine_hash()
    start, end = dry[:2] if dry else PERIODS[period]
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if not dry:
        registry = json.loads(Path(registry_path).read_text())
        why = allowed(period, h, registry, read_log(log_path))
        if why:
            raise SystemExit(f"REFUSED: {why}")
        nom = next(n for n in registry["nominated"] if n["hash"] == h)
        if nom.get("engine") != eng:
            raise SystemExit("REFUSED: the engine differs from the one the nomination was filed with")
        train_mean = nom["train_mean_pct"]
        with Path(log_path).open("a") as fh:               # written before anything is computed
            fh.write(json.dumps({"time": stamp(), "period": period, "name": spec.NAME, "hash": h, "engine": eng,
                                 "panel": panel.fingerprint(panel_dir), "status": "started"}) + "\n")
    else:
        train_mean = float(dry[2]) if len(dry) > 2 else 0.0
    trials = out / ("trials-dry.jsonl" if dry else "trials-sealed.jsonl")
    L = lab.Lab(panel_dir, log=trials, family=spec.FAMILY, start=start, end=end, allow_sealed=not dry)
    if str(L.dates[-1])[:10] != end:
        raise SystemExit(f"the panel ends on {str(L.dates[-1])[:10]}, not on the period's last day {end}")
    split = gates.SPLIT if not dry else str(L.dates[(L.start_t + L.T - 1) // 2])[:10]
    rep = evaluate(L, spec, period, train_mean, split)
    if period == "FINAL":                                  # for information: the same rule from the first train day
        Lf = lab.Lab(panel_dir, log=trials, family=spec.FAMILY, start=FULL_START if not dry else str(L.dates[max(L.start_t - 250, 0)])[:10],
                     end=end, allow_sealed=not dry)
        cfg = spec.make(dict(spec.PARAMS))
        rf = gates._run(Lf, spec.NAME + " full", cfg, check=False, params=dict(spec.PARAMS), variants=("C2", "E0", "WORST"), kind="final-info")
        rep["full_period"] = {k: rf.get(k) for k in ("period", "taken", "portfolio", "variants", "concentration")}
    rep.update({"spec": spec.NAME, "hash": h, "engine": eng, "period_name": period, "dry": bool(dry),
                "window": [start, str(L.dates[L.end_t])[:10], end]})
    (out / f"{'dry_' if dry else ''}{period}_{spec.NAME}_{h}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=str))
    if not dry:
        with Path(log_path).open("a") as fh:
            fh.write(json.dumps({"time": stamp(), "period": period, "name": spec.NAME, "hash": h, "engine": eng, "status": "done",
                                 "verdict": rep["verdict"], "index": rep.get("index"), "lcb_cagr_c2": rep.get("lcb_cagr_c2")}) + "\n")
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--period", required=True, choices=["NOMINATE"] + sorted(PERIODS))
    ap.add_argument("--panel", required=True)
    ap.add_argument("--registry")
    ap.add_argument("--log")
    ap.add_argument("--out", required=True)
    ap.add_argument("--dry", nargs="+", metavar="X", help="START END [TRAIN_MEAN_PCT]: a test run on any window of the train panel, outside the rules")
    a = ap.parse_args(argv)
    if not a.dry and not (a.registry and a.log):
        ap.error("--registry and --log are required")
    if a.period == "NOMINATE":
        rep = nominate(a.spec, a.panel, a.registry, a.log, a.out)
        print(f"NOMINATED {rep['spec']} {rep['hash']}: train gates {rep['gates']['n_met']} met, look-ahead check on {rep['lookahead']['cuts']} days")
        return 0
    rep = run_period(a.spec, a.period, a.panel, a.registry, a.log, a.out, a.dry)
    g = rep.get("final") if a.period == "FINAL" else rep.get("gates", {})
    print(f"{rep['period_name']}{' (dry)' if rep['dry'] else ''} {rep['spec']} {rep['hash']}: {rep['verdict'].upper()}  "
          + " ".join(f"{k}={'ok' if v else 'NO'}" for k, v in g.items() if k not in ("all", "n_met", "inconclusive")))
    print("beats the index:", "yes" if rep.get("index") else "no")
    return 0


if __name__ == "__main__":
    sys.exit(main())
