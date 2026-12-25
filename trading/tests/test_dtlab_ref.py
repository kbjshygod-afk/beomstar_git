"""Hand-made panels that exercise each rule of dtlab/SPEC.md (version 2) once.

Every expected number is worked out in the test from the sentences of the specification,
not taken from the implementation.  Run:  python -m pytest -q test_ref.py
"""
import math
import os
import sys

import numpy as np
import pytest

from dtlab.verify import ref_sim as R

HALT = 'halt'       # the code has a row but did not trade: O/H/L/volume 0, close carried
GONE = None         # the code has no row


# ======================================================================================
# a panel made by hand, with step / adjf / reopen worked out as "Panel fields" says
# ======================================================================================
def make_panel(codes, start='2016-01-04', market=1, dates=None):
    """codes: one list of rows per code.  A row is
         (o, h, l, c)                              a traded row
         dict(o=, h=, l=, c=, ref=, stocks=, volume=, amount=, market=, step=, reopen=)
         HALT or dict(halt=True, stocks=)          present, not traded
         GONE                                      no row
    ref defaults to the previous row's close (the own close on a first row), stocks to
    1,000,000, volume to 1,000, amount to volume * close.  step and reopen follow the
    specification unless forced.  Rows are consecutive business days from `start`."""
    N, T = len(codes), len(codes[0])
    assert all(len(c) == T for c in codes)
    f8 = lambda: np.zeros((T, N))
    P = dict(open=f8(), high=f8(), low=f8(), close=f8(), ref=f8(),
             volume=np.zeros((T, N), np.float32), amount=np.zeros((T, N), np.float32),
             stocks=np.zeros((T, N), np.float32),
             step=np.ones((T, N)), adjf=np.ones((T, N)),
             present=np.zeros((T, N), bool), tradable=np.zeros((T, N), bool),
             reopen=np.zeros((T, N), bool), market=np.zeros((T, N), np.int8))
    if dates is None:
        P['dates'] = np.busday_offset(np.datetime64(start), np.arange(T), roll='forward')
    else:
        P['dates'] = np.array(dates, dtype='datetime64[D]')
        assert len(P['dates']) == T
    P['codes'] = np.array(['%06d' % (n * 10) for n in range(N)])
    for n, rows in enumerate(codes):
        prev = None                                   # the previous row of the code
        for d, row in enumerate(rows):
            if row is GONE:
                continue
            if isinstance(row, str) and row == HALT:
                row = dict(halt=True)
            if isinstance(row, tuple):
                row = dict(o=row[0], h=row[1], l=row[2], c=row[3])
            halted = bool(row.get('halt', False))
            mkt = row.get('market', market)
            stocks = row.get('stocks', prev['stocks'] if prev else 1e6)
            if halted:
                o = h = l = vol = 0.0
                c = row.get('c', prev['close'] if prev else 0.0)
            else:
                o, h, l, c = row['o'], row['h'], row['l'], row['c']
                vol = row.get('volume', 1000.0)
            ref = row.get('ref', prev['close'] if prev else c)
            trad = (not halted) and o > 0 and h > 0 and l > 0 and vol > 0
            step, reopen = 1.0, False
            if prev is not None and prev['close'] > 0 and ref > 0:
                raw = ref / prev['close']
                step = raw if abs(raw - 1.0) > 0.002 else 1.0
                if trad and not prev['tradable'] and ref == o:          # reopened by auction
                    if abs(stocks / prev['stocks'] - 1.0) <= 0.001:
                        step = 1.0
                    else:
                        reopen = True
                if mkt != prev['market'] and abs(step - 1.0) <= 0.006:   # market transfer
                    step = 1.0
            step = row.get('step', step)
            reopen = row.get('reopen', reopen)
            P['open'][d, n], P['high'][d, n], P['low'][d, n], P['close'][d, n] = o, h, l, c
            P['ref'][d, n], P['volume'][d, n], P['stocks'][d, n] = ref, vol, stocks
            P['amount'][d, n] = row.get('amount', vol * c)
            P['present'][d, n], P['tradable'][d, n] = True, trad
            P['market'][d, n], P['step'][d, n], P['reopen'][d, n] = mkt, step, reopen
            prev = dict(close=c, stocks=stocks, tradable=trad, market=mkt)
        for d in range(T - 2, -1, -1):                # adjf = product of the step of all LATER rows
            P['adjf'][d, n] = P['adjf'][d + 1, n] * P['step'][d + 1, n]
    return P


def EX(entry='moo', off=None, target=0.03, stop=None, max_days=3, time_exit='moc'):
    return dict(entry=entry, off=off, target=target, stop=stop, max_days=max_days, time_exit=time_exit)


def one(P, t, ex, cost=None, n=0, **kw):
    """simulate one signal and return its fields as scalars"""
    kw = {k: [v] for k, v in kw.items()}
    r = R.simulate(P, [t], [n], ex, R.BASE if cost is None else cost, **kw)
    return {k: (v[0] if isinstance(v, np.ndarray) else v) for k, v in r.items()}


def net_of(xp, ep, tax=0.0030, commission=0.00015):
    return xp * (1 - commission - tax) / (ep * (1 + commission)) - 1


def unfilled(r):
    return (not r['filled'] and r['entry_t'] == -1 and r['exit_t'] == -1 and math.isnan(r['entry_px'])
            and math.isnan(r['exit_px']) and math.isnan(r['gross']) and math.isnan(r['net'])
            and r['reason'] == 'none' and r['days'] == 0 and not r['day1_target'] and not r['reopen_exit'])


FLAT = (10000, 10100, 9950, 10000)     # a quiet row at 10,000 (KOSPI: tick 50 from 10,000, 10 below)
S0 = 0.001                             # BASE slippage without impact


# ======================================================================================
# exchange rules
# ======================================================================================
def test_tick_table_until_2023_01_24_kospi():
    for p, tk in [(1, 1), (999, 1), (1000, 5), (4999, 5), (5000, 10), (9999, 10), (10000, 50),
                  (49999, 50), (50000, 100), (99999, 100), (100000, 500), (499999, 500),
                  (500000, 1000), (2000000, 1000)]:
        assert R.tick(p, 1, False) == tk, p


def test_tick_table_until_2023_01_24_kosdaq():
    for p, tk in [(999, 1), (1000, 5), (4999, 5), (5000, 10), (9999, 10), (10000, 50),
                  (49999, 50), (50000, 100), (99999, 100), (100000, 100), (700000, 100)]:
        assert R.tick(p, 2, False) == tk, p


def test_tick_table_from_2023_01_25_both_markets():
    for mk in (1, 2):
        for p, tk in [(999, 1), (1000, 1), (1999, 1), (2000, 5), (4999, 5), (5000, 10), (19999, 10),
                      (20000, 50), (49999, 50), (50000, 100), (199999, 100), (200000, 500),
                      (499999, 500), (500000, 1000)]:
            assert R.tick(p, mk, True) == tk, (mk, p)
    assert not R.is_new_table('2023-01-24') and R.is_new_table('2023-01-25')
    with pytest.raises(ValueError):
        R.tick(1000, 0, False)                         # market 0 = no row


def test_floor_and_ceil_tick():
    assert R.floor_tick(13195, 1, False) == 13150      # tick 50
    assert R.ceil_tick(7105, 1, False) == 7110         # tick 10
    assert R.ceil_tick(10351.5, 1, False) == 10400
    assert R.floor_tick(10350, 1, False) == 10350 == R.ceil_tick(10350, 1, False)
    assert R.ceil_tick(4998, 1, False) == 5000         # lands in the next band
    assert R.floor_tick(1003, 1, False) == 1000
    # the specification's example: ceil_tick(30 * 1.1) is 33 (30 * 1.1 is exactly 33.0 in binary64,
    # so this one does not need the 1e-7)
    assert 30 * 1.1 == 33 and R.ceil_tick(30 * 1.1, 1, False) == 33
    # the 1e-7 absorbs binary rounding: 50 * 1.1 = 55.00000000000001, 90 * 0.7 = 62.99999999999999
    assert 50 * 1.1 > 55 and math.ceil(50 * 1.1) == 56 and R.ceil_tick(50 * 1.1, 1, False) == 55
    assert 90 * 0.7 < 63 and math.floor(90 * 0.7) == 62 and R.floor_tick(90 * 0.7, 1, False) == 63
    assert R.floor_tick(11000.000000000002, 1, False) == 11000
    assert R.ceil_tick(10299.999999999998, 1, False) == 10300
    # the band is the one HOLDING p, before rounding: 9,996 has tick 10 and is ceiled to 10,000
    assert R.ceil_tick(9996, 1, False) == 10000
    assert R.ceil_tick(50040, 2, False) == 50100 and R.ceil_tick(50040, 1, False) == 50100
    assert R.floor_tick(117130, 1, False) == 117000 and R.floor_tick(117130, 2, False) == 117100
    assert R.floor_tick(14685, 1, True) == 14680 and R.floor_tick(14685, 1, False) == 14650


def test_daily_limits_width_is_cut_to_the_tick_of_the_reference():
    # the specification's example: ref 1,310 on KOSDAQ in 2015 -> w = 390, lower 920 (not 917)
    assert R.limit_width(1310, 2, False, 0.30) == 390
    assert R.lower_limit(1310, 2, False, 0.30) == 920
    assert R.upper_limit(1310, 2, False, 0.30) == 1700
    # ref 10,000: w = 3,000
    assert R.upper_limit(10000, 1, False, 0.30) == 13000
    assert R.lower_limit(10000, 1, False, 0.30) == 7000
    # ref 10,150: 3,045 cut to tick 50 -> 3,000; 13,150 and 7,150 (tick 10 there, on the grid)
    assert R.upper_limit(10150, 1, False, 0.30) == 13150
    assert R.lower_limit(10150, 1, False, 0.30) == 7150
    # ref 9,990: w = floor(2997 / 10) * 10 = 2,990; upper 12,980 floored to tick 50 -> 12,950
    assert R.upper_limit(9990, 1, False, 0.30) == 12950
    assert R.lower_limit(9990, 1, False, 0.30) == 7000
    # ref 90,100: w = 27,000; 117,100 is on the KOSDAQ grid (100) but not on KOSPI's (500)
    assert R.upper_limit(90100, 2, False, 0.30) == 117100
    assert R.upper_limit(90100, 1, False, 0.30) == 117000
    assert R.lower_limit(90100, 1, False, 0.30) == 63100
    # ref 5,010 (tick 10): w = 1,500; lower 3,510 is in the 5-won band
    assert R.lower_limit(5010, 1, False, 0.30) == 3510
    # ref 1,005 (tick 5): w = floor(301.5 / 5) * 5 = 300; lower 705 (tick 1), upper 1,305
    assert R.lower_limit(1005, 1, False, 0.30) == 705
    assert R.upper_limit(1005, 1, False, 0.30) == 1305
    # r = max(ref, 1): a reference of 0 or 1 has no width
    assert R.lower_limit(0, 1, False, 0.30) == 1 == R.upper_limit(0, 1, False, 0.30)
    assert R.lower_limit(3, 1, False, 0.30) == 3 and R.upper_limit(3, 1, False, 0.30) == 3
    assert R.lower_limit(4, 1, False, 0.30) == 3 and R.upper_limit(4, 1, False, 0.30) == 5


def test_daily_limits_15_percent_era_and_new_tick_table():
    assert R.limit_pct('2015-06-12') == 0.15 and R.limit_pct('2015-06-15') == 0.30
    assert R.upper_limit(10000, 1, False, 0.15) == 11500
    assert R.lower_limit(10000, 1, False, 0.15) == 8500
    # ref 10,150 at 15%: 1,522.5 cut to 1,500 -> 11,650 / 8,650
    assert R.upper_limit(10150, 1, False, 0.15) == 11650
    assert R.lower_limit(10150, 1, False, 0.15) == 8650
    # ref 1,999: tick 1 in the table of 2023 (w = 599), tick 5 before (w = 595)
    assert R.limit_width(1999, 1, True, 0.30) == 599
    assert R.upper_limit(1999, 1, True, 0.30) == 2595       # 2,598 floored to tick 5
    assert R.lower_limit(1999, 1, True, 0.30) == 1400
    assert R.limit_width(1999, 1, False, 0.30) == 595
    assert R.upper_limit(1999, 1, False, 0.30) == 2590      # 2,594 floored
    assert R.lower_limit(1999, 1, False, 0.30) == 1405      # 1,404 ceiled
    # ref 15,000: tick 10 from 2023 (w = 4,500 either way); 19,500 / 10,500
    assert R.upper_limit(15000, 2, True, 0.30) == 19500
    assert R.lower_limit(15000, 2, True, 0.30) == 10500


def test_tax_schedule_by_exit_date():
    for date, rate in [('2014-01-02', .0030), ('2019-05-29', .0030), ('2019-05-30', .0025),
                       ('2020-12-30', .0025), ('2020-12-31', .0025), ('2021-01-04', .0023),
                       ('2022-12-29', .0023), ('2023-01-02', .0020), ('2023-12-28', .0020),
                       ('2024-01-02', .0018), ('2024-12-30', .0018), ('2025-01-02', .0015),
                       ('2025-12-30', .0015), ('2026-01-02', .0020), ('2030-06-03', .0020)]:
        assert R.tax_rate(date) == rate, date


def test_cost_sets():
    assert R.BASE == dict(commission=0.00015, tax_floor=0.0020, tax_schedule=True, s0=0.0010,
                          impact_mult=1.0, strict_touch=True, entry_day_target='high',
                          halt_end_haircut=0.5, delist_haircut=0.02)
    assert R.C2 == dict(R.BASE, s0=0.0025, impact_mult=2.0)
    assert R.E0 == dict(R.BASE, entry_day_target='close')
    assert R.WORST == dict(R.BASE, s0=0.0025, impact_mult=2.0, entry_day_target='close',
                           halt_end_haircut=1.0, delist_haircut=1.0)
    assert R.TOUCH == dict(R.BASE, strict_touch=False)
    assert R.C0 == dict(R.BASE, s0=0.0, impact_mult=0.0)


# ======================================================================================
# entries
# ======================================================================================
def test_moo_entry_and_time_exit_at_the_close():
    # signal row 0 (close 10,000).  moo = loo with off +0.10: lim = floor_tick(11,000) = 11,000,
    # strict thr = 10,950; open 10,000 <= thr -> at_open, fill 10,000,
    # EPraw = min(10,000 * 1.001, 11,000) = 10,010.  Target 3%: 10,300, LV = 10,350 (strict).
    P = make_panel([[FLAT, (10000, 10100, 9950, 10050), FLAT, FLAT]])
    r = one(P, 0, EX(max_days=2))
    ep, xp = 10000 * (1 + S0), 10000 * (1 - S0)
    assert r['filled'] and r['entry_t'] == 1 and r['exit_t'] == 2 and r['days'] == 2
    assert r['reason'] == 'time' and not r['day1_target'] and not r['reopen_exit']
    assert r['entry_px'] == pytest.approx(ep, rel=1e-12)
    assert r['exit_px'] == pytest.approx(xp, rel=1e-12)
    assert r['gross'] == pytest.approx(xp / ep - 1, rel=1e-12)
    assert r['net'] == pytest.approx(net_of(xp, ep, 0.0030), rel=1e-12)      # 2016: tax 0.30%
    assert r['net'] < r['gross']


def test_moo_is_a_limit_order_10_percent_above_the_previous_close():
    row = lambda o: (o, o + 50, o - 100, o)
    # open 10,950 = thr: filled; 10,950 * 1.001 = 10,960.95 < lim
    r = one(make_panel([[FLAT, row(10950), FLAT]]), 0, EX(max_days=5))
    assert r['filled'] and r['entry_px'] == pytest.approx(10950 * 1.001, rel=1e-12)
    # open 11,000 = lim: the order is only touched -> no fill under strict_touch
    P = make_panel([[FLAT, row(11000), FLAT]])
    assert unfilled(one(P, 0, EX(max_days=5)))
    # ... and filled without it, the entry price capped at lim: min(11,011, 11,000)
    r = one(P, 0, EX(max_days=5), R.TOUCH)
    assert r['filled'] and r['entry_px'] == pytest.approx(11000, rel=1e-12)
    # open above the order price: never
    assert unfilled(one(make_panel([[FLAT, row(11050), FLAT]]), 0, EX(max_days=5), R.TOUCH))
    # an `off` given for a moo entry is ignored
    r = one(make_panel([[FLAT, row(10950), FLAT]]), 0, EX(off=-0.05, max_days=5))
    assert r['filled']
    # the slippage is capped by the order price: impact 0.01 -> slip 0.011 -> 11,070.45 -> 11,000
    r = one(make_panel([[FLAT, row(10950), FLAT]]), 0, EX(max_days=5), impact=0.01)
    assert r['entry_px'] == pytest.approx(11000, rel=1e-12)


def test_entry_needs_a_tradable_row_inside_the_panel():
    assert unfilled(one(make_panel([[FLAT, HALT, FLAT]]), 0, EX()))
    assert unfilled(one(make_panel([[FLAT, GONE, GONE]]), 0, EX()))
    assert unfilled(one(make_panel([[FLAT, FLAT]]), 1, EX()))              # e = 2 is past the panel
    assert unfilled(one(make_panel([[FLAT, HALT, FLAT]]), 1, EX(entry='moc', max_days=2)))
    # a halted SIGNAL row with a carried close is fine for a moo entry (only C[t] > 0 is asked)
    r = one(make_panel([[FLAT, HALT, FLAT, FLAT]]), 1, EX(max_days=1))
    assert r['filled'] and r['entry_t'] == 2
    # no row at t: C[t] = 0
    assert unfilled(one(make_panel([[GONE, FLAT, FLAT]]), 0, EX()))
    # ... also when the order price max(C[t], 1) * 1.1 -> 1 won would be met by an open of 1 won
    penny = (1, 2, 1, 1)
    assert unfilled(one(make_panel([[GONE, penny, penny]]), 0, EX(max_days=1), R.TOUCH))
    assert unfilled(one(make_panel([[GONE, penny, penny]]), 0, EX(entry='limit', off=0.0, max_days=1), R.TOUCH))
    r = one(make_panel([[penny, penny, penny]]), 0, EX(max_days=1), R.TOUCH)       # with a close at t: lim 1
    assert r['filled'] and r['entry_px'] == pytest.approx(1.0, rel=1e-12)


def test_moo_loo_limit_need_step_1_and_no_reopen_but_moc_does_not():
    split = dict(o=5000, h=5050, l=4950, c=5000, ref=5000)                  # step 0.5 on row 1
    P = make_panel([[FLAT, split, (5000, 5050, 4950, 5000), (5000, 5050, 4950, 5000)]])
    assert P['step'][1, 0] == 0.5 and P['adjf'][:, 0].tolist() == [0.5, 1, 1, 1]
    for entry, off in (('moo', None), ('loo', 0.05), ('limit', -0.01)):
        assert unfilled(one(P, 0, EX(entry=entry, off=off)))
    r = one(P, 1, EX(entry='moc', max_days=2))
    assert r['filled'] and r['entry_t'] == 1
    # a row flagged reopen (halt, changed share count, ref == open): the step is kept
    reo = dict(o=21000, h=21500, l=20800, c=21000, ref=21000, stocks=5e5)
    P = make_panel([[FLAT, HALT, reo, (21000, 21500, 20800, 21000), (21000, 21500, 20800, 21000)]])
    assert P['reopen'][:, 0].tolist() == [False, False, True, False, False] and P['step'][2, 0] == 2.1
    for entry, off in (('moo', None), ('loo', 0.05), ('limit', -0.01)):
        assert unfilled(one(P, 1, EX(entry=entry, off=off)))
    assert one(P, 2, EX(entry='moc', max_days=2))['filled']
    # even with a forced step of 1 the reopen flag alone forbids the entry
    reo1 = dict(reo, step=1.0, reopen=True)
    P = make_panel([[(21000, 21500, 20800, 21000), HALT, reo1, (21000, 21500, 20800, 21000)]])
    assert unfilled(one(P, 1, EX(max_days=1)))
    P['reopen'][2, 0] = False
    assert one(P, 1, EX(max_days=1))['filled']


def test_loo_entry_only_in_the_opening_auction():
    # off -2%: lim = floor_tick(9,800) = 9,800 (tick 10); strict thr = 9,790
    ex = EX(entry='loo', off=-0.02, max_days=5)
    r = one(make_panel([[FLAT, (9790, 9900, 9700, 9800), FLAT]]), 0, ex)
    assert r['filled'] and r['entry_px'] == pytest.approx(min(9790 * 1.001, 9800), rel=1e-12)
    assert r['entry_px'] == pytest.approx(9799.79, rel=1e-12)
    # open 9,800 touches the order: strict no, touch yes (entry price capped at lim)
    P = make_panel([[FLAT, (9800, 9900, 9700, 9800), FLAT]])
    assert unfilled(one(P, 0, ex))
    assert one(P, 0, ex, R.TOUCH)['entry_px'] == pytest.approx(9800, rel=1e-12)
    # open above, low far below the order: a loo does not rest
    assert unfilled(one(make_panel([[FLAT, (9900, 9950, 9500, 9600), FLAT]]), 0, ex, R.TOUCH))
    # a big slippage is capped at the order price: slip 0.011 -> 9,897.69 -> 9,800
    r = one(make_panel([[FLAT, (9790, 9900, 9700, 9800), FLAT]]), 0, ex, impact=0.01)
    assert r['entry_px'] == pytest.approx(9800, rel=1e-12)
    # off +5%: lim 10,500, thr 10,450
    ex = EX(entry='loo', off=0.05, max_days=5)
    assert one(make_panel([[FLAT, (10450, 10500, 10400, 10450), FLAT]]), 0, ex)['filled']
    assert unfilled(one(make_panel([[FLAT, (10500, 10500, 10400, 10450), FLAT]]), 0, ex))
    # the order price is floored to the tick: 10,050 * 0.98 = 9,849 -> 9,840
    P = make_panel([[(10050, 10100, 10000, 10050), (9840, 9900, 9800, 9850), FLAT]])
    assert one(P, 0, EX(entry='loo', off=-0.02, max_days=5), R.TOUCH)['filled']
    P = make_panel([[(10050, 10100, 10000, 10050), (9845, 9900, 9800, 9850), FLAT]])
    assert unfilled(one(P, 0, EX(entry='loo', off=-0.02, max_days=5), R.TOUCH))


def test_limit_entry_rests_all_day():
    ex = EX(entry='limit', off=-0.02, max_days=5)                 # lim 9,800, strict thr 9,790
    # open above, low trades through: fill = lim, no slippage
    r = one(make_panel([[FLAT, (9900, 9950, 9790, 9900), FLAT]]), 0, ex)
    assert r['filled'] and r['entry_px'] == pytest.approx(9800, rel=1e-12)
    # low only touches the order: strict no, touch yes
    P = make_panel([[FLAT, (9900, 9950, 9800, 9900), FLAT]])
    assert unfilled(one(P, 0, ex))
    assert one(P, 0, ex, R.TOUCH)['entry_px'] == pytest.approx(9800, rel=1e-12)
    assert unfilled(one(make_panel([[FLAT, (9900, 9950, 9810, 9900), FLAT]]), 0, ex, R.TOUCH))
    # open below the order: bought in the opening auction at the open, with slippage
    r = one(make_panel([[FLAT, (9700, 9750, 9650, 9700), FLAT]]), 0, ex)
    assert r['entry_px'] == pytest.approx(9700 * 1.001, rel=1e-12)
    # open = lim under strict touch is not at_open; it fills at lim once the low trades through
    r = one(make_panel([[FLAT, (9800, 9850, 9790, 9800), FLAT]]), 0, ex)
    assert r['entry_px'] == pytest.approx(9800, rel=1e-12)
    # ... under TOUCH the same row is at_open: min(9,800 * 1.001, 9,800) = 9,800
    r = one(make_panel([[FLAT, (9800, 9850, 9790, 9800), FLAT]]), 0, ex, R.TOUCH)
    assert r['entry_px'] == pytest.approx(9800, rel=1e-12)
    # the target is measured from the fill: 9,800 * 1.03 = 10,094 -> 10,100, LV 10,150
    P = make_panel([[FLAT, (9900, 9950, 9790, 9900), (9900, 10150, 9900, 10000), FLAT]])
    r = one(P, 0, ex)
    assert r['reason'] == 'target' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(10100, rel=1e-12)
    assert r['gross'] == pytest.approx(10100 / 9800 - 1, rel=1e-12)


def test_strict_touch_threshold_at_a_band_edge_is_literal():
    # [A-13] C[t] 10,150, off -1%: lim = floor_tick(10,048.5) = 10,000; tick(lim) = 50 -> thr = 9,950,
    # although the next price below 10,000 is 9,990.
    ex = EX(entry='limit', off=-0.01, max_days=5)
    sig = (10150, 10200, 10100, 10150)
    # low 9,960: traded 4 real ticks through the order, but not through thr -> no fill
    assert unfilled(one(make_panel([[sig, (10100, 10150, 9960, 10000), FLAT]]), 0, ex))
    # open 9,990 is below the order but above thr: not at_open; the low reaches thr -> booked at lim,
    # which is above the day's high of 9,990
    r = one(make_panel([[sig, (9990, 9990, 9950, 9960), FLAT]]), 0, ex)
    assert r['filled'] and r['entry_px'] == pytest.approx(10000, rel=1e-12)
    # without strict touch: at_open at 9,990 with slippage, capped at lim
    r = one(make_panel([[sig, (9990, 9990, 9950, 9960), FLAT]]), 0, ex, R.TOUCH)
    assert r['entry_px'] == pytest.approx(9990 * 1.001, rel=1e-12)
    # the levels of that resting fill come from fill = lim (10,000), not from the open (9,990):
    # target 3.51% -> ceil_tick(10,351) = 10,400, LV 10,450 (from 9,990 it would be 10,350 / 10,400)
    exl = EX(entry='limit', off=-0.01, target=0.0351, max_days=3)
    P = make_panel([[sig, (9990, 9990, 9950, 9960), (10000, 10400, 9950, 10000),
                     (10000, 10450, 9950, 10000), FLAT]])
    r = one(P, 0, exl)
    assert r['reason'] == 'target' and r['exit_t'] == 3 and r['exit_px'] == pytest.approx(10400, rel=1e-12)


def test_moc_entry():
    # bought in the closing auction of the signal row at C * (1 + slip); nothing else on that row
    P = make_panel([[FLAT, (10000, 11000, 9000, 10000), (10100, 10200, 10050, 10150), FLAT]])
    r = one(P, 1, EX(entry='moc', stop=0.05, max_days=1, time_exit='moo'))
    assert r['filled'] and r['entry_t'] == 1
    assert r['entry_px'] == pytest.approx(10000 * 1.001, rel=1e-12)
    # max_days 1: the time sell waits for the next open
    assert r['reason'] == 'time' and r['exit_t'] == 2 and r['days'] == 2
    assert r['exit_px'] == pytest.approx(10100 * 0.999, rel=1e-12)
    # max_days 2, moc: sold at the close of the next row
    r = one(P, 1, EX(entry='moc', max_days=2, time_exit='moc'))
    assert r['reason'] == 'time' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(10150 * 0.999, rel=1e-12)
    # the target can be hit from the next row on (fill 10,000 -> 10,300, LV 10,350)
    P = make_panel([[FLAT, (10000, 11000, 9000, 10000), (10100, 10350, 10050, 10150), FLAT]])
    r = one(P, 1, EX(entry='moc', max_days=3))
    assert r['reason'] == 'target' and r['exit_t'] == 2 and not r['day1_target']
    # "Entry row of a moc entry: never": a target so small that the level is the close itself
    # (target_raw = ceil_tick(10,000.00000001) = 10,000 = LV without strict touch) is not hit on the
    # entry row; the next open (10,100 >= LV) is a gap: max(TG, 10,100 * 0.999)
    P2 = make_panel([[FLAT, (10000, 11000, 9000, 10000), (10100, 10200, 10050, 10150), FLAT]])
    r = one(P2, 1, EX(entry='moc', target=1e-12, max_days=3), R.TOUCH)
    assert r['reason'] == 'target_gap' and r['exit_t'] == 2 and not r['day1_target']
    assert r['exit_px'] == pytest.approx(10100 * 0.999, rel=1e-12)
    # close at the upper limit: no entry (ref 10,000 -> upper 13,000); one tick below: entry
    assert unfilled(one(make_panel([[FLAT, (12000, 13000, 12000, 13000), FLAT]]), 1, EX(entry='moc', max_days=2)))
    assert one(make_panel([[FLAT, (12000, 13000, 12000, 12950), FLAT]]), 1, EX(entry='moc', max_days=2))['filled']
    # "A moc entry with max_days = 1 must use time_exit = moo"
    with pytest.raises(ValueError):
        one(P, 1, EX(entry='moc', max_days=1, time_exit='moc'))
    # step 7 itself has no closing sale "on the entry row of a moc entry" (below the parameter check)
    cal = R._Calendar(P['dates'])
    got = R._trade(R._Column(P, 0, cal), 1, 'moc', float('nan'), 0.03, None, 1, 'moc', 0.001, R._Cost(R.BASE))
    assert got[1] == 2 and got[4] == 'time' and got[3] == pytest.approx(10100 * 0.999, rel=1e-12)


def test_parameter_checks():
    P = make_panel([[FLAT, FLAT, FLAT]])
    with pytest.raises(ValueError):
        one(P, 0, EX(entry='limit', off=0.01))                     # limit needs off <= 0
    with pytest.raises(ValueError):
        one(P, 0, EX(entry='loo', off=0.11))                       # loo needs off <= 0.10
    with pytest.raises(ValueError):
        one(P, 0, EX(entry='loo', off=-0.30))                      # loo needs off >= -0.29
    with pytest.raises(ValueError):
        one(P, 0, EX(entry='loo'))                                 # no off at all
    with pytest.raises(ValueError):
        one(P, 0, EX(target=None))                                 # the target is mandatory
    for bad in (0.0, 1.0, 1.5, -0.1):
        with pytest.raises(ValueError):
            one(P, 0, EX(target=bad))
        with pytest.raises(ValueError):
            one(P, 0, EX(stop=bad))
    with pytest.raises(ValueError):
        one(P, 0, EX(max_days=0))
    with pytest.raises(ValueError):
        one(P, 0, EX(time_exit='close'))
    assert one(P, 0, EX(target=0.99))['filled']
    # "stop (fraction or none)": None, and NaN read as none [A-05]
    a, b = one(P, 0, EX(stop=None)), one(P, 0, EX(stop=float('nan')))
    assert a['filled'] and b['filled'] and a['exit_t'] == b['exit_t'] and a['net'] == b['net']


def test_per_signal_off_and_target():
    # two signals on the same rows with their own order price and target
    P = make_panel([[FLAT, (9790, 10150, 9700, 9800), (9800, 10000, 9700, 9900), FLAT]])
    r = R.simulate(P, [0, 0, 0], [0, 0, 0], EX(entry='loo', off=-0.01, target=0.5, max_days=2), R.BASE,
                   off=[-0.02, -0.03, np.nan], target=[0.03, 0.03, 0.03])
    # off -2%: lim 9,800, thr 9,790 -> filled at the open 9,790; off -3%: lim 9,700, thr 9,690 -> not
    assert r['filled'].tolist() == [True, False, False]            # NaN off: no trade
    # fill 9,790: target_raw = ceil_tick(10,083.7) = 10,100, LV 10,150 -> hit by the high of row 1
    assert r['reason'].tolist() == ['target', 'none', 'none']
    assert r['exit_px'][0] == pytest.approx(10100, rel=1e-12) and r['day1_target'][0]
    r = R.simulate(P, [0, 0], [0, 0], EX(entry='loo', off=-0.02, target=0.5, max_days=2), R.BASE,
                   target=[0.04, np.nan])
    # target 4%: ceil_tick(10,181.6) = 10,200 -> not reached; time exit at the close of row 2
    assert r['filled'].tolist() == [True, False] and r['reason'][0] == 'time'
    assert r['exit_px'][0] == pytest.approx(9900 * 0.999, rel=1e-12)


# ======================================================================================
# slippage
# ======================================================================================
def test_slippage_from_impact():
    P = make_panel([[FLAT, FLAT, FLAT]])
    ex = EX(max_days=1)                                             # in at the open, out at the close
    for cost, imp, slip in [(R.BASE, None, 0.001), (R.BASE, 0.004, 0.005), (R.BASE, 0.05, 0.02),
                            (R.C2, 0.004, 0.0025 + 0.008), (R.C2, None, 0.0025), (R.C0, 0.05, 0.0),
                            (R.BASE, float('nan'), 0.02),           # undefined: 0.001 + 0.02 capped
                            (R.C0, float('nan'), 0.0)]:             # [A-01]: 0 + 0 * 0.02
        r = one(P, 0, ex) if imp is None else one(P, 0, ex, cost, impact=imp)
        if imp is None:
            r = one(P, 0, ex, cost)
        assert r['entry_px'] == pytest.approx(10000 * (1 + slip), rel=1e-12), (imp, slip)
        assert r['exit_px'] == pytest.approx(10000 * (1 - slip), rel=1e-12)
        assert r['slip'] == pytest.approx(slip, abs=1e-15)
    old = R.READING['undefined_impact']
    try:                                                            # the other reading of [A-01]
        R.READING['undefined_impact'] = 'slip'
        assert one(P, 0, ex, R.C0, impact=float('nan'))['slip'] == 0.02
    finally:
        R.READING['undefined_impact'] = old


# ======================================================================================
# target
# ======================================================================================
def test_target_touch_versus_trade_through():
    # fill 10,000 -> TG 10,300, LV 10,350 under strict_touch
    P = make_panel([[FLAT, FLAT, (10000, 10300, 9950, 10000), (10000, 10350, 9950, 10000), FLAT]])
    r = one(P, 0, EX(max_days=5))
    assert r['reason'] == 'target' and r['exit_t'] == 3             # needs one tick through
    assert r['exit_px'] == pytest.approx(10300, rel=1e-12)          # and still sells at TG
    assert r['gross'] == pytest.approx(10300 / 10010 - 1, rel=1e-12)
    assert r['net'] == pytest.approx(net_of(10300, 10010), rel=1e-12)
    r = one(P, 0, EX(max_days=5), R.TOUCH)
    assert r['reason'] == 'target' and r['exit_t'] == 2             # a touch is enough
    # the target is ceiled to the tick: fill 10,050 * 1.03 = 10,351.5 -> 10,400 (LV 10,450)
    P = make_panel([[FLAT, (10050, 10100, 10000, 10050), (10050, 10400, 10000, 10100),
                     (10100, 10450, 10000, 10100), FLAT]])
    r = one(P, 0, EX(max_days=5))
    assert r['exit_t'] == 3 and r['exit_px'] == pytest.approx(10400, rel=1e-12)
    assert one(P, 0, EX(max_days=5), R.TOUCH)['exit_t'] == 2


def test_target_on_the_entry_day():
    hi = (10000, 10350, 9950, 10000)                                # high reaches LV, close does not
    P = make_panel([[FLAT, hi, FLAT, FLAT]])
    # bought at the open, entry_day_target high: the high counts
    r = one(P, 0, EX(max_days=2))
    assert r['reason'] == 'target' and r['exit_t'] == 1 and r['days'] == 1 and r['day1_target']
    assert r['exit_px'] == pytest.approx(10300, rel=1e-12)
    # entry_day_target close (E0): only the close counts -> time exit on row 2
    r = one(P, 0, EX(max_days=2), R.E0)
    assert r['reason'] == 'time' and r['exit_t'] == 2 and not r['day1_target']
    # ... and a close at LV does count
    r = one(make_panel([[FLAT, (10000, 10400, 9950, 10350), FLAT]]), 0, EX(max_days=2), R.E0)
    assert r['reason'] == 'target' and r['day1_target'] and r['exit_px'] == pytest.approx(10300, rel=1e-12)
    # a resting limit fill (not at_open) uses the close even with entry_day_target high:
    # lim 9,800 -> target 10,100, LV 10,150; the high 10,200 does not count, the close 10,000 is below
    ex = EX(entry='limit', off=-0.02, max_days=2)
    P = make_panel([[FLAT, (9900, 10200, 9790, 10000), (10000, 10050, 9950, 10000), FLAT]])
    r = one(P, 0, ex)
    assert r['reason'] == 'time' and r['exit_t'] == 2
    P = make_panel([[FLAT, (9900, 10200, 9790, 10150), FLAT]])
    r = one(P, 0, ex)
    assert r['reason'] == 'target' and r['day1_target'] and r['gross'] == pytest.approx(10100 / 9800 - 1, rel=1e-12)
    # a limit order filled AT the open uses the high: fill 9,700 -> ceil_tick(9,991) = 10,000, LV 10,050
    P = make_panel([[FLAT, (9700, 10050, 9650, 9800), (9800, 9900, 9700, 9800), FLAT]])
    r = one(P, 0, ex)
    assert r['reason'] == 'target' and r['day1_target'] and r['exit_px'] == pytest.approx(10000, rel=1e-12)
    r = one(P, 0, ex, R.E0)                                         # close 9,800 < LV: time exit on row 2
    assert r['reason'] == 'time' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(9800 * 0.999, rel=1e-12)


def test_gap_through_the_target():
    # open of a later row at or above LV: sold in the opening auction at max(TG, open * (1 - slip))
    P = make_panel([[FLAT, FLAT, (10500, 10600, 10400, 10450), FLAT]])
    r = one(P, 0, EX(max_days=5))
    assert r['reason'] == 'target_gap' and r['exit_t'] == 2 and r['days'] == 2
    assert r['exit_px'] == pytest.approx(10500 * 0.999, rel=1e-12)
    # open exactly at LV = 10,350: 10,339.65 > TG
    P = make_panel([[FLAT, FLAT, (10350, 10400, 10300, 10350), FLAT]])
    assert one(P, 0, EX(max_days=5))['exit_px'] == pytest.approx(10350 * 0.999, rel=1e-12)
    # with a slippage of 2% the open less slippage is below TG: the resting order fills at TG
    r = one(P, 0, EX(max_days=5), impact=0.05)
    assert r['reason'] == 'target_gap' and r['exit_px'] == pytest.approx(10300, rel=1e-12)
    # open at TG but below LV: not a gap under strict touch; the day's high decides (step 6)
    P = make_panel([[FLAT, FLAT, (10300, 10300, 10200, 10250), (10250, 10350, 10200, 10250), FLAT]])
    r = one(P, 0, EX(max_days=5))
    assert r['reason'] == 'target' and r['exit_t'] == 3
    r = one(P, 0, EX(max_days=5), R.TOUCH)                           # LV = TG: a gap at TG itself
    assert r['reason'] == 'target_gap' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(10300, rel=1e-12)
    # no gap rule on the entry row (k = 0): a moo bought at 10,950 has target 11,300 / LV 11,350
    P = make_panel([[FLAT, (10950, 11000, 10900, 10950), FLAT]])
    assert one(P, 0, EX(max_days=1))['reason'] == 'time'


# ======================================================================================
# stop at the close
# ======================================================================================
def test_close_stop_sells_at_the_next_open():
    ex = EX(stop=0.05, max_days=5)                                  # fill 10,000 -> ST 9,500
    P = make_panel([[FLAT, (10000, 10100, 9400, 9500), (9600, 9700, 9550, 9650), FLAT]])
    r = one(P, 0, ex)
    assert r['reason'] == 'stop_close' and r['exit_t'] == 2 and r['days'] == 2
    assert r['exit_px'] == pytest.approx(9600 * 0.999, rel=1e-12)
    # the intraday low does not matter, only the close
    P = make_panel([[FLAT, (10000, 10100, 9000, 9510), FLAT, FLAT, FLAT, FLAT, FLAT]])
    assert one(P, 0, ex)['reason'] == 'time'
    # the waiting sell goes at the open even when that open is above the target
    P = make_panel([[FLAT, (10000, 10100, 9400, 9500), (10500, 10600, 10400, 10500), FLAT]])
    r = one(P, 0, ex)
    assert r['reason'] == 'stop_close' and r['exit_px'] == pytest.approx(10500 * 0.999, rel=1e-12)
    # on the row k = max_days - 1 the time exit comes instead of the stop
    P = make_panel([[FLAT, FLAT, (10000, 10100, 9400, 9450), (9600, 9700, 9550, 9650), FLAT]])
    r = one(P, 0, EX(stop=0.05, max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(9450 * 0.999, rel=1e-12)
    r = one(P, 0, EX(stop=0.05, max_days=2, time_exit='moo'))
    assert r['reason'] == 'time' and r['exit_t'] == 3 and r['exit_px'] == pytest.approx(9600 * 0.999, rel=1e-12)
    # the stop is measured from the fill (the open), not from the entry price with slippage:
    # slip 2% -> EP 10,200; ST stays 9,500, so a close of 9,600 is no stop (from EP it would be 9,690)
    P = make_panel([[FLAT, (10000, 10100, 9550, 9600), (9700, 9800, 9600, 9700), FLAT, FLAT]])
    r = one(P, 0, EX(stop=0.05, max_days=3), impact=0.05)
    assert r['entry_px'] == pytest.approx(10200, rel=1e-12) and r['reason'] == 'time' and r['exit_t'] == 3
    # the stop is measured from the fill, also for a resting limit (9,800 -> ST 9,310)
    exl = EX(entry='limit', off=-0.02, stop=0.05, max_days=5)
    P = make_panel([[FLAT, (9900, 9950, 9300, 9310), (9400, 9500, 9300, 9400), FLAT]])
    r = one(P, 0, exl)
    assert r['reason'] == 'stop_close' and r['exit_t'] == 2         # also on the entry row
    P = make_panel([[FLAT, (9900, 9950, 9300, 9320), FLAT, FLAT, FLAT, FLAT, FLAT]])
    assert one(P, 0, exl)['reason'] == 'time'


def test_close_stop_tolerance():
    # "a close of 930 is at a 7% stop from 1,000": 1000 * (1 - 0.07) = 929.9999999999999 in binary
    assert 1000 * (1 - 0.07) < 930
    flat = (1000, 1010, 990, 1000)                                  # KOSPI tick 5 from 1,000, 1 below
    P = make_panel([[flat, (1000, 1010, 925, 930), (940, 950, 930, 940), flat]])
    r = one(P, 0, EX(stop=0.07, max_days=5))
    assert r['filled'] and r['entry_px'] == pytest.approx(1001, rel=1e-12)
    assert r['reason'] == 'stop_close' and r['exit_t'] == 2
    assert r['exit_px'] == pytest.approx(940 * 0.999, rel=1e-12)
    # one tick above the stop level: no stop
    P = make_panel([[flat, (1000, 1010, 925, 931), (940, 950, 930, 940), flat, flat, flat, flat]])
    r = one(P, 0, EX(stop=0.07, max_days=5))
    assert r['reason'] == 'time' and r['exit_t'] == 5


# ======================================================================================
# time exit
# ======================================================================================
def test_time_exit_by_moc_and_by_moo():
    P = make_panel([[FLAT, FLAT, (10000, 10100, 9950, 10050), (10100, 10150, 10050, 10100), FLAT]])
    r = one(P, 0, EX(max_days=2, time_exit='moc'))                  # k = 1 is row 2
    assert r['reason'] == 'time' and r['exit_t'] == 2 and r['days'] == 2
    assert r['exit_px'] == pytest.approx(10050 * 0.999, rel=1e-12)
    r = one(P, 0, EX(max_days=2, time_exit='moo'))                  # the next open
    assert r['reason'] == 'time' and r['exit_t'] == 3 and r['days'] == 3
    assert r['exit_px'] == pytest.approx(10100 * 0.999, rel=1e-12)
    r = one(P, 0, EX(max_days=1, time_exit='moc'))                  # in and out on the entry row
    assert r['exit_t'] == 1 and r['days'] == 1 and r['exit_px'] == pytest.approx(10000 * 0.999, rel=1e-12)
    r = one(P, 0, EX(max_days=1, time_exit='moo'))
    assert r['exit_t'] == 2 and r['days'] == 2 and r['exit_px'] == pytest.approx(10000 * 0.999, rel=1e-12)
    # a waiting time sell goes at the open whatever that open is (no target, no gap rule)
    P = make_panel([[FLAT, FLAT, FLAT, (10500, 10600, 10400, 10500), FLAT]])
    r = one(P, 0, EX(max_days=2, time_exit='moo'))
    assert r['reason'] == 'time' and r['exit_px'] == pytest.approx(10500 * 0.999, rel=1e-12)
    # the target is checked before the time exit on the same row
    P = make_panel([[FLAT, FLAT, (10000, 10350, 9950, 10000), FLAT]])
    assert one(P, 0, EX(max_days=2))['reason'] == 'target'


# ======================================================================================
# halted rows
# ======================================================================================
def test_halted_row_starts_a_post_halt_sell():
    P = make_panel([[FLAT, FLAT, HALT, HALT, (10200, 10250, 10100, 10200), FLAT]])
    r = one(P, 0, EX(max_days=10))
    assert r['reason'] == 'post_halt' and r['exit_t'] == 4 and r['days'] == 4
    assert r['exit_px'] == pytest.approx(10200 * 0.999, rel=1e-12) and not r['reopen_exit']
    # also when the halted row is the row of the time limit: the reason is post_halt, not time
    r = one(P, 0, EX(max_days=2))
    assert r['reason'] == 'post_halt' and r['exit_t'] == 4
    # the open after the halt is above the target: still the waiting sale, at the open
    P = make_panel([[FLAT, FLAT, HALT, (10500, 10600, 10400, 10500), FLAT]])
    r = one(P, 0, EX(max_days=10))
    assert r['reason'] == 'post_halt' and r['exit_px'] == pytest.approx(10500 * 0.999, rel=1e-12)
    # a waiting sell keeps its first reason through a halt
    P = make_panel([[FLAT, (10000, 10100, 9400, 9450), HALT, HALT, (9600, 9700, 9500, 9600), FLAT]])
    r = one(P, 0, EX(stop=0.05, max_days=9))
    assert r['reason'] == 'stop_close' and r['exit_t'] == 4
    r = one(P, 0, EX(max_days=1, time_exit='moo'))
    assert r['reason'] == 'time' and r['exit_t'] == 4
    # a row without the code inside its life counts as a row without trading
    P = make_panel([[FLAT, FLAT, GONE, (10200, 10250, 10100, 10200), FLAT]])
    r = one(P, 0, EX(max_days=10))
    assert r['reason'] == 'post_halt' and r['exit_t'] == 3


# ======================================================================================
# lower-limit lock
# ======================================================================================
LOCK1 = (7000, 7000, 7000, 7000)        # ref 10,000 -> lower 7,000: every print at the limit
LOCK2 = (4900, 4900, 4900, 4900)        # ref 7,000 (tick 10): w = 2,100 -> lower 4,900
AFTER = (5000, 5100, 4950, 5050)


def test_lower_limit_lock_blocks_the_sale():
    P = make_panel([[FLAT, FLAT, LOCK1, LOCK2, AFTER, FLAT]])
    # time limit on a locked row: no closing sale, the time sell waits; locked again; sold at the open
    r = one(P, 0, EX(max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 4 and r['days'] == 4
    assert r['exit_px'] == pytest.approx(5000 * 0.999, rel=1e-12)
    # a stop at the close does start waiting on a locked row
    r = one(P, 0, EX(stop=0.05, max_days=9))
    assert r['reason'] == 'stop_close' and r['exit_t'] == 4
    assert r['exit_px'] == pytest.approx(5000 * 0.999, rel=1e-12)
    # no stop, long horizon: the locked rows are simply held
    r = one(P, 0, EX(max_days=4))
    assert r['reason'] == 'time' and r['exit_t'] == 4 and r['exit_px'] == pytest.approx(5050 * 0.999, rel=1e-12)


def test_no_target_and_no_gap_on_a_locked_row():
    # (artificial) the reference of row 2 is reset to 20,000 without a step, and every print is at its
    # lower limit 14,000, far above the target of 10,300: "If locked: skip steps 5 and 6"
    lock = dict(o=14000, h=14000, l=14000, c=14000, ref=20000, step=1.0)
    P = make_panel([[FLAT, FLAT, lock, (14000, 14100, 13900, 14000), FLAT]])
    assert R.lower_limit(20000, 1, False, 0.30) == 14000
    r = one(P, 0, EX(max_days=5))
    assert r['reason'] == 'target_gap' and r['exit_t'] == 3          # the next, free row
    assert r['exit_px'] == pytest.approx(14000 * 0.999, rel=1e-12)
    # one tick above the limit the row is not locked and the gap rule sells at its open
    free = dict(o=14050, h=14050, l=14050, c=14050, ref=20000, step=1.0)
    P = make_panel([[FLAT, FLAT, free, (14000, 14100, 13900, 14000), FLAT]])
    r = one(P, 0, EX(max_days=5))
    assert r['reason'] == 'target_gap' and r['exit_t'] == 2


def test_closing_sale_needs_not_locked():
    # (artificial, close above the high) high = low = lower limit 7,000 but a close of 7,100: the row is
    # `locked` by its high and low, so step 7 has no closing sale although C > lower
    odd = dict(o=7000, h=7000, l=7000, c=7100)
    P = make_panel([[FLAT, FLAT, odd, (7200, 7300, 7150, 7250), FLAT]])
    r = one(P, 0, EX(max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 3 and r['exit_px'] == pytest.approx(7200 * 0.999, rel=1e-12)


def test_close_on_the_lower_limit_without_a_lock():
    # high above the limit, close on it: not locked, but no closing sale -> the next open
    P = make_panel([[FLAT, FLAT, (7500, 7600, 7000, 7000), (7100, 7200, 7050, 7150), FLAT]])
    r = one(P, 0, EX(max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 3 and r['exit_px'] == pytest.approx(7100 * 0.999, rel=1e-12)
    # close one tick above the limit: the closing sale works
    P = make_panel([[FLAT, FLAT, (7500, 7600, 7000, 7010), (7100, 7200, 7050, 7150), FLAT]])
    r = one(P, 0, EX(max_days=2))
    assert r['exit_t'] == 2 and r['exit_px'] == pytest.approx(7010 * 0.999, rel=1e-12)
    # a row that trades BELOW the limit is liquidation trading: not locked, and the closing sale works
    P = make_panel([[FLAT, FLAT, (6000, 6000, 6000, 6000), (6100, 6200, 6050, 6150), FLAT]])
    r = one(P, 0, EX(max_days=2))
    assert r['exit_t'] == 2 and r['exit_px'] == pytest.approx(6000 * 0.999, rel=1e-12)
    P = make_panel([[FLAT, FLAT, (7500, 7600, 6900, 7000), (7100, 7200, 7050, 7150), FLAT]])
    r = one(P, 0, EX(max_days=2))                                   # close on the limit, low below it
    assert r['exit_t'] == 2 and r['exit_px'] == pytest.approx(7000 * 0.999, rel=1e-12)


def test_waiting_sell_on_locked_rows():
    # the stop sell of row 1 meets a locked open on row 2 and 3, and a free open on row 4
    P = make_panel([[FLAT, (10000, 10100, 9400, 9450),
                     dict(o=6620, h=6620, l=6620, c=6620),          # ref 9,450: w 2,830 -> lower 6,620
                     dict(o=4640, h=4640, l=4640, c=4640),          # ref 6,620: w 1,980 -> lower 4,640
                     (4700, 4800, 4650, 4700), FLAT]])
    assert R.lower_limit(9450, 1, False, 0.30) == 6620 and R.lower_limit(6620, 1, False, 0.30) == 4640
    r = one(P, 0, EX(stop=0.05, max_days=9))
    assert r['reason'] == 'stop_close' and r['exit_t'] == 4 and r['days'] == 4
    assert r['exit_px'] == pytest.approx(4700 * 0.999, rel=1e-12)
    # a one-price row ABOVE the lower limit is not a lock: sold at its open
    P = make_panel([[FLAT, (10000, 10100, 9400, 9450), dict(o=6630, h=6630, l=6630, c=6630), FLAT]])
    r = one(P, 0, EX(stop=0.05, max_days=9))
    assert r['exit_t'] == 2 and r['exit_px'] == pytest.approx(6630 * 0.999, rel=1e-12)


def test_15_percent_era_lock_and_moc_limit():
    d15 = ['2015-06-08', '2015-06-09', '2015-06-10', '2015-06-11', '2015-06-12']
    d30 = ['2015-06-15', '2015-06-16', '2015-06-17', '2015-06-18', '2015-06-19']
    rows = [FLAT, FLAT, (8500, 8500, 8500, 8500), (8600, 8700, 8550, 8600), (8600, 8700, 8550, 8600)]
    # before 2015-06-15 the lower limit of ref 10,000 is 8,500: the row is locked
    r = one(make_panel([rows], dates=d15), 0, EX(max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 3 and r['exit_px'] == pytest.approx(8600 * 0.999, rel=1e-12)
    # from 2015-06-15 the limit is 7,000: an ordinary one-price row, sold at its close
    r = one(make_panel([rows], dates=d30), 0, EX(max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(8500 * 0.999, rel=1e-12)
    # moc entry: a close of 11,500 is the upper limit before, not after
    rows = [FLAT, (11000, 11500, 11000, 11500), (11500, 11600, 11400, 11500), FLAT, FLAT]
    assert unfilled(one(make_panel([rows], dates=d15), 1, EX(entry='moc', max_days=2)))
    assert one(make_panel([rows], dates=d30), 1, EX(entry='moc', max_days=2))['filled']


def test_lower_limit_of_the_specifications_example_locks_at_920():
    # ref 1,310 on KOSDAQ: w = 390, lower = 920 (not 917).  A one-price row at 920 is a lock.
    flat = (1310, 1320, 1300, 1310)
    P = make_panel([[flat, flat, (920, 920, 920, 920), (930, 940, 925, 930), (930, 940, 925, 930)]],
                   start='2015-09-01', market=2)
    r = one(P, 0, EX(max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 3               # no closing sale on the locked row
    assert r['exit_px'] == pytest.approx(930 * 0.999, rel=1e-12)
    # a one-price row at 925 is above the limit: the closing sale works
    P = make_panel([[flat, flat, (925, 925, 925, 925), (930, 940, 925, 930), (930, 940, 925, 930)]],
                   start='2015-09-01', market=2)
    r = one(P, 0, EX(max_days=2))
    assert r['exit_t'] == 2 and r['exit_px'] == pytest.approx(925 * 0.999, rel=1e-12)


# ======================================================================================
# a sell that waits for many rows
# ======================================================================================
def test_a_sell_waits_as_many_rows_as_it_takes():
    # max_days 2; halted from row 2 for 12 rows: far more than max_days + 3 rows
    rows = [FLAT, FLAT] + [HALT] * 12 + [(9000, 9100, 8900, 9000), FLAT]
    r = one(make_panel([rows]), 0, EX(max_days=2))
    assert r['reason'] == 'post_halt' and r['exit_t'] == 14 and r['days'] == 14
    assert r['exit_px'] == pytest.approx(9000 * 0.999, rel=1e-12)
    # a time sell that waits behind seven lower-limit locks (each row locked at its own limit)
    locks, ref = [], 10000.0
    for _ in range(7):
        low = R.lower_limit(ref, 1, False, 0.30)
        locks.append(dict(o=low, h=low, l=low, c=low))
        ref = low
    # widths by hand: 3,000 / 2,100 / 1,470 / 1,025 (1,029 cut to tick 5) / 720 (721.5) / 505 (505.5) /
    # 350 (354 cut to tick 5; with the tick of the limit's own band it would be 354 -> 826)
    assert [x['c'] for x in locks] == [7000, 4900, 3430, 2405, 1685, 1180, 830]
    rows = [FLAT, FLAT] + locks + [(840, 850, 830, 840), (840, 850, 830, 840)]
    r = one(make_panel([rows]), 0, EX(max_days=1, time_exit='moo'))
    assert r['reason'] == 'time' and r['exit_t'] == 9 and r['days'] == 9
    assert r['exit_px'] == pytest.approx(840 * 0.999, rel=1e-12)


# ======================================================================================
# reopen row
# ======================================================================================
def test_waiting_sell_on_a_reopen_row_takes_the_haircut():
    # halted on rows 2-3, reopened on row 4 by auction with half the shares: ref = open = 21,000,
    # step 2.1 kept, reopen true.  adjf of rows 0-3 = 2.1.
    reo = dict(o=21000, h=21500, l=20800, c=21200, ref=21000, stocks=5e5)
    P = make_panel([[FLAT, FLAT, HALT, HALT, reo, (21200, 21300, 21000, 21200)]])
    assert P['reopen'][4, 0] and P['step'][4, 0] == 2.1
    assert P['adjf'][:, 0].tolist() == [2.1, 2.1, 2.1, 2.1, 1.0, 1.0]
    r = one(P, 0, EX(max_days=10))
    ep = 10000 * 1.001 * 2.1
    assert r['reason'] == 'post_halt' and r['exit_t'] == 4 and r['reopen_exit']
    assert r['entry_px'] == pytest.approx(ep, rel=1e-12)
    assert r['exit_px'] == pytest.approx(21000 * 0.5, rel=1e-12)    # A(O) * (1 - halt_end_haircut)
    # "which equals the last close before the halt less the haircut"
    assert r['exit_px'] == pytest.approx(P['close'][3, 0] * P['adjf'][3, 0] * 0.5, rel=1e-12)
    assert r['gross'] == pytest.approx(10500 / ep - 1, rel=1e-12)
    assert one(P, 0, EX(max_days=10), R.WORST)['exit_px'] == 0.0    # haircut 1
    # the same reopening with an unchanged share count: step 1, no flag, an ordinary sale at the open
    same = dict(o=21000, h=21500, l=20800, c=21200, ref=21000)
    P = make_panel([[FLAT, FLAT, HALT, HALT, same, (21200, 21300, 21000, 21200)]])
    assert not P['reopen'][4, 0] and P['step'][4, 0] == 1.0
    r = one(P, 0, EX(max_days=10))
    assert r['reason'] == 'post_halt' and not r['reopen_exit']
    assert r['exit_px'] == pytest.approx(21000 * 0.999, rel=1e-12)
    # a reopen row on which no sell is waiting (moc entry on that very row) has no effect
    P = make_panel([[FLAT, FLAT, HALT, HALT, reo, (21200, 21300, 21000, 21200), (21200, 21300, 21000, 21200)]])
    r = one(P, 4, EX(entry='moc', max_days=2))
    assert r['filled'] and r['reason'] == 'time' and not r['reopen_exit']


def test_reopen_row_that_is_locked_keeps_waiting():
    # (artificial) a row flagged reopen whose prints are all at the lower limit: "if locked, keep waiting"
    lock = dict(o=7000, h=7000, l=7000, c=7000, reopen=True)
    P = make_panel([[FLAT, FLAT, HALT, lock, (7100, 7200, 7000, 7100), FLAT]])
    r = one(P, 0, EX(max_days=10))
    assert r['reason'] == 'post_halt' and r['exit_t'] == 4 and not r['reopen_exit']
    assert r['exit_px'] == pytest.approx(7100 * 0.999, rel=1e-12)


# ======================================================================================
# the end of the rows (step 0)
# ======================================================================================
def test_end_of_rows_panel_ended_mid_trade():
    # the code trades to the last row of the panel and the trade is still open
    P = make_panel([[FLAT, FLAT, FLAT, (10000, 10100, 9900, 10050)]])
    r = one(P, 1, EX(max_days=10))
    assert r['reason'] == 'open_at_end' and r['entry_t'] == 2 and r['exit_t'] == 3 and r['days'] == 2
    assert r['exit_px'] == pytest.approx(10050 * 0.999, rel=1e-12)  # A(C, z) * (1 - slip)
    # entered on the last row
    r = one(P, 2, EX(max_days=10))
    assert r['reason'] == 'open_at_end' and r['entry_t'] == 3 and r['exit_t'] == 3 and r['days'] == 1
    # a sell that is still waiting when the panel ends
    r = one(P, 1, EX(max_days=2, time_exit='moo'))
    assert r['reason'] == 'open_at_end' and r['exit_px'] == pytest.approx(10050 * 0.999, rel=1e-12)
    # the haircuts do not apply here
    assert one(P, 1, EX(max_days=10), R.WORST)['exit_px'] == pytest.approx(10050 * (1 - 0.0025), rel=1e-12)


def test_end_of_rows_halted_to_the_end():
    # halted to the panel's last row: A(C, z) * (1 - halt_end_haircut), reason open_at_end
    P = make_panel([[FLAT, (10000, 10100, 9950, 10050), HALT, HALT]])
    r = one(P, 0, EX(max_days=10))
    assert r['reason'] == 'open_at_end' and r['exit_t'] == 3 and r['days'] == 3
    assert r['exit_px'] == pytest.approx(10050 * 0.5, rel=1e-12)
    assert one(P, 0, EX(max_days=10), R.WORST)['exit_px'] == 0.0
    # halted to the code's last row, which is before the panel's last row: same price, reason delisted
    P = make_panel([[FLAT, (10000, 10100, 9950, 10050), HALT, HALT, GONE, GONE]])
    r = one(P, 0, EX(max_days=10))
    assert r['reason'] == 'delisted' and r['exit_t'] == 3 and r['days'] == 3
    assert r['exit_px'] == pytest.approx(10050 * 0.5, rel=1e-12)
    assert r['gross'] == pytest.approx(5025 / 10010 - 1, rel=1e-12)


def test_end_of_rows_delisting_by_merger():
    # the code's rows end before the panel's, last row traded, no liquidation trading
    rows = [FLAT, FLAT, (10000, 10100, 9900, 9950), (9950, 10000, 9000, 9100), GONE, GONE]
    P = make_panel([rows])
    r = one(P, 1, EX(max_days=5))
    assert r['reason'] == 'delisted' and r['entry_t'] == 2 and r['exit_t'] == 3 and r['days'] == 2
    assert r['exit_px'] == pytest.approx(9100 * (1 - 0.02), rel=1e-12)       # delist_haircut
    assert r['net'] == pytest.approx(net_of(9100 * 0.98, 10010), rel=1e-12)
    assert one(P, 1, EX(max_days=5), R.WORST)['exit_px'] == 0.0
    # an ordinary exit on the last row comes first
    r = one(P, 1, EX(max_days=2))
    assert r['reason'] == 'time' and r['exit_px'] == pytest.approx(9100 * 0.999, rel=1e-12)


def test_end_of_rows_liquidation_trading():
    # a tradable row with |C / ref - 1| > 0.305 among the code's last 10 rows, rows end before the panel
    liq = dict(o=6500, h=6800, l=6000, c=6900)                      # ref 10,000: -31%
    tail = [(6900, 7000, 6800, 6900)] * 3
    P = make_panel([[FLAT, FLAT, liq] + tail + [GONE, GONE]])
    r = one(P, 0, EX(max_days=30))
    assert r['reason'] == 'delisted' and r['exit_t'] == 5 and r['days'] == 5
    assert r['exit_px'] == 0.0 and r['gross'] == -1.0 and r['net'] == -1.0
    # exactly -30.5% is not "more than pct + 0.005"; -30% is an ordinary lower-limit close
    P = make_panel([[FLAT, FLAT, dict(o=7000, h=7200, l=7000, c=7000)] + [(7000, 7100, 6900, 7000)] * 3 + [GONE]])
    r = one(P, 0, EX(max_days=30))
    assert r['reason'] == 'delisted' and r['exit_px'] == pytest.approx(7000 * 0.98, rel=1e-12)
    # a rise counts too (|.|): +31%
    P = make_panel([[FLAT, FLAT, dict(o=12000, h=13100, l=12000, c=13100, ref=10000)] + [(13100, 13200, 13000, 13100)] * 3 + [GONE]])
    assert one(P, 0, EX(max_days=30, target=0.99))['exit_px'] == 0.0
    # liquidation wins over "halted to the end"
    P = make_panel([[FLAT, FLAT, liq, HALT, HALT, GONE]])
    r = one(P, 0, EX(max_days=30))
    assert r['reason'] == 'delisted' and r['exit_t'] == 4 and r['exit_px'] == 0.0
    # the same rows up to the panel's last row: not delisted -> open_at_end, slippage only
    P = make_panel([[FLAT, FLAT, liq] + tail])
    r = one(P, 0, EX(max_days=30))
    assert r['reason'] == 'open_at_end' and r['exit_px'] == pytest.approx(6900 * 0.999, rel=1e-12)
    # the trade need not hold the liquidation row: it counts when it is one of the last 10 rows
    P = make_panel([[FLAT, liq] + [(6900, 7000, 6800, 6900)] * 9 + [GONE]])
    r = one(P, 8, EX(max_days=30))                                  # entry row 9, last row 10
    assert r['entry_t'] == 9 and r['exit_t'] == 10 and r['exit_px'] == 0.0
    # ... and does not when it is the 11th row from the end
    P = make_panel([[FLAT, liq] + [(6900, 7000, 6800, 6900)] * 10 + [GONE]])
    r = one(P, 9, EX(max_days=30))
    assert r['reason'] == 'delisted' and r['exit_px'] == pytest.approx(6900 * 0.98, rel=1e-12)
    # 15% era: the threshold is 0.155
    d15 = np.busday_offset(np.datetime64('2015-05-04'), np.arange(8), roll='forward')
    rows = [FLAT, FLAT, dict(o=9000, h=9000, l=8300, c=8400)] + [(8400, 8500, 8300, 8400)] * 3 + [GONE, GONE]
    assert one(make_panel([rows], dates=d15), 0, EX(max_days=30))['exit_px'] == 0.0
    assert one(make_panel([rows]), 0, EX(max_days=30))['exit_px'] == pytest.approx(8400 * 0.98, rel=1e-12)


def test_liquidation_threshold_at_exactly_30_5_percent_is_literal():
    # [A-08 c] the test is evaluated as written, abs(C / ref - 1) > pct + 0.005, in binary64:
    # ref 1,000 and close 695 give 0.30500000000000005 > 0.305 -> counts (exit at 0), although the
    # move is not more than 30.5% in exact arithmetic; close 1,305 gives 0.30499999999999994 -> not
    assert abs(695 / 1000 - 1.0) > 0.30 + 0.005 and not abs(1305 / 1000 - 1.0) > 0.30 + 0.005
    assert not abs(695 - 1000) > 0.305 * 1000                       # the algebraically equal test
    flat = (1000, 1010, 990, 1000)
    down = dict(o=700, h=720, l=690, c=695)                         # ref 1,000
    P = make_panel([[flat, flat, down] + [(695, 700, 690, 695)] * 3 + [GONE]])
    r = one(P, 0, EX(max_days=30))
    assert r['reason'] == 'delisted' and r['exit_px'] == 0.0
    up = dict(o=1200, h=1305, l=1200, c=1305)
    P = make_panel([[flat, flat, up] + [(1305, 1310, 1300, 1305)] * 3 + [GONE]])
    r = one(P, 0, EX(target=0.99, max_days=30))
    assert r['reason'] == 'delisted' and r['exit_px'] == pytest.approx(1305 * 0.98, rel=1e-12)


def test_exact_touch_across_an_adjustment_step_is_literal():
    # [A-10] fill 10,000 -> target 10,300, LV 10,350 (strict).  A 5:1 split on row 2 (step 0.2) and a
    # high of 2,070 = 10,350 / 5 on that row: an exact touch of the level.
    split = dict(o=2000, h=2070, l=1990, c=2000, ref=2000)
    q = (2000, 2010, 1990, 2000)
    # no later adjustment: adjf[2] = 1, adjf[1] = 0.2; 2,070 * 1 >= 10,350 * 0.2 holds -> target on row 2
    P = make_panel([[FLAT, FLAT, split, q, q, q]])
    assert P['adjf'][:, 0].tolist() == [0.2, 0.2, 1.0, 1.0, 1.0, 1.0]
    r = one(P, 0, EX(max_days=3))
    assert r['reason'] == 'target' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(10300 * 0.2, rel=1e-12)
    # the same rows followed by one more 5:1 split on row 4: adjf[2] = 0.2 and adjf[1] = 0.2 * 0.2 =
    # 0.04000000000000001, so A(H, 2) = 414.0 < LV = 414.00000000000006: as written, no target
    split2 = dict(o=400, h=402, l=398, c=400, ref=400)
    P = make_panel([[FLAT, FLAT, split, q, split2, (400, 402, 398, 400)]])
    assert P['adjf'][1, 0] == 0.04000000000000001 and P['adjf'][2, 0] == 0.2
    assert 2070 * 0.2 == 414.0 and 10350 * 0.04000000000000001 == 414.00000000000006
    r = one(P, 0, EX(max_days=3))
    assert r['reason'] == 'time' and r['exit_t'] == 3
    assert r['exit_px'] == pytest.approx(2000 * 0.2 * 0.999, rel=1e-12)


def test_end_of_rows_last_10_rows_reading_switch():
    # [A-07] rows 0-11 and 18-20 exist, the liquidation-size move is on row 10: it is one of the
    # code's last 10 rows WITH `present` (5-11, 18-20) but not one of the panel rows 11-20
    liq = dict(o=6500, h=6800, l=6000, c=6900)
    q = (6900, 7000, 6800, 6900)
    rows = [FLAT] * 10 + [liq, q] + [GONE] * 6 + [q, q, q] + [GONE, GONE]
    P = make_panel([rows])
    r = one(P, 18, EX(max_days=30))
    assert r['entry_t'] == 19 and r['exit_t'] == 20 and r['reason'] == 'delisted' and r['exit_px'] == 0.0
    old = R.READING['last10']
    try:
        R.READING['last10'] = 'panel'
        assert one(P, 18, EX(max_days=30))['exit_px'] == pytest.approx(6900 * 0.98, rel=1e-12)
    finally:
        R.READING['last10'] = old


# ======================================================================================
# split inside a trade
# ======================================================================================
def test_split_inside_a_trade():
    # 2:1 split on row 2 (ref 5,000 against a close of 10,000: step 0.5); adjf 0.5 before it
    split = dict(o=5000, h=5200, l=4980, c=5100, ref=5000)
    P = make_panel([[FLAT, (10000, 10100, 9950, 10000), split, (5100, 5150, 5050, 5100), FLAT]])
    assert P['step'][2, 0] == 0.5 and P['adjf'][:, 0].tolist() == [0.5, 0.5, 1.0, 1.0, 1.0]
    r = one(P, 0, EX(max_days=5))
    ep = 10000 * 1.001 * 0.5
    assert r['entry_px'] == pytest.approx(ep, rel=1e-12)
    # TG = 10,300 * 0.5 = 5,150; LV = 10,350 * 0.5 = 5,175; the high 5,200 of the split row passes it
    assert r['reason'] == 'target' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(5150, rel=1e-12)
    assert r['gross'] == pytest.approx(5150 / ep - 1, rel=1e-12)
    # a 5% stop is not set off by the split itself (ST = 9,500 * 0.5 = 4,750 < 5,100)
    r = one(P, 0, EX(target=0.10, stop=0.05, max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 2 and r['exit_px'] == pytest.approx(5100 * 0.999, rel=1e-12)
    # the lock test of a row uses the row's own unadjusted prices and reference
    lock = dict(o=3500, h=3500, l=3500, c=3500, ref=5000)           # ref 5,000: w 1,500 -> lower 3,500
    P = make_panel([[FLAT, (10000, 10100, 9950, 10000), lock, (3600, 3700, 3550, 3600), FLAT]])
    r = one(P, 0, EX(max_days=2))
    assert r['reason'] == 'time' and r['exit_t'] == 3 and r['exit_px'] == pytest.approx(3600 * 0.999, rel=1e-12)
    # a gap over the target is seen in adjusted prices: open 5,200 * 1 >= 5,175
    gap = dict(o=5200, h=5300, l=5100, c=5200, ref=5000)
    P = make_panel([[FLAT, (10000, 10100, 9950, 10000), gap, FLAT]])
    r = one(P, 0, EX(max_days=5))
    assert r['reason'] == 'target_gap' and r['exit_px'] == pytest.approx(5200 * 0.999, rel=1e-12)


# ======================================================================================
# sell tax by exit date
# ======================================================================================
def test_sell_tax_schedule_in_net():
    def run(dates, cost):
        P = make_panel([[FLAT, FLAT, FLAT]], dates=dates)
        return one(P, 0, EX(max_days=2), cost)                      # exit on the third date
    ep, xp = 10010.0, 9990.0
    for last, rate in [('2019-05-29', .0030), ('2019-05-30', .0025), ('2020-12-30', .0025),
                       ('2021-01-04', .0023), ('2022-12-29', .0023), ('2023-01-02', .0020)]:
        dates = np.busday_offset(np.datetime64(last), [-2, -1, 0])
        r = run(dates, R.BASE)
        assert r['net'] == pytest.approx(net_of(xp, ep, rate), rel=1e-12), last
    # the rate of the EXIT date: bought 2019-05-28, sold 2019-05-30
    r = run(['2019-05-27', '2019-05-28', '2019-05-30'], R.BASE)
    assert r['net'] == pytest.approx(net_of(xp, ep, .0025), rel=1e-12)
    # tax_floor: 0.18% (2024) and 0.15% (2025) are lifted to 0.20%
    for last in ('2024-06-03', '2025-06-02', '2026-06-01'):
        dates = np.busday_offset(np.datetime64(last), [-2, -1, 0])
        assert run(dates, R.BASE)['net'] == pytest.approx(net_of(xp, ep, .0020), rel=1e-12)
    nofloor = dict(R.BASE, tax_floor=0.0)
    for last, rate in [('2024-06-03', .0018), ('2025-06-02', .0015), ('2026-06-01', .0020)]:
        dates = np.busday_offset(np.datetime64(last), [-2, -1, 0])
        assert run(dates, nofloor)['net'] == pytest.approx(net_of(xp, ep, rate), rel=1e-12)
    # schedule off: tax_floor alone
    off = dict(R.BASE, tax_schedule=False)
    dates = np.busday_offset(np.datetime64('2016-06-01'), [-2, -1, 0])
    assert run(dates, off)['net'] == pytest.approx(net_of(xp, ep, .0020), rel=1e-12)
    assert run(dates, R.BASE)['net'] == pytest.approx(net_of(xp, ep, .0030), rel=1e-12)


# ======================================================================================
# tick tables inside simulate
# ======================================================================================
def test_tick_table_of_the_entry_row():
    flat = (15000, 15100, 14900, 15000)
    for start, lim, tgt in (('2022-06-01', 14650, 15500), ('2023-06-01', 14680, 15470)):
        # loo off -2.1%: 15,000 * 0.979 = 14,685 -> 14,650 (tick 50) or 14,680 (tick 10 from 2023)
        P = make_panel([[flat, (lim, 15100, 14600, 15000), flat]], start=start)
        ex = EX(entry='loo', off=-0.021, target=0.031, max_days=5)
        r = one(P, 0, ex, R.TOUCH)
        assert r['filled'] and r['entry_px'] == pytest.approx(lim, rel=1e-12), start
        P = make_panel([[flat, (lim + 10, 15100, 14600, 15000), flat]], start=start)
        assert unfilled(one(P, 0, ex, R.TOUCH))
        # moo fill at 15,000, target 3.1%: 15,465 -> 15,500 (tick 50) or 15,470 (tick 10)
        P = make_panel([[flat, flat, (15000, tgt, 14900, 15000), flat]], start=start)
        r = one(P, 0, EX(target=0.031, max_days=5), R.TOUCH)
        assert r['reason'] == 'target' and r['exit_px'] == pytest.approx(tgt, rel=1e-12)
        P = make_panel([[flat, flat, (15000, tgt - 10, 14900, 15000), flat]], start=start)
        assert one(P, 0, EX(target=0.031, max_days=3), R.TOUCH)['reason'] == 'time'
    # the table changes between the signal row and the entry row: the entry row's table is used
    P = make_panel([[flat, (14680, 15100, 14600, 15000), flat]], dates=['2023-01-24', '2023-01-25', '2023-01-26'])
    assert one(P, 0, EX(entry='loo', off=-0.021, max_days=5), R.TOUCH)['filled']
    # strict touch: thr = lim - tick(lim); KOSDAQ 60,000 has tick 100, KOSPI 100 as well below 100,000
    big = (60000, 60500, 59500, 60000)
    P = make_panel([[big, (65900, 66000, 65000, 65500), big]], market=2)   # lim 66,000, thr 65,900
    assert one(P, 0, EX(max_days=5))['filled']
    P = make_panel([[big, (66000, 66000, 65000, 65500), big]], market=2)
    assert unfilled(one(P, 0, EX(max_days=5)))


def test_kospi_and_kosdaq_ticks_differ_above_100000():
    # fill 120,000, target 3.3% = 123,960 -> KOSPI (tick 500) 124,000; KOSDAQ (tick 100) 124,000
    # target 3.1% = 123,720 -> KOSPI 124,000; KOSDAQ 123,800
    flat = (120000, 121000, 119000, 120000)
    for mk, tg in ((1, 124000), (2, 123800)):
        P = make_panel([[flat, flat, (120000, tg, 119000, 120000), flat]], market=mk)
        r = one(P, 0, EX(target=0.031, max_days=5), R.TOUCH)
        assert r['reason'] == 'target' and r['exit_px'] == pytest.approx(tg, rel=1e-12), mk
    P = make_panel([[flat, flat, (120000, 123800, 119000, 120000), flat]], market=1)
    assert one(P, 0, EX(target=0.031, max_days=3), R.TOUCH)['reason'] == 'time'


# ======================================================================================
# several signals, order of the output
# ======================================================================================
def test_several_signals_keep_their_order():
    P = make_panel([[FLAT, (10000, 10350, 9900, 10200), FLAT, FLAT],
                    [FLAT, HALT, FLAT, FLAT]])
    r = R.simulate(P, [0, 0, 1, 2, 0], [1, 0, 0, 1, 0], EX(max_days=1), R.BASE)
    assert r['filled'].tolist() == [False, True, True, True, True]
    assert r['reason'].tolist() == ['none', 'target', 'time', 'time', 'target']
    assert r['entry_t'].tolist() == [-1, 1, 2, 3, 1]
    assert r['days'].tolist() == [0, 1, 1, 1, 1]
    assert r['day1_target'].tolist() == [False, True, False, False, True]
    assert r['ti'].tolist() == [0, 0, 1, 2, 0] and r['ni'].tolist() == [1, 0, 0, 1, 0]
    assert R.explain(P, 0, 0, EX(max_days=1), R.BASE)[-1].startswith('row 1: target hit')


# ======================================================================================
# ADV20 and sigma20
# ======================================================================================
def test_adv20_definition():
    rng = np.random.default_rng(5)
    T, N = 60, 6
    amount = (rng.integers(1, 10**9, size=(T, N)) * rng.integers(1, 10**4, size=(T, N))).astype(np.float32)
    tradable = rng.random((T, N)) < np.array([1.0, 0.9, 0.75, 0.6, 0.3, 0.0])
    amount[~tradable] = 0
    adv = R.adv20(dict(amount=amount, tradable=tradable))
    assert adv.dtype == np.float32 and adv.shape == (T, N)
    for t in range(T):
        for n in range(N):
            rows = [d for d in range(max(0, t - 19), t + 1) if tradable[d, n]]
            if len(rows) < 15:
                assert np.isnan(adv[t, n])
            else:
                assert adv[t, n] == np.median(amount[rows, n])       # numpy's float32 median
    assert np.isnan(adv[13, 0]) and not np.isnan(adv[14, 0])         # 15 tradable rows from row 14 on
    assert np.isnan(adv[:, 5]).all()


def test_adv20_reading_switches():
    T = 30
    amount = np.arange(1, T + 1, dtype=np.float32).reshape(T, 1) * np.float32(1e6)
    P = dict(amount=amount, tradable=np.ones((T, 1), bool))
    adv = R.adv20(P)
    assert np.isnan(adv[:14, 0]).all() and adv[14, 0] == 8e6          # rows 0..14: median 8e6
    assert adv[19, 0] == 10.5e6 and adv[29, 0] == 20.5e6              # rows 0..19 and 10..29
    old = dict(R.READING)
    try:
        R.READING['adv20_start'] = 'full_window'                      # [A-21]
        adv = R.adv20(P)
        assert np.isnan(adv[:19, 0]).all() and adv[19, 0] == 10.5e6
        R.READING['cap_arith'] = 'float32'                            # [A-22]
        x = np.float32(123456792.0)
        assert R._times(0.002, x) == float(np.float32(0.002) * x)
        R.READING['cap_arith'] = 'float64'
        assert R._times(0.002, x) == 0.002 * 123456792.0
    finally:
        R.READING.update(old)


def test_sigma20_and_impact_input():
    rng = np.random.default_rng(6)
    T, N = 40, 3
    close = rng.integers(900, 1100, size=(T, N)).astype(float)
    ref = rng.integers(900, 1100, size=(T, N)).astype(float)
    tradable = rng.random((T, N)) < np.array([1.0, 0.8, 0.2])
    amount = rng.integers(10**6, 10**9, size=(T, N)).astype(np.float32)
    P = dict(close=close, ref=ref, tradable=tradable, amount=amount)
    sg = R.sigma20(P)
    for t in range(T):
        for n in range(N):
            rows = [d for d in range(max(0, t - 19), t + 1) if tradable[d, n]]
            if len(rows) < 15:
                assert np.isnan(sg[t, n])
            else:
                assert sg[t, n] == pytest.approx(np.std(close[rows, n] / ref[rows, n] - 1, ddof=1), rel=1e-10)
    adv = R.adv20(P)
    imp = R.impact_input(P, [30, 30, 5], [0, 2, 0], 1e7)
    assert imp[0] == pytest.approx(sg[30, 0] * math.sqrt(1e7 / float(adv[30, 0])), rel=1e-12)
    assert np.isnan(imp[1]) and np.isnan(imp[2])


# ======================================================================================
# portfolio
# ======================================================================================
def flat_panel(T=8, N=4, px=10000.0, amount=1e12):
    P = make_panel([[(px, px, px, px)] * T for _ in range(N)])
    P['amount'][:] = amount
    return P


def trades_of(rows, entry='moo', off=None):
    """rows: (t, n, filled, exit_t, entry_px, net)"""
    a = list(zip(*rows))
    tr = dict(ti=np.array(a[0]), ni=np.array(a[1]), filled=np.array(a[2], bool),
              exit_t=np.array(a[3]), entry_px=np.array(a[4], float), net=np.array(a[5], float),
              entry=entry)
    if off is not None:
        tr['off'] = np.broadcast_to(np.asarray(off, float), (len(rows),)).copy()
    return tr


def ADV(T=8, N=4, value=1e15):
    return np.full((T, N), value, np.float32)


def pf(P, tr, score, slots, **kw):
    kw.setdefault('adv20', ADV(*P['close'].shape))
    kw.setdefault('initial', 1e8)
    kw.setdefault('start_t', 0)
    kw.setdefault('end_t', P['close'].shape[0] - 1)
    return R.portfolio(P, tr, score, slots, **kw)


HOLD = lambda t, n: (t, n, True, 6, 10000., 0.0)      # bought on its order day, sold on row 6, flat


def test_portfolio_score_order_ties_nan_and_slots():
    P = flat_panel()
    tr = trades_of([HOLD(0, 0), HOLD(0, 1), HOLD(0, 2), HOLD(0, 3)])
    # scores 1, 3, 3, NaN with 2 slots: signals 1 and 2 (tie: lower index first), NaN never
    r = pf(P, tr, [1., 3., 3., np.nan], 2)
    assert r['taken'].tolist() == [False, True, True, False]
    # moo blocks 1.10 per won: 5e7 (free 1e8 - 5.5e7 = 4.5e7), then 4.5e7 / 1.1
    assert r['notional'] == pytest.approx([0, 5e7, 4.5e7 / 1.1, 0], rel=1e-12)
    # all tied, 3 slots, weight 0.2: the three lowest indices
    r = pf(P, tr, [2., 2., 2., 2.], 3, weight=0.2)
    assert r['taken'].tolist() == [True, True, True, False]
    assert r['notional'] == pytest.approx([2e7, 2e7, 2e7, 0], rel=1e-12)
    # the tie rule is about the signal index, not the code: reversed codes
    tr2 = trades_of([HOLD(0, 3), HOLD(0, 2), HOLD(0, 1), HOLD(0, 0)])
    r = pf(P, tr2, [2., 2., 2., 2.], 1, weight=0.2)
    assert r['taken'].tolist() == [True, False, False, False]
    # only NaN scores: nothing is ordered, equity stays at the initial cash
    r = pf(P, tr, [np.nan] * 4, 2)
    assert not r['taken'].any() and r['equity'].tolist() == [1e8] * 8
    # a NaN does not use a slot: the next best is ordered
    r = pf(P, tr, [np.nan, 1., np.nan, 2.], 2, weight=0.2)
    assert r['taken'].tolist() == [False, True, False, True]


def test_portfolio_cash_reservation_factors():
    P = flat_panel()
    rows = [HOLD(0, 0), HOLD(0, 1)]
    # weight 0.5, 2 slots: first order 5e7; the second gets what is left after the blocked cash
    r = pf(P, trades_of(rows, 'moo'), [2., 1.], 2)
    assert r['notional'] == pytest.approx([5e7, (1e8 - 5e7 * 1.10) / 1.10], rel=1e-12)
    r = pf(P, trades_of(rows, 'moc'), [2., 1.], 2)                  # 1.05 for moc
    assert r['notional'] == pytest.approx([5e7, (1e8 - 5e7 * 1.05) / 1.05], rel=1e-12)
    r = pf(P, trades_of(rows, 'limit', off=-0.02), [2., 1.], 2)     # 1 + max(off, 0) = 1
    assert r['notional'] == pytest.approx([5e7, 5e7], rel=1e-12)
    r = pf(P, trades_of(rows, 'loo', off=0.05), [2., 1.], 2)        # 1.05
    assert r['notional'] == pytest.approx([5e7, (1e8 - 5e7 * 1.05) / 1.05], rel=1e-12)
    r = pf(P, trades_of(rows, 'loo', off=-0.01), [2., 1.], 2)       # 1
    assert r['notional'] == pytest.approx([5e7, 5e7], rel=1e-12)
    r = pf(P, trades_of(rows, 'loo', off=[0.10, 0.0]), [2., 1.], 2)  # per signal: 1.10 then 1.00
    assert r['notional'] == pytest.approx([5e7, 4.5e7], rel=1e-12)
    # only the position leaves the cash, not the blocked amount: equity is unchanged on flat prices
    r = pf(P, trades_of(rows, 'moo'), [2., 1.], 2)
    assert r['equity'].tolist() == pytest.approx([1e8] * 8, rel=1e-12)
    assert r['cash'][1] == pytest.approx(1e8 - 5e7 - 4.5e7 / 1.1, rel=1e-12)
    assert r['invested'][1] == pytest.approx(5e7 + 4.5e7 / 1.1, rel=1e-12)
    assert np.allclose(r['invested'], r['equity'] - r['cash'], rtol=0, atol=1e-6)


def test_portfolio_two_percent_rule():
    P = flat_panel()
    rows = [HOLD(0, 0), HOLD(0, 1), HOLD(0, 2)]
    # moo, weight 0.445: two orders block 2 * 4.895e7, 2.1e6 is left (>= 2% of 1e8): a third, small order
    r = pf(P, trades_of(rows), [3., 2., 1.], 3, weight=0.445)
    assert r['notional'] == pytest.approx([4.45e7, 4.45e7, (1e8 - 2 * 4.45e7 * 1.1) / 1.1], rel=1e-9)
    assert r['taken'].tolist() == [True, True, True]
    # weight 0.446: 1.88e6 is left (< 2e6): the walk stops
    r = pf(P, trades_of(rows), [3., 2., 1.], 3, weight=0.446)
    assert r['taken'].tolist() == [True, True, False]


def test_portfolio_order_cap_against_adv20():
    P = flat_panel()
    rows = [HOLD(0, 0), HOLD(0, 1), HOLD(0, 2), HOLD(0, 3)]
    adv = ADV()
    adv[0, 0] = 1e9          # the signal row: cap 0.002 * 1e9 = 2e6
    adv[1, 0] = 5e9          # the order day's value is not used
    adv[0, 1] = np.nan       # undefined counts as 0: skipped
    adv[0, 2] = 0.0          # size 0: skipped
    r = pf(P, trades_of(rows), [4., 3., 2., 1.], 4, adv20=adv)
    assert r['notional'] == pytest.approx([2e6, 0, 0, 2.5e7], rel=1e-9)
    assert r['taken'].tolist() == [True, False, False, True]
    assert r['ordered'].tolist() == [True, False, False, True]
    # a skipped candidate does not count as an order: with max_new 2 the fourth is still ordered
    r = pf(P, trades_of(rows), [4., 3., 2., 1.], 4, adv20=adv, max_new=2)
    assert r['taken'].tolist() == [True, False, False, True]
    r = pf(P, trades_of(rows), [4., 3., 2., 1.], 4, adv20=adv, cap_frac=0.01)
    assert r['notional'][0] == pytest.approx(1e7, rel=1e-9)
    # moc: the signal row is the order day
    r = pf(P, trades_of(rows, 'moc'), [4., 3., 2., 1.], 4, adv20=adv)
    assert r['notional'][0] == pytest.approx(2e6, rel=1e-9)
    with pytest.raises(ValueError):
        R.portfolio(P, trades_of(rows), [4., 3., 2., 1.], 4, initial=1e8, start_t=0, end_t=7)   # ADV20 is required


def test_portfolio_fill_cap_against_the_days_traded_value():
    P = flat_panel()
    P['amount'][1, 0] = 5e7          # order day of code 0: 2% of 5e7 = 1e6
    P['amount'][1, 1] = 0.0          # nothing traded: the position is skipped
    P['amount'][0, 2] = 5e7          # the signal row's value is not used
    rows = [HOLD(0, 0), HOLD(0, 1), HOLD(0, 2)]
    r = pf(P, trades_of(rows), [3., 2., 1.], 3, weight=0.2)
    assert r['notional'] == pytest.approx([1e6, 0, 2e7], rel=1e-9)
    assert r['taken'].tolist() == [True, False, True]
    assert r['ordered'].tolist() == [True, True, True]
    assert r['cash'][1] == pytest.approx(1e8 - 1e6 - 2e7, rel=1e-12)
    # the order of code 0 still blocked its full size: with weight 0.4 the third order is squeezed
    r = pf(P, trades_of(rows), [3., 2., 1.], 3, weight=0.4)
    assert r['notional'] == pytest.approx([1e6, 0, (1e8 - 2 * 4e7 * 1.1) / 1.1], rel=1e-9)
    # the capped fill leaves cash for the NEXT day
    rows = [HOLD(0, 0), HOLD(1, 2)]
    r = pf(P, trades_of(rows), [1., 1.], 2, weight=1.0)
    assert r['notional'] == pytest.approx([1e6, (1e8 - 1e6) / 1.1], rel=1e-9)
    r = pf(P, trades_of(rows), [1., 1.], 2, weight=1.0, fill_cap=0.1)
    assert r['notional'][0] == pytest.approx(5e6, rel=1e-9)
    # moc: the traded value of the signal row itself
    rows = [HOLD(1, 0)]
    r = pf(P, trades_of(rows, 'moc'), [1.], 1)
    assert r['notional'][0] == pytest.approx(1e6, rel=1e-9)


def test_portfolio_unfilled_order_blocks_for_one_day_only():
    P = flat_panel()
    tr = trades_of([(0, 0, False, -1, np.nan, np.nan),    # best score, never fills
                    HOLD(0, 1), HOLD(1, 2)])
    r = pf(P, tr, [9., 1., 1.], 1)
    assert r['ordered'].tolist() == [True, False, True]   # the slot was taken on day 1 only
    assert r['taken'].tolist() == [False, False, True]
    assert r['notional'] == pytest.approx([0, 0, 1e8 / 1.1], rel=1e-12)
    assert r['equity'][1] == 1e8 and r['cash'][1] == 1e8  # it cost nothing
    # two slots, weight 1: the unfilled order blocked all the cash of that day
    r = pf(P, tr, [9., 1., 1.], 2, weight=1.0)
    assert r['ordered'].tolist() == [True, False, True]


def test_portfolio_proceeds_are_usable_from_the_next_day():
    P = flat_panel()
    tr = trades_of([(0, 0, True, 2, 10000., 0.10),        # bought row 1, sold row 2 at +10%
                    HOLD(1, 1),                           # order day 2
                    HOLD(2, 2)], 'limit', off=-0.01)      # order day 3
    r = pf(P, tr, [1., 1., 1.], 2, weight=1.0)
    # day 1: all the cash (res 1).  day 2: free cash 0 < 2% of equity -> no order although a slot is
    # free and the sale of that day brings 1.1e8.  day 3: 1.1e8 of cash, equity 1.1e8.
    assert r['taken'].tolist() == [True, False, True]
    assert r['notional'] == pytest.approx([1e8, 0, 1.1e8], rel=1e-12)
    assert r['equity'][:4].tolist() == pytest.approx([1e8, 1e8, 1.1e8, 1.1e8], rel=1e-12)
    assert r['cash'][:4].tolist() == pytest.approx([1e8, 0, 1.1e8, 0], abs=1e-6)


def test_portfolio_sold_position_keeps_slot_and_code_for_the_day():
    P = flat_panel()
    tr = trades_of([(0, 0, True, 2, 10000., 0.0),         # sold on row 2
                    HOLD(1, 1),                           # order day 2, other code
                    HOLD(2, 2)])                          # order day 3
    r = pf(P, tr, [1., 1., 1.], 1, weight=0.3)
    assert r['taken'].tolist() == [True, False, True]     # the slot is free from day 3 on
    tr = trades_of([(0, 0, True, 2, 10000., 0.0),
                    HOLD(1, 0),                           # order day 2, the code that is sold that day
                    HOLD(1, 1),
                    HOLD(2, 0)])                          # order day 3: the code is free again
    r = pf(P, tr, [1., 5., 1., 1.], 3, weight=0.2)
    assert r['taken'].tolist() == [True, False, True, True]
    # two signals of one code on one day: the second is skipped even when the first does not fill
    tr = trades_of([(0, 0, False, -1, np.nan, np.nan), HOLD(0, 0), HOLD(0, 1)])
    r = pf(P, tr, [3., 2., 1.], 3, weight=0.2)
    assert r['ordered'].tolist() == [True, False, True] and r['taken'].tolist() == [False, False, True]


def test_portfolio_same_day_round_trip_mark_to_market_and_end():
    P = flat_panel()
    P['close'][2, 1] = 12000.
    P['close'][3, 1] = 0.0                                # no price that day
    P['adjf'][2, 1] = 0.5
    tr = trades_of([(0, 0, True, 1, 10000., -0.02),       # in and out on row 1
                    (0, 1, True, 9, 5000., 0.0)],         # exit row after end_t: never paid
                   'limit', off=0.0)
    r = pf(P, tr, [2., 1.], 2)
    eq = r['equity']
    assert eq[0] == 1e8
    # row 1: the round trip pays 5e7 * 0.98; the other position is worth 5e7 * 10,000 / 5,000
    assert eq[1] == pytest.approx(5e7 * 0.98 + 5e7 * 2, rel=1e-12)
    assert eq[2] == pytest.approx(5e7 * 0.98 + 5e7 * 12000 * 0.5 / 5000, rel=1e-12)
    assert eq[3] == pytest.approx(5e7 * 0.98 + 5e7, rel=1e-12)          # close 0: the notional itself
    assert eq[7] == pytest.approx(5e7 * 0.98 + 5e7 * 2, rel=1e-12)      # still marked to market
    assert r['cash'][7] == pytest.approx(5e7 * 0.98, rel=1e-12)
    assert r['invested'][7] == pytest.approx(1e8, rel=1e-12)
    # invested = value of the open positions after the close [A-20]; n_open = how many
    assert r['invested'][:4].tolist() == pytest.approx([0, 1e8, 6e7, 5e7], rel=1e-12)
    assert r['n_open'].tolist() == [0, 1, 1, 1, 1, 1, 1, 1]


def test_portfolio_window_gate_max_new_and_excluded_codes():
    P = flat_panel()
    tr = trades_of([HOLD(0, 0), HOLD(0, 1), HOLD(2, 2), HOLD(2, 3)])
    sc = [2., 1., 2., 1.]
    r = pf(P, tr, sc, 4, start_t=2, end_t=5)
    eq = r['equity']
    assert np.isnan(eq[:2]).all() and np.isnan(eq[6:]).all() and not np.isnan(eq[2:6]).any()
    assert r['taken'].tolist() == [False, False, True, True]      # order day 1 is before start_t
    assert np.isnan(r['invested'][:2]).all() and np.isnan(r['cash'][6:]).all()
    r = pf(P, tr, sc, 4, max_new=1)
    assert r['taken'].tolist() == [True, False, True, False]
    r = pf(P, tr, sc, 4, max_new=0)
    assert not r['taken'].any()
    gate = np.ones(8, bool)
    gate[1] = False                                               # the gate of the ORDER day
    r = pf(P, tr, sc, 4, gate=gate)
    assert r['taken'].tolist() == [False, False, True, True]
    gate = np.ones(8, bool)
    gate[0] = gate[2] = False                                     # signal rows: no effect for moo
    r = pf(P, tr, sc, 4, gate=gate)
    assert r['taken'].tolist() == [True, True, True, True]
    r = pf(P, trades_of([HOLD(0, 0), HOLD(0, 1), HOLD(2, 2), HOLD(2, 3)], 'moc'), sc, 4, gate=gate)
    assert not r['taken'].any()                                   # moc: order day = signal row
    r = pf(P, tr, sc, 4, skip_codes=[0, 3])
    assert r['taken'].tolist() == [False, True, True, False]
    r = pf(P, tr, sc, 4, skip_codes=[str(P['codes'][1])])
    assert r['taken'].tolist() == [True, False, True, True]
    mask = np.array([False, False, True, False])
    assert pf(P, tr, sc, 4, skip_codes=mask)['taken'].tolist() == [True, True, False, True]


def test_portfolio_sizes_follow_the_previous_equity():
    P = flat_panel()
    P['close'][1:, 0] = 12000.                            # code 0 gains 20% on its entry day
    tr = trades_of([(0, 0, True, 9, 10000., 0.0), HOLD(1, 1), HOLD(2, 2)], 'limit', off=0.0)
    r = pf(P, tr, [1., 1., 1.], 4, weight=0.25)
    # day 1: 0.25 * 1e8.  equity(1) = 7.5e7 + 2.5e7 * 1.2 = 1.05e8 -> day 2 order 0.25 * 1.05e8
    assert r['notional'] == pytest.approx([2.5e7, 2.625e7, 2.625e7], rel=1e-12)
    assert r['equity'][1] == pytest.approx(1.05e8, rel=1e-12)
    # the default weight is 1 / slots
    assert pf(P, tr, [1., 1., 1.], 5)['notional'][0] == pytest.approx(2e7, rel=1e-12)


def test_simulate_into_portfolio():
    up = [FLAT, (10000, 10350, 9900, 10200), FLAT, FLAT, FLAT]
    dn = [FLAT, (10000, 10100, 9900, 9900), (9900, 9950, 9800, 9800), FLAT, FLAT]
    P = make_panel([up, dn])
    P['amount'][:] = 1e12
    tr = R.simulate(P, [0, 0], [0, 1], EX(max_days=2), R.BASE)
    assert tr['reason'].tolist() == ['target', 'time'] and tr['entry'].tolist() == ['moo', 'moo']
    r = R.portfolio(P, tr, [1., 2.], 2, adv20=ADV(5, 2), initial=1e8, start_t=0, end_t=4)
    ep = 10010.0
    n0, n1 = net_of(10300, ep), net_of(9800 * 0.999, ep)
    q1 = 5e7                                              # code 1 has the better score
    q0 = (1e8 - 5.5e7) / 1.1
    assert r['notional'] == pytest.approx([q0, q1], rel=1e-12)
    assert r['equity'][1] == pytest.approx(1e8 - q0 - q1 + q0 * (1 + n0) + q1 * 9900 / ep, rel=1e-12)
    assert r['equity'][2] == pytest.approx(1e8 + q0 * n0 + q1 * n1, rel=1e-12)
    assert r['equity'][4] == r['equity'][2]


# ======================================================================================
# random panels: the properties of checks.py must hold whatever the rows are
# ======================================================================================
def random_panel(rng, T=70, N=5, start='2016-03-02', market=1):
    """Rows with halts, reopenings, splits, lower-limit locks, liquidation sessions and codes
    that leave the panel.  Prices are on the tick grid and inside the day's limits (except in a
    liquidation session)."""
    dates = np.busday_offset(np.datetime64(start), np.arange(T), roll='forward')
    new = [R.is_new_table(d) for d in dates]
    pct = [R.limit_pct(d) for d in dates]
    codes = []
    for n in range(N):
        mk = market if market in (1, 2) else int(rng.integers(1, 3))
        px = float(rng.choice([400, 990, 1010, 3000, 4990, 9900, 10100, 30000, 49900, 99000, 150000]))
        stocks, rows, gone, halt_left, was_halted, liq_left = 1e6, [], False, 0, False, 0
        for d in range(T):
            snap_dn = lambda p: max(R.floor_tick(p, mk, new[d]), 1.0)
            snap_up = lambda p: max(R.ceil_tick(p, mk, new[d]), 1.0)
            if gone:
                rows.append(GONE)
                continue
            u = rng.random()
            if d > 8 and liq_left == 0 and u < 0.006:            # the code leaves without warning
                gone = True
                rows.append(GONE)
                continue
            if halt_left > 0 or (d > 2 and u < 0.03):
                halt_left = halt_left - 1 if halt_left > 0 else int(rng.integers(0, 5))
                if rng.random() < 0.05:                          # halted to the end
                    rows.extend([HALT] * 1)
                    was_halted = True
                    if rng.random() < 0.5:
                        gone = True
                    continue
                rows.append(HALT)
                was_halted = True
                continue
            ref = px
            row = {}
            v = rng.random()
            if was_halted and v < 0.35:                          # reopened by auction, new share count
                stocks = stocks * float(rng.choice([0.5, 2.0, 0.2]))
                ref = snap_dn(px * float(rng.choice([0.6, 1.4, 2.0])))
                row['stocks'] = stocks
                row['reopen_open'] = True
            elif v < 0.03:                                       # split or consolidation (ex-date)
                ref = snap_dn(px * float(rng.choice([0.5, 0.2, 2.0, 0.9])))
            low, up = (R.lower_limit(ref, mk, new[d], pct[d]), R.upper_limit(ref, mk, new[d], pct[d]))
            w = rng.random()
            if liq_left > 0 or (d > 10 and w < 0.004):           # liquidation session: no limits
                liq_left = liq_left - 1 if liq_left > 0 else 6
                c = snap_dn(ref * float(rng.choice([0.1, 0.4, 0.65, 0.9, 1.5])))
                o = snap_dn(ref * float(rng.choice([0.2, 0.5, 0.8])))
                h, l = max(o, c), min(o, c)
                if liq_left == 0:
                    gone = True
            elif w < 0.04 and not row.get('reopen_open'):        # locked at the lower limit
                o = h = l = c = low
            else:
                move = float(rng.choice([0.0, 0.01, 0.03, 0.06, 0.12, 0.30])) * float(rng.choice([-1, 1]))
                o = ref if row.get('reopen_open') else min(max(snap_dn(ref * (1 + move * rng.random())), low), up)
                c = min(max(snap_dn(ref * (1 + move)), low), up)
                h = min(snap_up(max(o, c) * (1 + 0.04 * rng.random())), up)
                l = max(snap_dn(min(o, c) * (1 - 0.04 * rng.random())), low)
                h, l = max(h, o, c), min(l, o, c)
            row.pop('reopen_open', None)
            row.update(o=o, h=h, l=l, c=c, ref=ref, market=mk, amount=float(rng.integers(1, 500)) * 1e7)
            rows.append(row)
            px, was_halted = c, False
        codes.append(rows)
    return make_panel(codes, dates=dates, market=market if market in (1, 2) else 1)


@pytest.mark.parametrize('seed', range(12))
def test_random_panels_keep_the_properties(seed):
    from dtlab.verify.checks import check_trades, check_portfolio
    rng = np.random.default_rng(1000 + seed)
    start = ['2015-04-01', '2016-03-02', '2022-11-21', '2023-06-01'][seed % 4]   # 15% era, tick change
    P = random_panel(rng, start=start, market=[1, 2, 0][seed % 3])
    T, N = P['close'].shape
    ti, ni = [a.ravel() for a in np.meshgrid(np.arange(T), np.arange(N), indexing='ij')]
    impact = rng.choice([0.0, 0.002, 0.03, np.nan], size=len(ti))
    adv = R.adv20(P)
    configs = [
        (EX('moo', target=0.05, stop=0.05, max_days=5), R.BASE),
        (EX('moo', target=0.03, stop=0.10, max_days=2, time_exit='moo'), R.E0),
        (EX('moo', target=0.99, max_days=25), R.WORST),
        (EX('limit', off=-0.03, target=0.04, stop=0.06, max_days=3, time_exit='moo'), R.C2),
        (EX('limit', off=0.0, target=0.02, max_days=1), R.TOUCH),
        (EX('loo', off=-0.01, target=0.06, stop=0.08, max_days=8), R.BASE),
        (EX('loo', off=0.10, target=0.04, max_days=4, time_exit='moo'), R.C0),
        (EX('moc', target=0.03, max_days=1, time_exit='moo'), R.BASE),
        (EX('moc', target=0.08, stop=0.04, max_days=12), R.TOUCH),
    ]
    seen = set()
    for ex, cost in configs:
        r = R.simulate(P, ti, ni, ex, cost, impact=impact)
        check_trades(P, r, ex, cost, impact)
        seen.update(r['reason'].tolist())
        score = rng.random(len(ti))
        score[rng.random(len(ti)) < 0.1] = np.nan
        for slots, max_new in ((3, None), (5, 1)):
            pr = R.portfolio(P, r, score, slots, max_new=max_new, cap_frac=0.5, fill_cap=0.5, adv20=adv,
                             initial=1e8, start_t=3, end_t=T - 2)
            check_portfolio(P, r, pr, score, slots, 3, T - 2, adv, cap_frac=0.5, fill_cap=0.5, max_new=max_new)
    assert {'none', 'target', 'time'} <= seen


def test_random_panels_reach_every_reason():
    seen, reopen_exits = set(), 0
    for seed in range(12):
        rng = np.random.default_rng(1000 + seed)
        P = random_panel(rng, start='2016-03-02', market=1)
        T, N = P['close'].shape
        ti, ni = [a.ravel() for a in np.meshgrid(np.arange(T), np.arange(N), indexing='ij')]
        r = R.simulate(P, ti, ni, EX('moo', target=0.05, stop=0.05, max_days=6), R.BASE)
        seen.update(r['reason'].tolist())
        reopen_exits += int(r['reopen_exit'].sum())
    assert seen == {'none', 'target', 'target_gap', 'time', 'stop_close', 'post_halt', 'delisted', 'open_at_end'}
    assert reopen_exits > 0
