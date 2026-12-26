"""Slower gate checks for a short-listed configuration: plateau (T10), placebo (T12), staggered starts
(T13), closing-auction noise (T14), bootstrap lower bounds, the full train report and the owner
criteria of the full-period run. See docs/redesign-2026-12/daytrade/prereg.md.

A configuration is described by `make(params) -> dict(sig=..., ex=..., and any of slots, weight,
max_new, gate)`, with `params` a flat dict that holds EVERY number of the rule.
"""
from __future__ import annotations

import json

import numpy as np

from . import feat, lab, sim

SEED = 20261225
BOOT = 10000
SPLIT = "2024-06-28"                 # last day of the first part of the out-of-sample span (the end of VALID)
# Official close / last price before 15:20 - 1, by the day's change at that moment: (upper bound of the
# change, mean, standard deviation). Measured on 5-minute bars of the 600 most liquid common stocks,
# 58 sessions 2026-09-30..2026-12-24, 22,380 stock-days (tools/intraday_probe.py).
CLOSE_NOISE = ((-0.10, 0.0071, 0.0137), (-0.05, 0.0024, 0.0094), (-0.02, 0.0015, 0.0078), (0.02, 0.0006, 0.0066),
               (0.05, 0.0001, 0.0077), (0.10, -0.0003, 0.0086), (np.inf, -0.0002, 0.0153))


def _run(L, name, cfg, **kw):
    """One run of a configuration. Every run goes to the lab's trial log; `kind` says what it was for."""
    cfg = dict(cfg)
    return L.run(name, cfg.pop("sig"), cfg.pop("ex"), check=kw.pop("check", 2), kind=kw.pop("kind", "aux"), **cfg, **kw)


def _gate_lab(L, what: str) -> None:
    if L.scratch or not L.floor or L.log is None:
        raise ValueError(f"{what} needs a logged Lab with the floor universe on (not a scratch lab)")
    if L.account != lab.K0:
        raise ValueError(f"{what} runs on the account K0 = {lab.K0:.0f} KRW only")


def auto_neighbors(params: dict) -> dict:
    """One step down and one step up for every number of `params`, the others fixed: 20% of the value
    for a continuous number; 1 for a whole number up to 5 and 20% (rounded, at least 1) above; 1 slot
    up to 10 slots and 2 above. 'target' is left out: it is always tried at 3, 4 and 5%."""
    out = {}
    for k, v in params.items():
        if not lab._is_number(v) or k == "target":
            continue
        if isinstance(v, (int, np.integer)):
            step = (1 if v <= 10 else 2) if k == "slots" else (1 if abs(v) <= 5 else max(1, int(round(0.2 * abs(v)))))
            out[k] = [x for x in (int(v) - step, int(v) + step) if x >= 1 or v < 1]
        else:
            out[k] = [float(v) * 0.8, float(v) * 1.2]
    return out


def plateau(L, make, params: dict, neighbors: dict | None = None, targets=(0.03, 0.04, 0.05), centre=None) -> dict:
    """T10. neighbors: {param name: [lower value, upper value]} (default: auto_neighbors). The target is
    always tried at 3 / 4 / 5 % (the params key must be 'target'). centre: the centre's run, if the
    caller has it already."""
    given = neighbors is not None
    neighbors = auto_neighbors(params) if neighbors is None else neighbors
    centre = _run(L, "centre", make(params), params=params, kind="run") if centre is None else centre
    c = centre["taken"]["mean_net_pct"]
    same = lambda r: (r.get("taken", {}).get("n"), r.get("taken", {}).get("mean_net_pct"), r.get("portfolio", {}).get("total")) == \
        (centre["taken"].get("n"), c, centre.get("portfolio", {}).get("total"))
    rows, echo = [], {}
    for k, vals in neighbors.items():
        for v in vals:
            p = dict(params, **{k: v})
            r = _run(L, f"{k}={v}", make(p), params=p, kind="neighbour")
            rows.append({"param": k, "value": v, "mean_net_pct": r.get("taken", {}).get("mean_net_pct"),
                         "total": r.get("portfolio", {}).get("total"), "n": r.get("taken", {}).get("n", 0)})
            echo.setdefault(k, []).append(same(r))
    tg = []
    for t in targets:
        p = dict(params, target=t)
        r = _run(L, f"target={t}", make(p), params=p, kind="target")
        tg.append({"target": t, "mean_net_pct": r.get("taken", {}).get("mean_net_pct"), "total": r.get("portfolio", {}).get("total")})
        if abs(t - float(params.get("target", t))) > 1e-12:
            echo.setdefault("target", []).append(same(r))
    # a number whose every changed value reproduces the centre run exactly is not a parameter of the
    # rule (the configuration function ignores it): the rule under test is not the declared one
    dead = sorted(k for k, v in echo.items() if v and all(v))
    means = np.array([x["mean_net_pct"] if x["mean_net_pct"] is not None else -9.0 for x in rows])
    tots = np.array([x["total"] if x["total"] is not None else -1.0 for x in rows])
    per = {}
    for x in rows:
        per.setdefault(x["param"], []).append(x["mean_net_pct"] if x["mean_net_pct"] is not None else -9.0)
    both_weak = sum(1 for v in per.values() if len(v) == 2 and all(m < 0.7 * c for m in v))
    out = {"centre_mean_net_pct": c, "neighbors": rows, "targets": tg,
           "P1": bool(len(rows) and np.mean((means > 0) & (tots > 0)) >= 0.8),
           "P2": bool(len(rows) and np.median(means) >= 0.6 * c),
           "P3": bool(len(rows) and means.min() >= -0.10),
           "P4": bool(all((x["mean_net_pct"] if x["mean_net_pct"] is not None else -1) > 0 and (x["total"] if x["total"] is not None else -1) > 0
                          for x in tg)),
           "P5": bool(both_weak <= len(per) / 2)}
    out["dead_params"] = dead
    out["own_neighbors"] = bool(given)          # neighbours chosen by the caller: a diagnostic, never the gate
    out["T10"] = bool(out["P1"] and out["P2"] and out["P3"] and out["P4"] and out["P5"] and not dead and not given)
    out["positive_share"] = float(np.mean((means > 0) & (tots > 0))) if len(rows) else None
    out["positive_mean_share"] = float(np.mean(means > 0)) if len(rows) else None
    return out


def placebo(L, r: dict, taken, ex, draws=1000, weight=0.1) -> dict:
    """T12. Every taken trade is replaced by a random floor-universe stock on a random signal day of
    the same calendar year on which the same order would have FILLED (same order type and exits; a
    per-signal order offset is replaced by its median), so a placebo set has as many trades per year
    as the real one. Met when the taken-trade mean is above the 95th percentile of the `draws`
    placebo means. The same-date placebo (random universe stocks that would have filled on the
    trades' own signal days) is reported for attribution only: it separates stock selection from
    timing."""
    tk = np.asarray(taken, bool) & r["filled"]
    if not tk.any():
        return {"T12": False, "draws": 0}
    real_mean = float(r["net"][tk].mean())
    U = np.array(L.F.universe(), bool)
    U[: L.start_t] = False
    U[L.end_t + 1:] = False
    ut, un = np.nonzero(U)
    off = None if ex.entry not in ("loo", "limit") else np.full(ut.size, float(np.median(r["off"][tk])))
    pool = sim.simulate(L.P, ut, un, ex, sim.BASE, impact=L.impact(ut, un, L.account * weight), off=off)
    f = np.nonzero(pool["filled"])[0]
    ft, fnet = ut[f], pool["net"][f]                                   # signal day (ascending) and net return of every fillable cell
    fy = L.dates[ft].astype("datetime64[Y]").astype(int)
    st = r["sig_t"][tk]
    sy = L.dates[st].astype("datetime64[Y]").astype(int)
    rng = np.random.default_rng(SEED)
    tot_year, tot_same, n_year, n_same = np.zeros(draws), np.zeros(draws), 0, 0
    for y in np.unique(sy):                                             # (a) the gate
        cells, k = np.nonzero(fy == y)[0], int((sy == y).sum())
        if cells.size:
            tot_year += fnet[cells[rng.integers(0, cells.size, size=(draws, k))]].sum(axis=1)
            n_year += k
    days, counts = np.unique(st, return_counts=True)                   # (b) attribution only
    lo, hi = np.searchsorted(ft, days, side="left"), np.searchsorted(ft, days, side="right")
    for a_, b_, k in zip(lo, hi, counts):
        if b_ > a_:
            tot_same += fnet[a_ + rng.integers(0, b_ - a_, size=(draws, int(k)))].sum(axis=1)
            n_same += int(k)
    year_means = tot_year / n_year if n_year else np.array([])
    same_means = tot_same / n_same if n_same else np.array([])
    p95 = float(np.quantile(year_means, 0.95)) if year_means.size else float("nan")
    return {"real_mean_net_pct": real_mean * 100, "placebo_mean_pct": float(year_means.mean()) * 100 if year_means.size else None,
            "placebo_p95_pct": p95 * 100, "draws": int(year_means.size), "T12": bool(real_mean > p95),
            "pool_fill_rate": float(pool["filled"].mean()), "pool_mean_pct": float(fnet.mean()) * 100 if fnet.size else None,
            "same_date_mean_pct": float(same_means.mean()) * 100 if same_means.size else None,
            "same_date_p95_pct": float(np.quantile(same_means, 0.95)) * 100 if same_means.size else None,
            "same_date_trades": n_same}


def pre_auction_panel(P: dict, rng) -> dict:
    """The panel with every close replaced by a simulated last price before the closing auction:
    close / (1 + m), kept inside the day's low..high. m is drawn from CLOSE_NOISE, whose rows are
    indexed by the day's change AT 15:19: the row is chosen for the change implied by a first draw
    from the row of the final change (same random number), so a stock that closed just inside a
    band but stood outside it at 15:19 gets the right row. Everything else (reference prices, the
    next day's bars) is unchanged. Earlier closes are perturbed as well, which a live signal would
    know exactly: for a signal that uses returns over several days the test is harsher than reality."""
    c = np.asarray(P["close"], np.float64)
    ref = np.asarray(P["ref"], np.float64)
    trd = np.asarray(P["tradable"])
    with np.errstate(divide="ignore", invalid="ignore"):
        chg = np.where(trd & (ref > 0), c / np.where(ref > 0, ref, 1.0) - 1.0, 0.0)
    edges = np.array([x[0] for x in CLOSE_NOISE])
    mu_, sd_ = np.array([x[1] for x in CLOSE_NOISE]), np.array([x[2] for x in CLOSE_NOISE])
    z = rng.standard_normal(c.shape)
    b0 = np.searchsorted(edges, chg, side="left")
    m0 = mu_[b0] + sd_[b0] * z
    b1 = np.searchsorted(edges, (1.0 + chg) / (1.0 + m0) - 1.0, side="left")
    m = mu_[b1] + sd_[b1] * z
    pre = np.clip(c / (1.0 + m), np.asarray(P["low"], np.float64), np.asarray(P["high"], np.float64))
    out = dict(P)
    out["close"] = np.where(trd, pre, c)
    return out


def close_noise(L, cfg: dict, params=None, draws=20, centre=None) -> dict:
    """T14 / V8, closing-auction entries only. The order must be sent before the closing auction, so
    signals, scores and the gate are rebuilt on simulated 15:19 prices while every trade is still
    filled at the real close and the portfolio takes its slots as usual. Met when the mean over the
    draws of the taken-trade mean is above 0 and at least 60% of the unperturbed value, and at least
    80% of the draws are positive. cfg: make(params); centre: the unperturbed run, if at hand."""
    centre = _run(L, "centre", cfg, params=params, variants=(), check=False, kind="run") if centre is None else centre
    real_mean = centre.get("taken", {}).get("mean_net_pct")
    ti, ni, _, _ = L.signals(cfg["sig"])
    real_cells = np.zeros((L.T, L.F.N), bool)
    real_cells[ti, ni] = True
    rng = np.random.default_rng(SEED)
    means, kept, counts = [], [], []
    for i in range(draws):
        Fd = feat.Feat(pre_auction_panel(L.P, rng))
        r = _run(L, f"noise {i}", cfg, params=params, variants=(), check=False, signal_features=Fd, kind="noise")
        t2, n2, _, _ = L.signals(cfg["sig"], Fd)
        means.append(r.get("taken", {}).get("mean_net_pct", -100.0))
        kept.append(float(real_cells[t2, n2].sum() / max(ti.size, 1)))
        counts.append(int(t2.size))
    means = np.array(means)
    ok = bool(real_mean is not None and means.mean() > 0 and means.mean() >= 0.6 * real_mean and (means > 0).mean() >= 0.8)
    return {"real_mean_net_pct": real_mean, "noisy_mean_net_pct": float(means.mean()), "noisy_min_net_pct": float(means.min()),
            "draws_positive": int((means > 0).sum()), "signals_kept": float(np.mean(kept)),
            "signals_real": int(ti.size), "signals_noisy": int(np.mean(counts)), "draws": int(draws), "T14": ok}


def staggered(L, make, params, n=20, span=0.5) -> dict:
    """T13 (first half): the portfolio started on n different days must end positive every time. The
    starts are spread evenly over the first `span` of the signal period (positions live a few rows,
    so starts a few rows apart become the same portfolio within weeks and test nothing)."""
    rows = L.end_t - L.start_t + 1
    shifts = sorted({int(round(i * span * rows / n)) for i in range(n)})
    tots = []
    for sh in shifts:
        r = _run(L, f"start+{sh}", make(params), params=params, start_shift=sh, variants=(), check=False, kind="staggered")
        tots.append(r.get("portfolio", {}).get("total", -1.0))
    return {"shifts": shifts, "totals": [float(x) for x in tots], "min": float(min(tots)), "T13": bool(min(tots) > 0)}


def boot_mean_lcb(net, day, block=1, B=BOOT, q=0.05) -> float:
    """Lower bound of the mean trade return, resampling whole blocks of `block` entry rows."""
    net = np.asarray(net, float)
    u, inv = np.unique(np.asarray(day) // max(int(block), 1), return_inverse=True)
    s = np.bincount(inv, weights=net)
    c = np.bincount(inv).astype(float)
    rng = np.random.default_rng(SEED)
    out = np.empty(B)
    for a in range(0, B, 1000):
        idx = rng.integers(0, len(u), size=(min(1000, B - a), len(u)))
        out[a:a + idx.shape[0]] = s[idx].sum(axis=1) / c[idx].sum(axis=1)
    return float(np.quantile(out, q))


def span_years(L) -> float:
    """Calendar length of the lab's period in years, as port.metrics measures it."""
    return max((L.dates[L.end_t] - L.dates[L.start_t]).astype("timedelta64[D]").astype(int) / 365.25, 1e-9)


def boot_cagr_lcb(equity, years, B=BOOT, block=10, q=0.05) -> float:
    """Lower bound of the annualised return from a stationary bootstrap (mean block `block` rows) of
    the daily returns of an equity curve that covers `years` calendar years."""
    eq = np.asarray(equity, float)
    eq = eq[~np.isnan(eq)]
    lr = np.log(eq[1:] / eq[:-1])
    n = lr.size
    rng = np.random.default_rng(SEED)
    out = np.empty(B)
    pos = np.arange(n)[None, :]
    for a in range(0, B, 500):
        k = min(500, B - a)
        new = rng.random((k, n)) < 1.0 / block
        new[:, 0] = True
        start = rng.integers(0, n, size=(k, n))
        run_pos = np.maximum.accumulate(np.where(new, pos, 0), axis=1)        # column where the current run began
        ix = (np.take_along_axis(start, run_pos, axis=1) + pos - run_pos) % n
        out[a:a + k] = np.exp(lr[ix].sum(axis=1) / years) - 1
    return float(np.quantile(out, q))


def train_report(L, make, params: dict, name="candidate", cuts=100) -> dict:
    """All train gates of one configuration (T1-T14). Slow: about 40-70 runs. The neighbours of the
    plateau come from `params` (auto_neighbors); the look-ahead check uses `cuts` cut days (None =
    every day of the period, which a nomination needs)."""
    _gate_lab(L, "train_report")
    cfg = make(params)
    w = cfg.get("weight") or 1.0 / cfg.get("slots", 10)
    base = _run(L, name, cfg, check=cuts, keep=True, kind="run", params=params, variants=("C2", "E0", "WORST", "TOUCH"),
                note="train_report")
    if "gates" not in base:
        return {k: v for k, v in base.items() if not k.startswith("_")} | {"gates": {"all": False}}
    g = dict(base["gates"])
    tr, pf = base["_trades"], base["_pf"]
    tk = pf["taken"]
    pl = plateau(L, make, params, centre=base)
    pc = placebo(L, tr, tk, cfg["ex"], weight=w)
    stg = staggered(L, make, params)
    g.update({"T10": pl["T10"], "T12": pc["T12"], "T13": bool(stg["T13"] and base["trades"]["mean_net_pct"] > 0)})
    cn = close_noise(L, cfg, params, centre=base) if cfg["ex"].entry == "moc" else None
    if cn is not None:
        g["T14"] = cn["T14"]
    for k in ("all", "n_met"):
        g.pop(k, None)
    g = {k: bool(v) for k, v in g.items()}
    g["all"] = all(g.values())
    g["n_met"] = int(sum(v for k, v in g.items() if k.startswith("T")))
    rep = {k: v for k, v in base.items() if not k.startswith("_")}
    rep.update({"gates": g, "plateau": pl, "placebo": pc, "staggered": stg, "close_noise": cn,
                "all_signals_mean_net_pct": base["trades"]["mean_net_pct"],
                "lcb_mean_net_pct": boot_mean_lcb(tr["net"][tk], tr["entry_t"][tk], lab.block_rows(cfg["ex"].max_days)) * 100,
                "lcb_cagr_base": boot_cagr_lcb(np.concatenate([[pf["initial"]], pf["equity"][L.start_t:]]), span_years(L)),
                "lcb_cagr_c2": boot_cagr_lcb(np.concatenate([[pf["initial"]], base["_pfs"]["C2"]["equity"][L.start_t:]]), span_years(L))})
    return rep


def final_gates(L, make, params: dict, name="final", split=SPLIT) -> dict:
    """The criteria of pre-registration section 7 on ONE continuous run over the lab's period (BASE;
    the out-of-sample span 2022-01-03..2026-12-10 for the verdict). The parts are windows of that run
    (equity is not reset): up to `split` and after it. "all" = the profit criteria; "index" = the
    index comparisons (the "beats the index" label, not part of "all"). WORST is reported only."""
    _gate_lab(L, "final_gates")
    cfg = make(params)
    ts = int(np.searchsorted(L.dates, np.datetime64(split), side="right")) - 1

    def one(tag, account=None, **kw):
        r = L.run(f"{name}{tag}", cfg["sig"], cfg["ex"], check=kw.pop("check", False), keep=True, kind="final", params=params,
                  account=account, **{k: v for k, v in cfg.items() if k not in ("sig", "ex")}, **kw)
        if "portfolio" not in r:
            return r, {}, {"O1": False, "O2": False, "O3a": False}, False
        pf, s0, e1 = r["_pf"], L.start_t, L.T - 1
        eq = np.concatenate([[pf["initial"]], pf["equity"][s0:]])          # eq[i] = equity after day s0 + i - 1
        single = r["portfolio"]["single_market"]
        win = {}
        for key, (a_, b_) in {"whole": (s0, e1), "part1": (s0, ts), "part2": (ts + 1, e1)}.items():
            win[key] = None if not (s0 <= a_ <= b_ <= e1) else {"total": float(eq[b_ - s0 + 1] / eq[a_ - s0] - 1),
                                                               "index": L.required_bench(single, a_, b_)}
        con = r["concentration"]
        o = {"O1": all(v is not None and v["total"] > 0 for v in win.values()),               # profit in the whole span and in each part
             "O2": r["portfolio"]["mdd"] >= -0.25, "O3a": con["ex_top5_codes_krw"] > 0}
        ix = all(v is not None and v["total"] > v["index"] for v in win.values())            # ... and above the index in each
        return r, win, o, ix

    whole, win, o, ix = one("", check=True, variants=("C2", "E0", "WORST"))
    rep = {k: v for k, v in whole.items() if not k.startswith("_")}
    if "portfolio" not in whole:
        rep["final"] = {"all": False, "index": False}
        return rep
    ex5 = one(" ex-top5", skip_codes=whole["concentration"]["top5_code_columns"], variants=())[0]
    o["O3b"] = "portfolio" in ex5 and ex5["portfolio"]["total"] > 0
    k3, win3, o3, ix3 = one(" 3x", account=3 * L.account, variants=())
    k3x = one(" 3x ex-top5", account=3 * L.account, skip_codes=k3.get("concentration", {}).get("top5_code_columns"), variants=())[0]
    o3["O3b"] = "portfolio" in k3x and k3x["portfolio"]["total"] > 0
    pf, con, var, tk = whole["portfolio"], whole["concentration"], whole["variants"], whole["taken"]
    ys = [pf["by_year"][y] for y in sorted(pf["by_year"])]
    extra = {
        "cost_stress": var["C2"]["total"] > 0,                              # twice the cost stress over the whole span
        "fill_stress": lab._blend(tk, var) > 0,                             # half of the entry-day target fills that only BASE counts lost
        "ex_top5_days": con["ex_top5_days_krw"] > 0,
        "month_share": con["max_month_share"] is not None and con["max_month_share"] <= 0.25,
        "code_share": con["max_code_share"] is not None and con["max_code_share"] <= 0.10,
        "years": len(ys) >= 2 and sum(v <= 0 for v in ys) <= 1 and min(ys) >= -0.12,   # at most one losing calendar year, none below -12%
        "three_times_account": all(o3.values()),
    }
    g = {k: bool(v) for k, v in {**o, **extra}.items()}
    g["all"] = all(g.values())
    # the "beats the index" label: above the index in the whole span and in each part, at 1x and 3x
    # the account, and an annual return at least 2 points above the index's
    g["index"] = bool(ix and ix3 and pf["cagr"] >= pf["bench_req_cagr"] + 0.02)
    rep.update({"final": g, "windows": win, "windows_3x": win3, "final_3x": {k: bool(v) for k, v in o3.items()},
                "ex_top5_total": ex5.get("portfolio", {}).get("total"), "ex_top5_total_3x": k3x.get("portfolio", {}).get("total"),
                "worst": {k: var["WORST"][k] for k in ("total", "mdd", "mean_net_pct")}})
    return rep
