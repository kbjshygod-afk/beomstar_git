"""Trade simulator on daily bars: one independent trade per (signal day, code). Rules: SPEC.md.

A signal of day t uses rows 0..t. Entry orders (all sent to KRX, never smart-routed):
  'moo'    buy in the opening auction of day t+1, sent as a limit order at +10% over the signal
           day's close (a true market order would block cash at the upper-limit price)
  'loo'    limit buy in the opening auction of day t+1 at floor_tick(close_t * (1 + off)), cancelled
           after the open if not filled (off < 0: buy only a gap down)
  'limit'  day limit buy on day t+1 at floor_tick(close_t * (1 + off)), off <= 0, resting all day
  'moc'    buy in the CLOSING auction of the signal day itself (needs the signal about ten minutes
           before the close: an approximation that daily bars cannot test)
Exits: resting limit sell at the target, stop decided on the close and sold at the next open, time
exit at a close or at the next open. There is no intraday stop: nothing here needs monitoring.
A sell that cannot be executed (halted row, or every print at the lower limit) waits for the first
open at which it can, however late. Returns are measured on adjusted prices (raw * adjf), so splits
inside a trade do not distort them.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np

from . import krx

(R_NONE, R_TARGET, R_TARGET_GAP, R_STOP_CLOSE, R_TIME, R_DELIST, R_OPEN_END, R_POST_HALT) = range(8)
REASONS = ("none", "target", "target_gap", "stop_close", "time", "delisted", "open_at_end", "post_halt")
LOOP_EXTRA_ROWS = 3      # rows after the time limit handled in the vectorised loop; the rest one by one
MOO_CAP = 0.10
SLIP_CAP = 0.02
NO_LIMIT_MARGIN = 0.005


@dataclass(frozen=True)
class Exec:
    entry: str = "moo"
    off: float = 0.0              # 'loo' / 'limit': order price = close_t * (1 + off)
    target: float = 0.04
    stop: float | None = None     # close <= fill * (1 - stop) -> sell at the next open
    max_days: int = 3
    time_exit: str = "moc"

    def __post_init__(self):
        if self.entry not in ("moo", "loo", "limit", "moc"):
            raise ValueError(f"entry {self.entry!r}")
        if self.time_exit not in ("moc", "moo"):
            raise ValueError("time_exit")
        if self.max_days < 1:
            raise ValueError("max_days >= 1")
        if self.entry == "moc" and self.max_days < 2 and self.time_exit == "moc":
            raise ValueError("'moc' entry with max_days=1 and 'moc' time exit would sell in the buying auction")
        if self.entry == "limit" and self.off > 0:
            raise ValueError("a resting day limit above the previous close is a market order: use 'loo' or 'moo'")
        if self.entry == "loo" and not (-0.29 <= self.off <= MOO_CAP):
            raise ValueError("'loo' offset outside -29% .. +10%")
        if not (0 < self.target < 1) or (self.stop is not None and not (0 < self.stop < 1)):
            raise ValueError("target / stop")


@dataclass(frozen=True)
class Costs:
    commission: float = 0.00015      # per side
    tax_floor: float = 0.0020        # sell tax = max(actual rate on the exit date, tax_floor)
    tax_schedule: bool = True        # False: tax_floor on every date
    s0: float = 0.0010               # slippage of an auction fill (open or close, buy or sell), per side
    impact_mult: float = 1.0         # times the per-signal impact term (volatility * sqrt(order / traded value))
    strict_touch: bool = True        # limit orders fill only when the price trades one tick THROUGH them
    entry_day_target: str = "high"   # 'close': on the entry day the target needs close >= target in every case
    halt_end_haircut: float = 0.5    # still held when the code's rows (or the panel) end on a halted row
    delist_haircut: float = 0.02     # still held when the code's rows end after a normally traded row

    def __post_init__(self):
        if self.entry_day_target not in ("high", "close"):
            raise ValueError("entry_day_target")


BASE = Costs()
C2 = Costs(s0=0.0025, impact_mult=2.0)
E0 = Costs(entry_day_target="close")
WORST = Costs(s0=0.0025, impact_mult=2.0, entry_day_target="close", halt_end_haircut=1.0, delist_haircut=1.0)
TOUCH = Costs(strict_touch=False)
C0 = Costs(s0=0.0, impact_mult=0.0)
VARIANTS = {"BASE": BASE, "C2": C2, "E0": E0, "WORST": WORST, "TOUCH": TOUCH, "C0": C0}

# securities transaction tax incl. the rural special tax, by execution date (same in both markets)
_TAX_FROM = np.array(["2019-05-30", "2021-01-01", "2023-01-01", "2024-01-01", "2025-01-01", "2026-01-01"], "datetime64[D]")
_TAX_RATE = np.array([0.0030, 0.0025, 0.0023, 0.0020, 0.0018, 0.0015, 0.0020])


def sell_tax(dates, cs: Costs):
    if not cs.tax_schedule:
        return np.full(np.shape(dates), cs.tax_floor)
    return np.maximum(_TAX_RATE[np.searchsorted(_TAX_FROM, np.asarray(dates, "datetime64[D]"), side="right")], cs.tax_floor)


def liquidation_end(P: dict, codes) -> np.ndarray:
    """Per code in `codes`: True when one of its last 10 rows traded outside the daily price limit
    (liquidation trading before a delisting has no limit)."""
    pres, trad, C, ref, dates = P["present"], P["tradable"], P["close"], P["ref"], np.asarray(P["dates"])
    out = np.zeros(len(codes), bool)
    for i, n in enumerate(codes):
        rows = np.nonzero(np.asarray(pres[:, n]))[0][-10:]
        c, r, t = (np.asarray(X[rows, n], np.float64) for X in (C, ref, trad))
        with np.errstate(divide="ignore", invalid="ignore"):
            move = np.abs(np.where(r > 0, c / r - 1.0, 0.0))
        out[i] = bool(np.any((t > 0) & (move > krx.limit_pct(dates[rows]) + NO_LIMIT_MARGIN)))
    return out


def simulate(P: dict, ti, ni, ex: Exec, cs: Costs = BASE, off=None, target=None, impact=None) -> dict:
    """Simulate one trade per signal (ti[k], ni[k]). Optional per-signal arrays: `off` and `target`
    replace ex.off / ex.target; `impact` is the impact term of the auction slippage (0 when None).
    Returns arrays over the signals: filled, entry_t, exit_t, entry_px, exit_px (adjusted, slippage
    included), gross, net, reason, days, day1_target (target filled on the entry day)."""
    ti = np.asarray(ti, np.int64)
    ni = np.asarray(ni, np.int64)
    S = len(ti)
    T = P["close"].shape[0]
    dates = np.asarray(P["dates"])
    O, H, L, C = (P[k] for k in ("open", "high", "low", "close"))
    adjf, step, trad, pres, mkt, ref = P["adjf"], P["step"], P["tradable"], P["present"], P["market"], P["ref"]
    reopen = P.get("reopen")
    if ex.entry == "moo":
        off = np.full(S, MOO_CAP)
    else:
        off = np.full(S, ex.off) if off is None else np.asarray(off, np.float64)
    tfrac = np.full(S, ex.target) if target is None else np.asarray(target, np.float64)
    imp = np.zeros(S) if impact is None else np.nan_to_num(np.asarray(impact, np.float64), nan=SLIP_CAP)
    slip = np.minimum(cs.s0 + cs.impact_mult * imp, SLIP_CAP)          # auction slippage of this trade, per side

    e = ti + (0 if ex.entry == "moc" else 1)
    inb = e < T
    ec = np.minimum(e, T - 1)
    new_tab = dates[ec] >= krx.TICK_CHANGE
    m = np.asarray(mkt[ec, ni])
    o, l, c = (np.asarray(X[ec, ni], np.float64) for X in (O, L, C))
    rf = np.asarray(ref[ec, ni], np.float64)
    ok = inb & np.asarray(trad[ec, ni])
    prev_c = np.asarray(C[ti, ni], np.float64)
    at_open = np.zeros(S, bool)
    if ex.entry == "moc":
        upper, _ = krx.limit_pair(rf, m, new_tab, krx.limit_pct(dates[ec]))
        ok &= c < upper
        fill, entry_raw = c, c * (1 + slip)
    else:
        clean = np.asarray(step[ec, ni]) == 1.0
        if reopen is not None:
            clean &= ~np.asarray(reopen[ec, ni])
        lim = krx.floor_tick(np.maximum(prev_c, 1.0) * (1 + off), m, new_tab)
        thr = lim - krx.tick_size(lim, m, new_tab) if cs.strict_touch else lim
        at_open = o <= thr                                # filled in the opening auction, at the open
        ok &= clean & (prev_c > 0)
        ok &= at_open if ex.entry in ("moo", "loo") else (l <= thr)
        fill = np.where(at_open, o, lim)
        entry_raw = np.where(at_open, np.minimum(o * (1 + slip), lim), lim)
    at_open &= ok
    fill = np.where(ok, fill, 1.0)
    tgt_raw = krx.ceil_tick(fill * (1 + tfrac), m, new_tab)
    if cs.strict_touch:
        tgt_hit = tgt_raw + krx.tick_size(tgt_raw, m, new_tab)
    else:
        tgt_hit = tgt_raw
    f_e = np.asarray(adjf[ec, ni], np.float64)
    tgt = tgt_raw * f_e                                   # adjusted price the target sells at
    lvl = tgt_hit * f_e                                   # adjusted price that must trade for the target to fill
    stop = fill * (1 - ex.stop) * f_e * (1 + 1e-9) if ex.stop is not None else np.full(S, -np.inf)
    entry_px = np.where(ok, entry_raw, 1.0) * f_e

    last_row = (T - 1) - np.argmax(np.asarray(pres)[::-1], axis=0)   # last row of each code
    last_row = last_row[ni]
    alive_end = last_row == T - 1                                    # still listed on the panel's last row

    live = ok.copy()
    pend = np.zeros(S, bool)
    pend_reason = np.zeros(S, np.int8)
    exit_t = np.full(S, -1, np.int64)
    exit_px = np.full(S, np.nan)
    reason = np.zeros(S, np.int8)
    reopen_exit = np.zeros(S, bool)                      # sold on a reopening whose base price is unknown

    def close_out(idx, t_rows, px, why):
        exit_t[idx] = t_rows
        exit_px[idx] = px
        reason[idx] = why
        live[idx] = False

    def end_value(g):
        """Value of positions whose rows have run out (delisted, or the panel ended)."""
        lr = last_row[g]
        px = np.asarray(C[lr, ni[g]], np.float64) * np.asarray(adjf[lr, ni[g]], np.float64)
        halted = ~np.asarray(trad[lr, ni[g]])
        alive = alive_end[g]
        liq = np.zeros(g.size, bool)
        dead = np.nonzero(~alive)[0]
        if dead.size:
            liq[dead] = liquidation_end(P, ni[g][dead])
        val = np.where(liq, 0.0,
              np.where(halted, px * (1 - cs.halt_end_haircut),
              np.where(alive, px * (1 - slip[g]), px * (1 - cs.delist_haircut))))
        return lr, val, np.where(alive, R_OPEN_END, R_DELIST).astype(np.int8)

    K = ex.max_days + LOOP_EXTRA_ROWS
    for k in range(K):
        idx = np.nonzero(live)[0]
        if idx.size == 0:
            break
        d = e[idx] + k
        gone = d > last_row[idx]
        if gone.any():                                    # no more rows: delisted, or the panel ended
            g = idx[gone]
            close_out(g, *end_value(g))
        idx, d = idx[~gone], d[~gone]
        if idx.size == 0:
            continue
        n = ni[idx]
        f = np.asarray(adjf[d, n], np.float64)
        tr = np.asarray(trad[d, n])
        hr, lr_, cr = (np.asarray(X[d, n], np.float64) for X in (H, L, C))
        ao, ah, ac = np.asarray(O[d, n], np.float64) * f, hr * f, cr * f
        md = np.asarray(mkt[d, n])
        _, lower = krx.limit_pair(np.asarray(ref[d, n], np.float64), md, dates[d] >= krx.TICK_CHANGE, krx.limit_pct(dates[d]))
        locked = tr & (hr <= lower) & (lr_ >= lower)      # every print at the lower limit: nothing can be sold
        can_close = (cr > lower) | (lr_ < lower)          # the close is not a lower-limit lock
        done = np.zeros(idx.size, bool)
        first = k == 0

        # 1. a halted row: nothing trades; the position is sold at the first open after the halt
        h_ = ~tr & ~pend[idx]
        pend[idx[h_]] = True
        pend_reason[idx[h_]] = R_POST_HALT
        # 2. sells waiting for the open
        p = pend[idx] & tr & ~locked
        if p.any():
            g = idx[p]
            ro = np.asarray(reopen[d[p], n[p]]) if reopen is not None else np.zeros(g.size, bool)
            close_out(g, d[p], ao[p] * np.where(ro, 1 - cs.halt_end_haircut, 1 - slip[g]), pend_reason[g])
            reopen_exit[g] = ro
            done |= p
        act = tr & ~done & ~pend[idx] & ~locked           # held, tradable, no sell waiting, not locked
        # 3. target at the open of a later day
        if not first:
            gp = act & (ao >= lvl[idx])
            if gp.any():
                g = idx[gp]
                close_out(g, d[gp], np.maximum(tgt[g], ao[gp] * (1 - slip[g])), R_TARGET_GAP)
                done |= gp
                act &= ~gp
        # 4. target inside the day
        if first and ex.entry == "moc":
            hit = np.zeros(idx.size, bool)
        elif first:                                       # bought today: the order of the day's prints is unknown
            sure = at_open[idx] if cs.entry_day_target == "high" else np.zeros(idx.size, bool)
            hit = act & np.where(sure, ah >= lvl[idx], ac >= lvl[idx])
        else:
            hit = act & (ah >= lvl[idx])
        if hit.any():
            close_out(idx[hit], d[hit], tgt[idx][hit], R_TARGET)
            done |= hit
            act &= ~hit
        # 5. time exit at the close, else close-based stop, else carry
        if k >= ex.max_days - 1:
            if ex.time_exit == "moc" and not (first and ex.entry == "moc"):
                tm = act & can_close
                if tm.any():
                    close_out(idx[tm], d[tm], ac[tm] * (1 - slip[idx[tm]]), R_TIME)
                    done |= tm
            rest = ~done & ~pend[idx]                     # locked, or 'moo' time exit: sell at the next open
            pend[idx[rest]] = True
            pend_reason[idx[rest]] = R_TIME
        elif ex.stop is not None:
            sc = tr & ~done & ~pend[idx] & (ac <= stop[idx])
            pend[idx[sc]] = True
            pend_reason[idx[sc]] = R_STOP_CLOSE
    # Every trade still open has a sell waiting (halted or locked since the time limit): it is sold at
    # the first tradable, not locked open, however late; with no such row, the end-of-rows rule applies.
    for i in np.nonzero(live)[0]:
        if not pend[i]:
            raise RuntimeError("a trade without a waiting sell survived the time limit")
        n_, lr = int(ni[i]), int(last_row[i])
        rows = np.arange(e[i] + K, lr + 1)
        j = -1
        if rows.size:
            _, lo_ = krx.limit_pair(np.asarray(ref[rows, n_], np.float64), np.asarray(mkt[rows, n_]),
                                    dates[rows] >= krx.TICK_CHANGE, krx.limit_pct(dates[rows]))
            hr_, lw_ = np.asarray(H[rows, n_], np.float64), np.asarray(L[rows, n_], np.float64)
            sellable = np.asarray(trad[rows, n_]) & ~((hr_ <= lo_) & (lw_ >= lo_))
            if sellable.any():
                j = int(rows[np.argmax(sellable)])
        g = np.array([i])
        if j < 0:
            close_out(g, *end_value(g))
            continue
        ro = bool(reopen[j, n_]) if reopen is not None else False
        close_out(g, j, float(O[j, n_]) * float(adjf[j, n_]) * ((1 - cs.halt_end_haircut) if ro else (1 - slip[i])),
                  pend_reason[i])
        reopen_exit[i] = ro

    tax = sell_tax(dates[np.maximum(exit_t, 0)], cs)
    gross = np.where(ok, exit_px / entry_px - 1.0, np.nan)
    net = np.where(ok, exit_px * (1 - cs.commission - tax) / (entry_px * (1 + cs.commission)) - 1.0, np.nan)
    return {"sig_t": ti, "n": ni, "filled": ok, "entry_t": np.where(ok, e, -1), "exit_t": exit_t,
            "entry_px": np.where(ok, entry_px, np.nan), "exit_px": exit_px, "gross": gross, "net": net,
            "reason": reason, "days": np.where(ok, exit_t - e + 1, 0),
            "day1_target": ok & (reason == R_TARGET) & (exit_t == e), "reopen_exit": reopen_exit,
            "off": off, "exec": asdict(ex), "costs": asdict(cs)}
