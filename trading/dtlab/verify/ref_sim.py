"""Independent reference implementation of the dtlab fill model, SPEC.md version 2.

Written from the text of dtlab/SPEC.md (version 2) only.  The production engine
(sim.py, port.py, lab.py ...) was not read.  The code is deliberately plain: one
python loop per trade, one row at a time, in the order of the numbered steps of
the specification.  Clarity over speed.

Public names
    tick, floor_tick, ceil_tick, limit_pct, is_new_table, lower_limit, upper_limit
    tax_rate
    simulate(P, ti, ni, exec_dict, cost_dict, off=None, target=None, impact=None)
    explain(P, t, n, exec_dict, cost_dict, off=None, target=None, impact=None)
    adv20(P), sigma20(P), impact_input(P, ti, ni, Q)
    portfolio(P, trades, score, slots, weight, max_new, gate, cap_frac, fill_cap,
              adv20, initial, start_t, end_t, skip_codes)
    BASE, C2, E0, WORST, TOUCH, C0 (cost sets), COST_SETS

Every place where the specification did not determine the behaviour carries a
tag "[A-nn]" that refers to the entry of the same number in AMBIGUITIES.md.
The readings that can be switched are collected in READING below.
"""
from __future__ import annotations

import math

import numpy as np

# --------------------------------------------------------------------------------------
# switchable readings of ambiguous sentences (see AMBIGUITIES.md)
# --------------------------------------------------------------------------------------
READING = {
    # [A-01] "an undefined value counts as 0.02": 'impact' = an undefined impact is the
    # number 0.02 and still goes through s0 + impact_mult * impact; 'slip' = the
    # slippage itself is 0.02 whatever s0 and impact_mult are.
    'undefined_impact': 'impact',
    # [A-07] "one of the code's last 10 rows": 'present' = its last 10 rows with
    # `present`; 'panel' = the 10 panel rows z-9 .. z.
    'last10': 'present',
    # [A-08] liquidation test on a tradable row whose ref is 0: True = C / 0 is
    # infinite, so the row counts as liquidation trading; False = it does not.
    'ref0_is_liquidation': False,
    # [A-21] ADV20 on the first rows of the panel: 'rows_that_exist' = the window is
    # the rows max(0, t-19) .. t; 'full_window' = undefined while t < 19.
    'adv20_start': 'rows_that_exist',
    # [A-22] arithmetic of cap_frac * ADV20 and fill_cap * amount (both float32 fields):
    # 'float64' = the float32 value is widened first; 'float32' = the product is
    # rounded to float32 (what numpy does for python_float * float32_scalar).
    'cap_arith': 'float64',
}

EPS = 1e-7                                    # the 1e-7 of floor_tick / ceil_tick
NEW_TICK_FROM = np.datetime64('2023-01-25')   # "From 2023-01-25, both"
LIMIT30_FROM = np.datetime64('2015-06-15')    # "0.30 from 2015-06-15, 0.15 before"
SLIP_MAX = 0.02
UNDEFINED_IMPACT = 0.02
STOP_TOL = 1e-9

KOSPI, KOSDAQ = 1, 2


# --------------------------------------------------------------------------------------
# exchange rules
# --------------------------------------------------------------------------------------
def is_new_table(date) -> bool:
    """True when the tick table of 2023-01-25 applies on `date`."""
    return bool(np.datetime64(date, 'D') >= NEW_TICK_FROM)


def limit_pct(date) -> float:
    """Daily limit of a date: 0.30 from 2015-06-15, 0.15 before."""
    return 0.30 if np.datetime64(date, 'D') >= LIMIT30_FROM else 0.15


def tick(p: float, market: int, new_table: bool) -> float:
    """Tick size (KRW) of the band holding price p."""
    if new_table:                             # from 2023-01-25, both markets
        if p < 2000: return 1.0
        if p < 5000: return 5.0
        if p < 20000: return 10.0
        if p < 50000: return 50.0
        if p < 200000: return 100.0
        if p < 500000: return 500.0
        return 1000.0
    if market == KOSPI:                       # until 2023-01-24
        if p < 1000: return 1.0
        if p < 5000: return 5.0
        if p < 10000: return 10.0
        if p < 50000: return 50.0
        if p < 100000: return 100.0
        if p < 500000: return 500.0
        return 1000.0
    if market == KOSDAQ:
        if p < 1000: return 1.0
        if p < 5000: return 5.0
        if p < 10000: return 10.0
        if p < 50000: return 50.0
        return 100.0
    # [A-03] the specification knows the markets 1 and 2 only
    raise ValueError(f"market must be 1 (KOSPI) or 2 (KOSDAQ), got {market!r}")


def floor_tick(p: float, market: int, new_table: bool) -> float:
    """floor(p / tick(p) + 1e-7) * tick(p)"""
    tk = tick(p, market, new_table)
    return math.floor(p / tk + EPS) * tk


def ceil_tick(p: float, market: int, new_table: bool) -> float:
    """ceil(p / tick(p) - 1e-7) * tick(p)"""
    tk = tick(p, market, new_table)
    return math.ceil(p / tk - EPS) * tk


def limit_width(ref: float, market: int, new_table: bool, pct: float) -> float:
    """w = floor(r * pct / tick(r) + 1e-7) * tick(r) with r = max(ref, 1)."""
    r = max(ref, 1.0)
    tk = tick(r, market, new_table)
    return math.floor(r * pct / tk + EPS) * tk


def upper_limit(ref: float, market: int, new_table: bool, pct: float) -> float:
    """upper = floor_tick(r + w)"""
    r = max(ref, 1.0)
    return floor_tick(r + limit_width(ref, market, new_table, pct), market, new_table)


def lower_limit(ref: float, market: int, new_table: bool, pct: float) -> float:
    """lower = ceil_tick(max(r - w, 1))"""
    r = max(ref, 1.0)
    return ceil_tick(max(r - limit_width(ref, market, new_table, pct), 1.0), market, new_table)


_TAX_STEPS = (                                # (last date of the rate, rate)
    (np.datetime64('2019-05-29'), 0.0030),    # "0.30% until 2019-05-29"   [A-11] inclusive
    (np.datetime64('2020-12-31'), 0.0025),    # "0.25% until 2020-12-31"
    (np.datetime64('2022-12-31'), 0.0023),    # "0.23% in 2021-2022"
    (np.datetime64('2023-12-31'), 0.0020),    # "0.20% in 2023"
    (np.datetime64('2024-12-31'), 0.0018),    # "0.18% in 2024"
    (np.datetime64('2025-12-31'), 0.0015),    # "0.15% in 2025"
)
_TAX_LAST = 0.0020                            # "0.20% from 2026-01-01"


def tax_rate(date) -> float:
    """Sell-tax rate of the schedule on an exit date."""
    d = np.datetime64(date, 'D')
    for last_day, rate in _TAX_STEPS:
        if d <= last_day:
            return rate
    return _TAX_LAST


# --------------------------------------------------------------------------------------
# cost sets
# --------------------------------------------------------------------------------------
BASE = dict(commission=0.00015, tax_floor=0.0020, tax_schedule=True, s0=0.0010, impact_mult=1.0,
            strict_touch=True, entry_day_target='high', halt_end_haircut=0.5, delist_haircut=0.02)
C2 = dict(BASE, s0=0.0025, impact_mult=2.0)
E0 = dict(BASE, entry_day_target='close')
WORST = dict(C2, entry_day_target='close', halt_end_haircut=1.0, delist_haircut=1.0)
TOUCH = dict(BASE, strict_touch=False)
C0 = dict(BASE, s0=0.0, impact_mult=0.0)
COST_SETS = {'BASE': BASE, 'C2': C2, 'E0': E0, 'WORST': WORST, 'TOUCH': TOUCH, 'C0': C0}


# --------------------------------------------------------------------------------------
# parameters
# --------------------------------------------------------------------------------------
_MISSING = object()


def _get(obj, name, default=_MISSING):
    """A parameter from a dict (or from an object with attributes)."""
    if isinstance(obj, dict):
        if name in obj:
            return obj[name]
    elif hasattr(obj, name):
        return getattr(obj, name)
    if default is _MISSING:
        raise KeyError(f"parameter {name!r} is missing")
    return default


class _Exec:
    """Execution parameters of the specification, checked."""

    def __init__(self, exec_dict):
        self.entry = _get(exec_dict, 'entry')
        if self.entry not in ('moo', 'loo', 'limit', 'moc'):
            raise ValueError(f"entry must be moo, loo, limit or moc, got {self.entry!r}")
        self.off = _get(exec_dict, 'off', None)
        self.target = _get(exec_dict, 'target', None)
        stop = _get(exec_dict, 'stop', None)
        if stop is not None:
            stop = float(stop)
            if math.isnan(stop):              # "fraction or none": NaN is read as none  [A-05]
                stop = None
            elif not (0.0 < stop < 1.0):      # "target and stop are fractions in (0, 1)"
                raise ValueError(f"stop must be a fraction in (0, 1) or None, got {stop!r}")
        self.stop = stop
        self.max_days = int(_get(exec_dict, 'max_days'))
        if self.max_days < 1 or self.max_days != _get(exec_dict, 'max_days'):
            raise ValueError("max_days must be an integer >= 1")
        self.time_exit = _get(exec_dict, 'time_exit')
        if self.time_exit not in ('moc', 'moo'):
            raise ValueError(f"time_exit must be moc or moo, got {self.time_exit!r}")
        if self.entry == 'moc' and self.max_days == 1 and self.time_exit != 'moo':
            # "A moc entry with max_days = 1 must use time_exit = moo."
            raise ValueError("a moc entry with max_days = 1 must use time_exit = moo")


class _Cost:
    """Cost parameters of the specification, checked."""

    def __init__(self, cost_dict):
        self.commission = float(_get(cost_dict, 'commission'))
        self.tax_floor = float(_get(cost_dict, 'tax_floor'))
        self.tax_schedule = bool(_get(cost_dict, 'tax_schedule'))
        self.s0 = float(_get(cost_dict, 's0'))
        self.impact_mult = float(_get(cost_dict, 'impact_mult'))
        self.strict_touch = bool(_get(cost_dict, 'strict_touch'))
        self.entry_day_target = _get(cost_dict, 'entry_day_target')
        if self.entry_day_target not in ('high', 'close'):
            raise ValueError("entry_day_target must be high or close")
        self.halt_end_haircut = float(_get(cost_dict, 'halt_end_haircut'))
        self.delist_haircut = float(_get(cost_dict, 'delist_haircut'))


def _per_signal(value, default, S, name):
    """Per-signal float array from the per-signal argument or the scalar parameter."""
    if value is None:
        value = default
    if value is None:
        return None
    a = np.asarray(value, dtype=np.float64)
    if a.ndim == 0:
        a = np.full(S, float(a))
    a = a.ravel()
    if len(a) != S:
        raise ValueError(f"{name}: expected {S} values, got {len(a)}")
    return a


def slippage(cost, impact_value) -> float:
    """slip = min(s0 + impact_mult * impact, 0.02); [A-01] for an undefined impact."""
    if impact_value is None:
        impact_value = 0.0                    # "0 when not given"
    impact_value = float(impact_value)
    if not math.isfinite(impact_value):       # "an undefined value counts as 0.02"
        if READING['undefined_impact'] == 'slip':
            return SLIP_MAX
        impact_value = UNDEFINED_IMPACT
    return min(cost.s0 + cost.impact_mult * impact_value, SLIP_MAX)


# --------------------------------------------------------------------------------------
# one code = one column of the panel, as python lists
# --------------------------------------------------------------------------------------
class _Calendar:
    """What depends on the row's date only."""

    def __init__(self, dates):
        d = np.asarray(dates).astype('datetime64[D]')
        self.T = len(d)
        self.dates = d
        self.new_table = [bool(x) for x in (d >= NEW_TICK_FROM)]
        self.pct = [0.30 if x else 0.15 for x in (d >= LIMIT30_FROM)]
        self.tax = [tax_rate(x) for x in d]


class _Column:
    """The rows of one code."""

    def __init__(self, P, n, cal):
        f = lambda name: np.asarray(P[name][:, n], dtype=np.float64).tolist()
        self.cal = cal
        self.O, self.H, self.L, self.C = f('open'), f('high'), f('low'), f('close')
        self.REF, self.STEP, self.ADJ = f('ref'), f('step'), f('adjf')
        self.TRD = np.asarray(P['tradable'][:, n]).astype(bool).tolist()
        self.PRES = np.asarray(P['present'][:, n]).astype(bool).tolist()
        self.REOPEN = np.asarray(P['reopen'][:, n]).astype(bool).tolist()
        self.MKT = np.asarray(P['market'][:, n]).astype(np.int64).tolist()
        # "The code's last row" = its last row with `present`
        self.z = -1
        for d in range(cal.T - 1, -1, -1):
            if self.PRES[d]:
                self.z = d
                break
        self._lower, self._upper, self._liq = {}, {}, None

    def lower(self, d):
        v = self._lower.get(d)
        if v is None:
            v = lower_limit(self.REF[d], self.MKT[d], self.cal.new_table[d], self.cal.pct[d])
            self._lower[d] = v
        return v

    def upper(self, d):
        v = self._upper.get(d)
        if v is None:
            v = upper_limit(self.REF[d], self.MKT[d], self.cal.new_table[d], self.cal.pct[d])
            self._upper[d] = v
        return v

    def liquidation_trading(self):
        """One of the code's last 10 rows is a tradable row with |C / ref - 1| > pct + 0.005."""
        if self._liq is None:
            if READING['last10'] == 'panel':
                rows = [d for d in range(max(0, self.z - 9), self.z + 1)]
            else:                                              # [A-07]
                rows = [d for d in range(self.z + 1) if self.PRES[d]][-10:]
            self._liq = False
            for d in rows:
                if not self.TRD[d]:
                    continue
                if self.REF[d] == 0:                           # [A-08]
                    hit = bool(READING['ref0_is_liquidation']) and self.C[d] > 0
                else:
                    hit = abs(self.C[d] / self.REF[d] - 1.0) > self.cal.pct[d] + 0.005
                if hit:
                    self._liq = True
                    break
        return self._liq


# --------------------------------------------------------------------------------------
# one trade
# --------------------------------------------------------------------------------------
def _trade(col, t, entry, off, target, stop, max_days, time_exit, slip, cost, log=None):
    """The trade of the signal (t, code of `col`).

    Returns None when the signal is not filled, else the tuple
    (entry row, exit row, EP, XP, reason, reopen_exit).
    `log`, when a list, receives one line per decision (see explain()).
    """
    O, H, L, C, ADJ, TRD = col.O, col.H, col.L, col.C, col.ADJ, col.TRD
    cal = col.cal
    T = cal.T
    say = log.append if log is not None else (lambda s: None)

    def A(x, d):                              # adjusted price: A(x, d) = x[d] * adjf[d]  [A-10]
        return x[d] * ADJ[d]

    # ------------------------------------------------------------------ Entry
    is_moc = entry == 'moc'
    e = t if is_moc else t + 1
    if t < 0 or e >= T:                       # [A-04] t < 0; "e is past the panel"
        say(f"no trade: entry row {e} is outside the panel")
        return None
    if not TRD[e]:
        say(f"no trade: row {e} is not tradable")
        return None
    mkt, new = col.MKT[e], cal.new_table[e]   # "tick table and market of row e"
    strict = cost.strict_touch
    at_open = False
    if is_moc:
        if not (C[e] < col.upper(e)):
            say(f"no trade: moc needs C[e] {C[e]} < upper {col.upper(e)}")
            return None
        fill = C[e]
        ep_raw = C[e] * (1.0 + slip)
        say(f"moc entry on row {e}: fill {fill}, EPraw {ep_raw}")
    else:
        if col.STEP[e] != 1.0:
            say(f"no trade: step[e] = {col.STEP[e]} != 1")
            return None
        if col.REOPEN[e]:
            say("no trade: reopen[e]")
            return None
        if not (C[t] > 0):
            say(f"no trade: C[t] = {C[t]} is not > 0")
            return None
        if entry == 'moo':
            off = 0.10                        # "moo is loo with off = +0.10"  [A-06]
        lim = floor_tick(max(C[t], 1.0) * (1.0 + off), mkt, new)
        # [A-13] tick(lim) is the tick of the band holding lim, also when lim is a band edge
        thr = lim - tick(lim, mkt, new) if strict else lim
        at_open = O[e] <= thr
        if entry in ('moo', 'loo'):           # opening auction only
            is_filled = at_open
        else:                                 # limit rests all day
            is_filled = L[e] <= thr
        if not is_filled:
            say(f"no trade: {entry} lim {lim} thr {thr}, open {O[e]}, low {L[e]}")
            return None
        if at_open:
            fill = O[e]
            ep_raw = min(O[e] * (1.0 + slip), lim)
        else:                                 # "a resting limit pays no slippage"
            fill = lim
            ep_raw = lim
        say(f"{entry} entry on row {e}: lim {lim} thr {thr} at_open {at_open} fill {fill} EPraw {ep_raw}")

    # ------------------------------------------------------------------ Levels
    adj_e = ADJ[e]
    target_raw = ceil_tick(fill * (1.0 + target), mkt, new)
    TG = target_raw * adj_e
    LV = (target_raw + tick(target_raw, mkt, new)) * adj_e if strict else TG
    ST = fill * (1.0 - stop) * adj_e if stop is not None else None
    EP = ep_raw * adj_e
    say(f"levels: target_raw {target_raw} TG {TG} LV {LV} ST {ST} EP {EP} slip {slip}")

    # ------------------------------------------------------------------ Holding and exit
    z = col.z
    waiting = None                            # reason of the sell that waits for an open
    k = 0
    while True:                               # "there is no limit on k"
        d = e + k

        # 0. after the code's last row (the code is gone, or the panel ended)
        if d > z:
            z_is_panel_end = (z == T - 1)
            if (not z_is_panel_end) and col.liquidation_trading():
                xp = 0.0
            elif not TRD[z]:
                xp = A(C, z) * (1.0 - cost.halt_end_haircut)
            elif z_is_panel_end:
                xp = A(C, z) * (1.0 - slip)
            else:
                xp = A(C, z) * (1.0 - cost.delist_haircut)
            reason = 'open_at_end' if z_is_panel_end else 'delisted'
            say(f"row {d}: past the code's last row {z} -> {reason} at {xp}")
            return e, z, EP, xp, reason, False

        # 1. no trading on the row
        if not TRD[d]:
            if waiting is None:
                waiting = 'post_halt'
                say(f"row {d}: not tradable -> sell post_halt starts waiting")
            k += 1
            continue

        # 2. every print at the lower limit
        low_lim = col.lower(d)
        locked = H[d] <= low_lim and L[d] >= low_lim

        # 3. a sell is waiting  ([A-09]: the reopening haircut sits inside "if not locked")
        if waiting is not None:
            if not locked:
                if col.REOPEN[d]:
                    xp = A(O, d) * (1.0 - cost.halt_end_haircut)
                    say(f"row {d}: waiting {waiting} sold at the reopening, haircut -> {xp}")
                    return e, d, EP, xp, waiting, True
                xp = A(O, d) * (1.0 - slip)
                say(f"row {d}: waiting {waiting} sold at the open -> {xp}")
                return e, d, EP, xp, waiting, False
            say(f"row {d}: locked at the lower limit {low_lim}, {waiting} keeps waiting")
            k += 1
            continue

        # 4. locked: no step 5, no step 6, no closing sale in step 7
        if not locked:
            # 5. gap over the target at the open
            if k >= 1 and A(O, d) >= LV:
                xp = max(TG, A(O, d) * (1.0 - slip))
                say(f"row {d}: open {A(O, d)} >= LV -> target_gap at {xp}")
                return e, d, EP, xp, 'target_gap', False
            # 6. target inside the day
            if k == 0:
                if is_moc:
                    hit = False
                elif at_open and cost.entry_day_target == 'high':
                    hit = A(H, d) >= LV
                else:
                    hit = A(C, d) >= LV
            else:
                hit = A(H, d) >= LV
            if hit:
                say(f"row {d}: target hit -> {TG}")
                return e, d, EP, TG, 'target', False

        # 7. time limit, or the stop at the close
        if k >= max_days - 1:
            closing_sale = (time_exit == 'moc'
                            and not (is_moc and k == 0)
                            and not locked
                            and (C[d] > low_lim or L[d] < low_lim))
            if closing_sale:
                xp = A(C, d) * (1.0 - slip)
                say(f"row {d}: time exit at the close -> {xp}")
                return e, d, EP, xp, 'time', False
            waiting = 'time'
            say(f"row {d}: sell time starts waiting (locked {locked})")
        elif ST is not None and A(C, d) <= ST * (1.0 + STOP_TOL):
            waiting = 'stop_close'
            say(f"row {d}: close {A(C, d)} <= ST -> sell stop_close starts waiting")
        k += 1


# --------------------------------------------------------------------------------------
# simulate
# --------------------------------------------------------------------------------------
def _check_fraction(a, name):
    bad = np.isfinite(a) & ~((a > 0.0) & (a < 1.0))
    if bad.any():
        raise ValueError(f"{name} must be a fraction in (0, 1); got {a[bad][0]!r}")


def _prepare(P, ti, ni, exec_dict, cost_dict, off, target, impact):
    ti = np.asarray(ti, dtype=np.int64).ravel()
    ni = np.asarray(ni, dtype=np.int64).ravel()
    if len(ti) != len(ni):
        raise ValueError("ti and ni must have the same length")
    S = len(ti)
    ex, cost = _Exec(exec_dict), _Cost(cost_dict)
    cal = _Calendar(P['dates'])

    # off: "loo and limit only; may be given per signal"
    if ex.entry in ('loo', 'limit'):
        off_s = _per_signal(off, ex.off, S, 'off')
        if off_s is None:
            raise ValueError(f"a {ex.entry} entry needs `off`")
        fin = off_s[np.isfinite(off_s)]
        if ex.entry == 'limit' and (fin > 0.0).any():
            raise ValueError("limit needs off <= 0")
        if ex.entry == 'loo' and ((fin < -0.29) | (fin > 0.10)).any():
            raise ValueError("loo needs -0.29 <= off <= 0.10")
    elif ex.entry == 'moo':
        off_s = np.full(S, 0.10)              # "moo is loo with off = +0.10"
    else:
        off_s = np.full(S, np.nan)            # moc: no order price
    # target: "may be given per signal", mandatory
    target_s = _per_signal(target, ex.target, S, 'target')
    if target_s is None:
        raise ValueError("the target is mandatory (0.99 = no target in practice)")
    _check_fraction(target_s, 'target')
    # impact: "0 when not given"
    impact_s = _per_signal(impact, 0.0, S, 'impact')
    return ti, ni, S, ex, cost, cal, off_s, target_s, impact_s


def simulate(P, ti, ni, exec_dict, cost_dict, off=None, target=None, impact=None):
    """One trade per signal (ti[i], ni[i]); see SPEC.md "One trade per signal (t, n)".

    P            panel dict (dtlab.panel.load)
    ti, ni       signal row and column of each signal
    exec_dict    entry, off, target, stop, max_days, time_exit
    cost_dict    commission, tax_floor, tax_schedule, s0, impact_mult, strict_touch,
                 entry_day_target, halt_end_haircut, delist_haircut
    off, target  optional per-signal values (replace the ones of exec_dict)
    impact       optional per-signal sigma20 * sqrt(Q / ADV20)

    Returns a dict of arrays, one value per signal: filled, entry_t, exit_t, entry_px (EP,
    adjusted), exit_px (XP, adjusted), gross, net, reason, days, day1_target, reopen_exit
    [A-12]; and, for the portfolio, ti, ni, entry (the entry type), off (the offset each
    order was priced with; NaN for moc) and slip.
    """
    ti, ni, S, ex, cost, cal, off_s, target_s, impact_s = _prepare(
        P, ti, ni, exec_dict, cost_dict, off, target, impact)

    filled = np.zeros(S, dtype=bool)
    entry_t = np.full(S, -1, dtype=np.int64)
    exit_t = np.full(S, -1, dtype=np.int64)
    entry_px = np.full(S, np.nan)
    exit_px = np.full(S, np.nan)
    gross = np.full(S, np.nan)
    net = np.full(S, np.nan)
    reason = np.full(S, 'none', dtype='<U12')
    days = np.zeros(S, dtype=np.int64)
    day1_target = np.zeros(S, dtype=bool)
    reopen_exit = np.zeros(S, dtype=bool)
    slip_s = np.full(S, np.nan)

    # signals are visited column by column so that each column is read once
    visit = sorted(range(S), key=lambda i: (int(ni[i]), int(ti[i]), i))
    col, col_n = None, None
    for i in visit:
        n, t = int(ni[i]), int(ti[i])
        if n != col_n:
            col, col_n = _Column(P, n, cal), n
        slip = slippage(cost, impact_s[i])
        slip_s[i] = slip
        off_i, target_i = float(off_s[i]), float(target_s[i])
        if math.isnan(target_i) or (ex.entry in ('loo', 'limit') and math.isnan(off_i)):
            continue                          # [A-02] an undefined per-signal value: no trade
        r = _trade(col, t, ex.entry, off_i, target_i, ex.stop, ex.max_days, ex.time_exit,
                   slip, cost)
        if r is None:
            continue
        e, x, EP, XP, why, reo = r
        tax = max(cal.tax[x], cost.tax_floor) if cost.tax_schedule else cost.tax_floor
        filled[i] = True
        entry_t[i], exit_t[i] = e, x
        entry_px[i], exit_px[i] = EP, XP
        gross[i] = XP / EP - 1.0
        net[i] = XP * (1.0 - cost.commission - tax) / (EP * (1.0 + cost.commission)) - 1.0
        days[i] = x - e + 1
        reason[i] = why
        day1_target[i] = (why == 'target' and x == e)
        reopen_exit[i] = reo
    return dict(filled=filled, entry_t=entry_t, exit_t=exit_t, entry_px=entry_px, exit_px=exit_px,
                gross=gross, net=net, reason=reason, days=days, day1_target=day1_target,
                reopen_exit=reopen_exit,
                ti=ti.copy(), ni=ni.copy(), off=off_s, slip=slip_s,
                entry=np.full(S, ex.entry, dtype='<U5'))


def explain(P, t, n, exec_dict, cost_dict, off=None, target=None, impact=None):
    """The decisions of one trade, row by row, as a list of lines (for debugging a difference)."""
    one = lambda v: None if v is None else [v]
    ti, ni, S, ex, cost, cal, off_s, target_s, impact_s = _prepare(
        P, [t], [n], exec_dict, cost_dict, one(off), one(target), one(impact))
    log = []
    if math.isnan(float(target_s[0])) or (ex.entry in ('loo', 'limit') and math.isnan(float(off_s[0]))):
        return ["no trade: undefined per-signal off or target"]
    _trade(_Column(P, int(n), cal), int(t), ex.entry, float(off_s[0]), float(target_s[0]), ex.stop,
           ex.max_days, ex.time_exit, slippage(cost, impact_s[0]), cost, log)
    return log


# --------------------------------------------------------------------------------------
# ADV20, sigma20 and the impact input
# --------------------------------------------------------------------------------------
def _window_rows(t):
    """Rows t-19 .. t that exist; None when the window is undefined by [A-21]."""
    if t < 19 and READING['adv20_start'] == 'full_window':
        return None
    return range(max(0, t - 19), t + 1)


def _adv20_at(amount, tradable, t):
    """Median of `amount` over the tradable rows among t-19..t (at least 15), else NaN.
    amount, tradable: python lists of one code (amount holds float32 values)."""
    rows = _window_rows(t)
    if rows is None:
        return math.nan
    vals = [amount[d] for d in rows if tradable[d]]
    m = len(vals)
    if m < 15:
        return math.nan
    vals.sort()
    if m % 2 == 1:
        med = vals[m // 2]
    else:
        # the sum of two float32 values is exact in float64 and halving is exact, so rounding
        # this once to float32 gives the same number as the mean computed in float32
        med = (vals[m // 2 - 1] + vals[m // 2]) / 2.0
    return float(np.float32(med))             # "computed in float32"


def _sigma20_at(ret, tradable, t):
    """Standard deviation (n-1) of close / ref - 1 over the tradable rows among t-19..t
    (at least 15), else NaN.  ret: python list of close / ref - 1 of one code."""
    rows = _window_rows(t)
    if rows is None:
        return math.nan
    vals = [ret[d] for d in rows if tradable[d]]
    m = len(vals)
    if m < 15 or any(math.isnan(v) for v in vals):
        return math.nan
    mean = math.fsum(vals) / m
    return math.sqrt(math.fsum((v - mean) ** 2 for v in vals) / (m - 1))


def _amount_column(P, n):
    return np.asarray(P['amount'][:, n], dtype=np.float32).astype(np.float64).tolist()


def _return_column(P, n):
    c = np.asarray(P['close'][:, n], dtype=np.float64).tolist()
    r = np.asarray(P['ref'][:, n], dtype=np.float64).tolist()
    return [(c[d] / r[d] - 1.0) if r[d] != 0 else math.nan for d in range(len(c))]


def _tradable_column(P, n):
    return np.asarray(P['tradable'][:, n]).astype(bool).tolist()


def adv20(P):
    """The ADV20 matrix: ADV20[t, n] = median of `amount` over the tradable rows among
    t-19..t (at least 15).  NaN where undefined.  float32 ("computed in float32")."""
    T, N = P['amount'].shape
    out = np.full((T, N), np.nan, dtype=np.float32)
    for n in range(N):
        tr = _tradable_column(P, n)
        if not any(tr):
            continue
        a = _amount_column(P, n)
        for t in range(T):
            out[t, n] = _adv20_at(a, tr, t)
    return out


def sigma20(P):
    """sigma20[t, n] = standard deviation (n-1) of close / ref - 1 over the tradable rows
    among t-19..t (at least 15); NaN where undefined.  float64."""
    T, N = P['close'].shape
    out = np.full((T, N), np.nan)
    for n in range(N):
        tr = _tradable_column(P, n)
        if not any(tr):
            continue
        ret = _return_column(P, n)
        for t in range(T):
            out[t, n] = _sigma20_at(ret, tr, t)
    return out


def impact_input(P, ti, ni, Q):
    """The per-signal input `impact` = sigma20 * sqrt(Q / ADV20) at the signal row.

    Q: intended order value (a number or one per signal).  NaN where sigma20 or ADV20 is
    undefined or ADV20 is 0; simulate counts such a value as 0.02.
    """
    ti = np.asarray(ti, dtype=np.int64).ravel()
    ni = np.asarray(ni, dtype=np.int64).ravel()
    q = np.broadcast_to(np.asarray(Q, dtype=np.float64), ti.shape)
    out = np.full(len(ti), np.nan)
    cols = {}
    for i in range(len(ti)):
        n, t = int(ni[i]), int(ti[i])
        if n not in cols:
            cols[n] = (_amount_column(P, n), _return_column(P, n), _tradable_column(P, n))
        a, ret, tr = cols[n]
        adv, sig = _adv20_at(a, tr, t), _sigma20_at(ret, tr, t)
        if math.isfinite(adv) and math.isfinite(sig) and adv > 0 and q[i] >= 0:
            out[i] = sig * math.sqrt(q[i] / adv)
    return out


# --------------------------------------------------------------------------------------
# portfolio
# --------------------------------------------------------------------------------------
def _excluded_columns(P, skip_codes):
    """skip_codes: None, a bool mask over the columns, column numbers, or code strings.  [A-26]"""
    if skip_codes is None:
        return set()
    a = np.asarray(skip_codes)
    if a.dtype == bool:
        return set(np.flatnonzero(a).tolist())
    out = set()
    index = None
    for v in a.ravel().tolist():
        if isinstance(v, str):
            if index is None:
                index = {str(c): j for j, c in enumerate(np.asarray(P['codes']).tolist())}
            if v in index:
                out.add(index[v])
        else:
            out.add(int(v))
    return out


def _times(frac, x32):
    """frac * (a float32 panel value) under READING['cap_arith']  [A-22]."""
    if READING['cap_arith'] == 'float32':
        return float(np.float32(frac) * np.float32(x32))
    return frac * float(x32)


def portfolio(P, trades, score, slots, weight=None, max_new=None, gate=None, cap_frac=0.002,
              fill_cap=0.02, adv20=None, initial=None, start_t=None, end_t=None, skip_codes=None,
              entry=None, off=None):
    """Daily portfolio of SPEC.md "Portfolio", step by step.

    trades      dict returned by simulate (filled, exit_t, entry_px, net) plus the signal
                arrays ti, ni.  The entry type and the order offset of each signal are needed
                for the order day and for the cash the broker blocks [A-23]: they are read
                from trades['entry'] and trades['off'] (simulate puts them there) unless the
                arguments `entry` (one string or one per signal) and `off` are given.
    score       one number per signal (higher first; NaN = never ordered)
    slots       number of positions
    weight      fraction of the previous equity per order (default 1 / slots)
    max_new     orders per day (None = no limit)
    gate        bool per row, already aligned to ORDER days (None = always open)
    cap_frac    order cap as a fraction of ADV20[t, n]
    fill_cap    fill cap as a fraction of amount[d, n] of the order day
    adv20       the ADV20 matrix [T, N] (see adv20()); required
    initial     initial cash
    start_t, end_t   first and last day (inclusive)
    skip_codes  excluded codes: column numbers, code strings or a bool mask over the columns
    Returns     equity [T], invested [T] (value of the open positions after the close, i.e. the
                sum of step 5 [A-20]), cash [T], n_open [T] (number of positions open after the
                close), taken [S], notional [S], ordered [S] (selected in step 2, filled or
                not).  The per-day arrays are NaN outside start_t..end_t.
    """
    if adv20 is None:
        raise ValueError("the ADV20 matrix is required")
    if initial is None or start_t is None or end_t is None:
        raise ValueError("initial, start_t and end_t are required")
    ti = np.asarray(trades['ti'], dtype=np.int64).ravel()
    ni = np.asarray(trades['ni'], dtype=np.int64).ravel()
    S = len(ti)
    filled = np.asarray(trades['filled'], dtype=bool)
    exit_t = np.asarray(trades['exit_t'], dtype=np.int64)
    EP = np.asarray(trades['entry_px'], dtype=np.float64)
    net = np.asarray(trades['net'], dtype=np.float64)
    score = np.asarray(score, dtype=np.float64).ravel()
    if len(score) != S:
        raise ValueError("one score per signal is needed")
    T = len(P['dates'])
    start_t, end_t = int(start_t), int(end_t)
    if not (0 <= start_t <= end_t <= T - 1):             # [A-28]
        raise ValueError(f"start_t .. end_t = {start_t} .. {end_t} is not inside the panel rows 0 .. {T - 1}")
    weight = 1.0 / slots if weight is None else float(weight)
    excluded = _excluded_columns(P, skip_codes)

    # entry type and order offset of each signal
    if entry is None:
        entry = trades['entry'] if 'entry' in trades else None
    if entry is None:
        raise ValueError("the entry type is needed: trades['entry'] or entry=")
    entry_s = np.broadcast_to(np.asarray(entry, dtype=str), (S,))
    if not np.isin(entry_s, ('moo', 'loo', 'limit', 'moc')).all():
        raise ValueError("entry must be moo, loo, limit or moc")
    if off is None:
        off = trades['off'] if 'off' in trades else None
    if off is None:
        if np.isin(entry_s, ('loo', 'limit')).any():
            raise ValueError("the order offset is needed for loo / limit: trades['off'] or off=")
        off = np.nan
    off_s = np.broadcast_to(np.asarray(off, dtype=np.float64), (S,))

    # order day of each candidate, and `res`, the cash the broker blocks per won of order
    order_day = np.zeros(S, dtype=np.int64)
    res = np.zeros(S)
    for s in range(S):
        if entry_s[s] == 'moc':
            order_day[s] = ti[s]
            res[s] = 1.05
        else:
            order_day[s] = ti[s] + 1
            if entry_s[s] == 'moo':
                res[s] = 1.10                 # 1 + max(+0.10, 0)
            else:
                o = float(off_s[s])
                res[s] = 1.0 + max(o, 0.0) if not math.isnan(o) else 1.0   # [A-25]

    # the candidates of each order day, by score (highest first; ties: lower signal index first)
    by_day = {}
    for s in range(S):
        if math.isnan(score[s]):              # "a signal with a NaN score is never ordered"
            continue
        by_day.setdefault(int(order_day[s]), []).append(s)     # [A-24] every other signal
    for d in by_day:
        by_day[d].sort(key=lambda s: (-score[s], s))

    equity = np.full(T, np.nan)
    invested = np.full(T, np.nan)
    cash_out = np.full(T, np.nan)
    n_open = np.full(T, np.nan)
    taken = np.zeros(S, dtype=bool)
    ordered = np.zeros(S, dtype=bool)
    notional = np.zeros(S)

    cash = float(initial)
    eq_prev = float(initial)                  # "initial cash on the first day"
    positions = {}                            # signal -> notional; held after the previous close
    for d in range(start_t, end_t + 1):
        # 1. free cash, previous equity, positions held after the previous close
        free_cash = cash
        n_positions = len(positions)          # a position sold today still holds its slot ...
        held = {int(ni[s]) for s in positions}                 # ... and blocks its code today

        # 2. walk the day's candidates by score
        orders = []                           # (signal, size)
        ordered_today = set()
        gate_open = True if gate is None else bool(gate[d])
        for s in by_day.get(d, []):
            # first: stop the walk
            if n_positions + len(orders) >= slots:
                break
            if free_cash < 0.02 * eq_prev:    # [A-29] as written, no tolerance for rounding residues
                break
            if max_new is not None and len(orders) == max_new:
                break
            if not gate_open:
                break
            # then: skip the candidate
            n = int(ni[s])
            if n in held or n in excluded or n in ordered_today:
                continue
            adv = float(adv20[ti[s], n])
            cap = _times(cap_frac, adv) if math.isfinite(adv) else 0.0   # undefined ADV20 counts as 0
            size = min(eq_prev * weight, cap, free_cash / res[s])
            if not (size > 0):
                continue
            free_cash -= size * res[s]
            orders.append((s, size))
            ordered_today.add(n)
            ordered[s] = True

        # 3. filled orders become positions
        for s, size in orders:
            if not filled[s]:
                continue                      # costs nothing, frees its slot for the next day
            amt = float(P['amount'][d, ni[s]])
            room = _times(fill_cap, amt) if math.isfinite(amt) else 0.0   # [A-25]
            pos = min(size, room)
            if not (pos > 0):
                continue
            cash -= pos
            positions[s] = pos
            taken[s] = True
            notional[s] = pos                 # [A-27] the position, after the fill cap

        # 4. positions whose trade exits today are paid; the money is usable from d+1
        proceeds = 0.0
        for s in sorted(positions):
            if exit_t[s] == d:
                proceeds += positions.pop(s) * (1.0 + net[s])
        cash += proceeds

        # 5. equity after the close
        value = 0.0
        for s in sorted(positions):
            c = float(P['close'][d, ni[s]])
            if c > 0:
                value += positions[s] * c * float(P['adjf'][d, ni[s]]) / EP[s]
            else:                             # "notional itself when the close is 0 or undefined"
                value += positions[s]
        equity[d] = cash + value
        invested[d] = value
        cash_out[d] = cash
        n_open[d] = len(positions)
        eq_prev = equity[d]
    return dict(equity=equity, invested=invested, taken=taken, notional=notional,
                cash=cash_out, ordered=ordered, n_open=n_open)
