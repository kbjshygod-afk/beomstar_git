"""Slower train-gate checks for a short-listed configuration: plateau (T10), placebo (T12), staggered
starts (T13), bootstrap lower bounds. See docs/redesign-2026-12/daytrade/prereg.md.

A configuration is described by `make(params) -> dict(sig=..., ex=..., and any of slots, weight,
max_new, gate, bench)`, with `params` a flat dict of its numeric parameters.
"""
from __future__ import annotations

import numpy as np

from . import feat, lab, sim

SEED = 20261225
# Official close / last price before 15:20 - 1, by the day's change at that moment: (upper bound of the
# change, mean, standard deviation). Measured on 5-minute bars of the 600 most liquid common stocks,
# 58 sessions 2026-09-30..2026-12-24, 22,380 stock-days (tools/intraday_probe.py).
CLOSE_NOISE = ((-0.10, 0.0071, 0.0137), (-0.05, 0.0024, 0.0094), (-0.02, 0.0015, 0.0078), (0.02, 0.0006, 0.0066),
               (0.05, 0.0001, 0.0077), (0.10, -0.0003, 0.0086), (np.inf, -0.0002, 0.0153))


def _run(L, name, cfg, **kw):
    cfg = dict(cfg)
    return L.run(name, cfg.pop("sig"), cfg.pop("ex"), check=kw.pop("check", False), log=kw.pop("log", False), **cfg, **kw)


def plateau(L, make, params: dict, neighbors: dict, targets=(0.03, 0.04, 0.05)) -> dict:
    """neighbors: {param name: [lower value, upper value]} (one step down / up, others fixed).
    The target is always tried at 3 / 4 / 5 % (the params key must be 'target')."""
    centre = _run(L, "centre", make(params), check=True)
    c = centre["taken"]["mean_net_pct"]
    rows = []
    for k, vals in neighbors.items():
        for v in vals:
            p = dict(params, **{k: v})
            r = _run(L, f"{k}={v}", make(p))
            rows.append({"param": k, "value": v, "mean_net_pct": r.get("taken", {}).get("mean_net_pct"),
                         "total": r.get("portfolio", {}).get("total"), "n": r.get("taken", {}).get("n", 0)})
    tg = []
    for t in targets:
        r = _run(L, f"target={t}", make(dict(params, target=t)))
        tg.append({"target": t, "mean_net_pct": r.get("taken", {}).get("mean_net_pct"), "total": r.get("portfolio", {}).get("total")})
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
           "P4": bool(all((x["mean_net_pct"] or -1) > 0 for x in tg)),
           "P5": bool(both_weak <= len(per) / 2)}
    out["T10"] = bool(out["P1"] and out["P2"] and out["P3"] and out["P4"] and out["P5"])
    out["positive_share"] = round(float(np.mean((means > 0) & (tots > 0))), 3) if len(rows) else None
    return out


def placebo(L, sig, ex, draws=200, min_tv=3e9, weight=0.1) -> dict:
    """Random universe stocks on the same signal days, the same number per day. T12: the real
    all-signals mean net return must be above the 95th percentile of the placebo means."""
    ti, ni, sc, extras = L.signals(sig)
    real = L.simulate(ti, ni, ex, sim.BASE, extras, L.account * weight)
    real_mean = float(np.nanmean(real["net"])) if real["filled"].any() else float("nan")
    U = L.F.universe(min_tv)
    rng = np.random.default_rng(SEED)
    days, counts = np.unique(ti, return_counts=True)
    pools = {int(d): np.nonzero(U[d])[0] for d in days}
    means = []
    for _ in range(draws):
        pt, pn = [], []
        for d, c in zip(days, counts):
            pool = pools[int(d)]
            if pool.size == 0:
                continue
            pn.append(rng.choice(pool, size=min(int(c), pool.size), replace=False))
            pt.append(np.full(pn[-1].size, d))
        pt, pn = np.concatenate(pt), np.concatenate(pn)
        ex_p = {k: None for k in ()}
        r = sim.simulate(L.P, pt, pn, ex, sim.BASE, impact=L.impact(pt, pn, L.account * weight),
                         off=None if "off" not in extras else np.full(pt.size, float(np.median(extras["off"]))),
                         target=None if "target" not in extras else np.full(pt.size, float(np.median(extras["target"]))))
        if r["filled"].any():
            means.append(float(np.nanmean(r["net"])))
    means = np.array(means)
    p95 = float(np.quantile(means, 0.95)) if means.size else float("nan")
    return {"real_mean_net_pct": round(real_mean * 100, 4), "placebo_mean_pct": round(float(means.mean()) * 100, 4) if means.size else None,
            "placebo_p95_pct": round(p95 * 100, 4), "draws": int(means.size), "T12": bool(real_mean > p95)}


def pre_auction_panel(P: dict, rng) -> dict:
    """The panel with every close replaced by a simulated last price before the closing auction:
    close / (1 + m), m drawn from CLOSE_NOISE by the day's change, kept inside the day's low..high.
    Everything else (reference prices, the next day's bars) is unchanged."""
    c = np.asarray(P["close"], np.float64)
    ref = np.asarray(P["ref"], np.float64)
    trd = np.asarray(P["tradable"])
    with np.errstate(divide="ignore", invalid="ignore"):
        chg = np.where(trd & (ref > 0), c / np.where(ref > 0, ref, 1.0) - 1.0, 0.0)
    b = np.searchsorted(np.array([x[0] for x in CLOSE_NOISE]), chg, side="left")
    mu = np.array([x[1] for x in CLOSE_NOISE])[b]
    sd = np.array([x[2] for x in CLOSE_NOISE])[b]
    m = mu + sd * rng.standard_normal(c.shape)
    pre = np.clip(c / (1.0 + m), np.asarray(P["low"], np.float64), np.asarray(P["high"], np.float64))
    out = dict(P)
    out["close"] = np.where(trd, pre, c)
    return out


def close_noise(L, sig, ex, draws=20, weight=0.1) -> dict:
    """T14, closing-auction entries only. The order must be sent before the closing auction, so the
    signal is rebuilt on simulated 15:19 prices while every trade is still filled at the real close.
    Met when the mean of the draws' all-signals mean net return is above 0 and at least 60% of the
    unperturbed value, and no draw is below 0."""
    ti, ni, sc, extras = L.signals(sig)
    order = L.account * weight
    real = L.simulate(ti, ni, ex, sim.BASE, extras, order)
    real_mean = float(np.nanmean(real["net"])) if real["filled"].any() else float("nan")
    real_cells = np.zeros((L.T, L.F.N), bool)
    real_cells[ti, ni] = True
    rng = np.random.default_rng(SEED)
    means, kept, counts = [], [], []
    for _ in range(draws):
        t2, n2, _, ex2 = L.signals(sig, feat.Feat(pre_auction_panel(L.P, rng)))
        if t2.size == 0:
            means.append(-1.0); kept.append(0.0); counts.append(0)
            continue
        r = L.simulate(t2, n2, ex, sim.BASE, ex2, order)
        means.append(float(np.nanmean(r["net"])) if r["filled"].any() else -1.0)
        kept.append(float(real_cells[t2, n2].sum() / max(ti.size, 1)))
        counts.append(int(t2.size))
    means = np.array(means)
    ok = bool(np.isfinite(real_mean) and means.mean() > 0 and means.mean() >= 0.6 * real_mean and means.min() >= 0)
    return {"real_mean_net_pct": round(real_mean * 100, 4), "noisy_mean_net_pct": round(float(means.mean()) * 100, 4),
            "noisy_min_net_pct": round(float(means.min()) * 100, 4), "signals_kept": round(float(np.mean(kept)), 4),
            "signals_real": int(ti.size), "signals_noisy": int(np.mean(counts)), "draws": int(draws), "T14": ok}


def staggered(L, make, params, n=20, step=5) -> dict:
    """T13: the portfolio started on n different days (step rows apart) must end positive every time."""
    tots = []
    for i in range(n):
        r = _run(L, f"start+{i * step}", make(params), start_shift=i * step, variants=())
        tots.append(r.get("portfolio", {}).get("total", -1.0))
    return {"totals": [round(x, 4) for x in tots], "min": round(min(tots), 4), "T13": bool(min(tots) > 0)}


def boot_mean_lcb(net, day, block=1, B=2000, q=0.05) -> float:
    """Lower bound of the mean trade return, resampling whole blocks of `block` entry rows."""
    net = np.asarray(net, float)
    u, inv = np.unique(np.asarray(day) // max(int(block), 1), return_inverse=True)
    s = np.bincount(inv, weights=net)
    c = np.bincount(inv).astype(float)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(u), size=(B, len(u)))
    m = s[idx].sum(axis=1) / c[idx].sum(axis=1)
    return float(np.quantile(m, q))


def boot_cagr_lcb(equity, B=2000, block=10, q=0.05) -> float:
    """Lower bound of the annualised return from a stationary bootstrap of daily returns."""
    eq = np.asarray(equity, float)
    eq = eq[~np.isnan(eq)]
    r = np.diff(eq) / eq[:-1]
    n = r.size
    rng = np.random.default_rng(SEED)
    out = np.empty(B)
    for b in range(B):
        start = rng.integers(0, n, size=n)
        cont = rng.random(n) >= 1.0 / block
        ix = np.empty(n, np.int64)
        ix[0] = start[0]
        for i in range(1, n):
            ix[i] = (ix[i - 1] + 1) % n if cont[i] else start[i]
        out[b] = np.prod(1 + r[ix]) ** (252.0 / n) - 1
    return float(np.quantile(out, q))


def train_report(L, make, params: dict, neighbors: dict, name="candidate") -> dict:
    """All train gates of one configuration (T1-T13). Slow: about 30-60 runs."""
    cfg = make(params)
    base = _run(L, name, cfg, check=True, keep=True, log=True, params=params, variants=("C2", "E0", "WORST", "TOUCH"),
                note="train_report")
    g = dict(base["gates"])
    pl = plateau(L, make, params, neighbors)
    pc = placebo(L, cfg["sig"], cfg["ex"], weight=cfg.get("weight") or 1.0 / cfg.get("slots", 10))
    stg = staggered(L, make, params)
    tr, pf = base["_trades"], base["_pf"]
    tk = pf["taken"]
    c2 = base["_res"]["C2"]
    pkw = {k: cfg[k] for k in ("slots", "weight", "max_new") if k in cfg}
    g.update({"T10": pl["T10"], "T12": pc["T12"], "T13": stg["T13"]})
    cn = close_noise(L, cfg["sig"], cfg["ex"], weight=cfg.get("weight") or 1.0 / cfg.get("slots", 10)) if cfg["ex"].entry == "moc" else None
    if cn is not None:
        g["T14"] = cn["T14"]
    g["all"] = all(v for k, v in g.items() if k.startswith("T"))
    g["n_met"] = int(sum(v for k, v in g.items() if k.startswith("T")))
    rep = {k: v for k, v in base.items() if not k.startswith("_")}
    rep.update({"gates": g, "plateau": pl, "placebo": pc, "staggered": stg, "close_noise": cn,
                "lcb_mean_net_pct": round(boot_mean_lcb(tr["net"][tk], tr["entry_t"][tk],
                                                        lab.block_rows(cfg["ex"].max_days)) * 100, 4),
                "lcb_cagr_base": round(boot_cagr_lcb(pf["equity"][L.start_t:]), 4)})
    return rep
