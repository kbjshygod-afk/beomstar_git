"""Portfolio simulation over the candidate trades of sim.simulate, and the metrics on its equity.

Event order of a day d (the same order a batch runner would follow):
  1. Before the open the account knows its cash and positions as of the close of d-1.
  2. Candidates whose order is for day d are ranked by score (higher first). A candidate is skipped
     when its code is already held or already has an order today. Each selected order is for
     min(equity * weight, cap_frac * the code's median traded value) and RESERVES that amount times
     the order's reservation factor, because the broker blocks cash at the order's limit price:
     1 + max(off, 0) for opening-auction and day limit orders ('moo' is a limit at +10%: 1.10) and
     1.05 for a closing-auction buy. If free cash cannot cover the reservation the order is shrunk.
     Orders are sent only while free slots and free cash remain. Orders are NOT re-sized or replaced
     during the day. A 'moc' candidate (closing-auction buy on its signal day) is selected the same
     way with the cash known before that day's open.
  3. An order that does not fill (limit not reached, halt) frees its slot and cash for the next day.
     A filled order becomes a position worth its notional, cut to fill_cap of the day's traded value.
  4. A trade that exits on day d pays notional * (1 + net return) into cash; that cash can be used
     from day d+1 (never on the same day).
  5. After the close equity = cash + sum(notional * adjusted close / adjusted entry price).
"""
from __future__ import annotations

import numpy as np



MOC_RESERVE = 0.05     # a closing-auction buy is sent as a limit order about 5% above the 15:20 price


def run(P: dict, tr: dict, score, slots: int = 10, start_t: int = 0, end_t: int | None = None,
        cap_frac: float | None = 0.002, fill_cap: float = 0.02, tvmed=None, skip_codes=None, initial: float = 1.0e8,
        weight: float | None = None, max_new: int | None = None, gate=None) -> dict:
    """weight: fraction of equity per order (default 1 / slots). max_new: most orders sent per day.
    gate: optional bool vector [T]; no order is sent on a day d whose gate[d] is False (the gate of
    day d must be known before that day's open, i.e. built from rows <= d-1; for 'moc' entries from
    rows <= d). cap_frac: an order is at most this share of the 20-row median traded value of the
    signal row (`tvmed`, the [T, N] matrix of that median, is then required; cap_frac=None switches
    the cap off). fill_cap: a fill is cut to this share of the fill day's traded value."""
    if cap_frac is not None and tvmed is None:
        raise ValueError("port.run needs tvmed (the 20-row median traded value) for the order cap; pass cap_frac=None for no cap")
    T = P["close"].shape[0]
    end_t = T - 1 if end_t is None else end_t
    C, adjf, amount = P["close"], P["adjf"], P["amount"]
    sig_t, n, filled = tr["sig_t"], tr["n"], tr["filled"]
    entry = tr["exec"]["entry"]
    is_moc = entry == "moc"
    off = tr.get("off")
    order_t = sig_t + (0 if is_moc else 1)
    score = np.asarray(score, np.float64)
    order = np.lexsort((-np.nan_to_num(score, nan=-np.inf), order_t))
    by_day: dict[int, list[int]] = {}
    for k in order:
        if np.isfinite(score[k]):
            by_day.setdefault(int(order_t[k]), []).append(int(k))
    skip = set(int(x) for x in (skip_codes if skip_codes is not None else ()))

    cash = initial
    pos: dict[int, tuple] = {}                 # code -> (trade index, notional)
    equity = np.full(T, np.nan)
    invested = np.zeros(T)
    taken = np.zeros(len(sig_t), bool)
    ordered = np.zeros(len(sig_t), bool)
    notional = np.zeros(len(sig_t))
    eq_prev = initial
    for d in range(start_t, end_t + 1):
        free_cash = cash
        todays = []
        for k in by_day.get(d, ()):
            code = int(n[k])
            if len(pos) + len(todays) >= slots or free_cash < 0.02 * eq_prev:
                break
            if (max_new is not None and len(todays) >= max_new) or (gate is not None and not gate[d]):
                break
            if code in pos or code in skip or any(int(n[j]) == code for j, _ in todays):
                continue
            amt = eq_prev * (weight if weight is not None else 1.0 / slots)
            if cap_frac is not None:
                amt = min(amt, cap_frac * float(np.nan_to_num(tvmed[int(sig_t[k]), code])))
            res = 1.0 + (MOC_RESERVE if is_moc else max(float(off[k]) if off is not None else float(tr["exec"]["off"]), 0.0))
            amt = min(amt, free_cash / res)   # the broker blocks cash at the order's limit price
            if amt <= 0:
                continue
            todays.append((k, amt))
            ordered[k] = True
            free_cash -= amt * res
        proceeds = 0.0
        for k, amt in todays:                 # fills
            if filled[k]:
                amt = min(amt, fill_cap * float(amount[d, int(n[k])]))
                if amt <= 0:
                    continue
                taken[k] = True
                notional[k] = amt
                cash -= amt
                if tr["exit_t"][k] == d:      # in and out on the same day
                    proceeds += amt * (1 + tr["net"][k])
                else:
                    pos[int(n[k])] = (k, amt)
        for code in [c for c, (k, _) in pos.items() if tr["exit_t"][k] == d]:
            k, amt = pos.pop(code)
            proceeds += amt * (1 + tr["net"][k])
        val = 0.0
        for code, (k, amt) in pos.items():
            px = float(C[d, code]) * float(adjf[d, code])
            val += amt * (px / tr["entry_px"][k]) if px > 0 else amt
        cash += proceeds
        equity[d] = cash + val
        invested[d] = val
        eq_prev = equity[d]
    return {"equity": equity, "invested": invested, "taken": taken, "ordered": ordered, "notional": notional,
            "start_t": start_t, "end_t": end_t, "initial": initial}


def pnl_tables(dates, tr: dict, pf: dict) -> dict:
    """KRW profit of the taken trades by code, by entry date and by exit month."""
    tk = np.nonzero(pf["taken"])[0]
    krw = pf["notional"][tk] * tr["net"][tk]
    by_code, by_day, by_month = {}, {}, {}
    months = dates[tr["exit_t"][tk]].astype("datetime64[M]").astype(str)
    for v, c, e, m in zip(krw, tr["n"][tk], tr["entry_t"][tk], months):
        by_code[int(c)] = by_code.get(int(c), 0.0) + float(v)
        by_day[int(e)] = by_day.get(int(e), 0.0) + float(v)
        by_month[str(m)] = by_month.get(str(m), 0.0) + float(v)
    return {"total": float(krw.sum()), "by_code": by_code, "by_day": by_day, "by_month": by_month}


def metrics(dates, equity, start_t, end_t, bench_ret=None, invested=None, initial=None) -> dict:
    """Metrics of equity[start_t..end_t]. With `initial` (the capital before day start_t) the first
    day's profit and loss is included; without it the series starts after the first day's close."""
    eq = np.asarray(equity[start_t:end_t + 1], float)
    first = start_t
    if initial is not None:
        eq = np.concatenate([[float(initial)], eq])
        first = start_t - 1                                     # eq[0] is the capital before day start_t
    r = np.diff(eq) / eq[:-1]
    years = max((dates[end_t] - dates[start_t]).astype("timedelta64[D]").astype(int) / 365.25, 1e-9)
    total = eq[-1] / eq[0] - 1
    peak = np.maximum.accumulate(eq)
    out = {"total": float(total), "cagr": float((1 + total) ** (1 / years) - 1) if total > -1 else -1.0,
           "mdd": float((eq / peak - 1).min()), "vol": float(r.std() * np.sqrt(252)) if r.size else 0.0,
           "sharpe": float(r.mean() / r.std() * np.sqrt(252)) if r.size and r.std() > 0 else 0.0,
           "years": float(years)}
    inv = None
    if invested is not None:
        inv = np.asarray(invested[start_t:end_t + 1], float)
        out["exposure"] = float(np.mean(inv / np.asarray(equity[start_t:end_t + 1], float)))
        if initial is not None:
            inv = np.concatenate([[0.0], inv])
    if bench_ret is not None:
        b = np.asarray(bench_ret, float)[first + 1:end_t + 1]   # the benchmark's return on each day of r
        out["bench_total"] = float(np.prod(1 + b) - 1)
        out["bench_cagr"] = float((1 + out["bench_total"]) ** (1 / years) - 1)
        if inv is not None:
            w = inv[:-1] / eq[:-1]                              # exposure held into each day
            out["bench_matched_total"] = float(np.prod(1 + w * b) - 1)
            out["xB"] = float(np.sum(r - w * b))               # selection only: return beyond the index exposure held
        if r.size and b.std() > 0:
            out["beta"] = float(np.cov(r, b)[0, 1] / b.var())
            out["alpha_ann"] = float((r.mean() - out["beta"] * b.mean()) * 252)
    return out
