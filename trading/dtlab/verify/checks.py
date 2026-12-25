"""Properties that every result of ref_sim must have by SPEC.md (version 2).

They are consequences of the rules, written without looking at how ref_sim walks the rows:
used by smoke_real.py (train panel) and by the random-panel test in test_ref.py.
Each violation is an AssertionError.
"""
import math

import numpy as np

from dtlab.verify import ref_sim as R

REL = 1e-9
SALE_REASONS = ('target', 'target_gap', 'time', 'stop_close', 'post_halt')
END_REASONS = ('delisted', 'open_at_end')


def close_to(a, b):
    return abs(a - b) <= REL * max(1.0, abs(a), abs(b))


def check_trades(P, r, ex, cost, impact=None):
    """r: result of R.simulate(P, r['ti'], r['ni'], ex, cost, impact=impact).  Returns counters."""
    T = len(P['dates'])
    dates = np.asarray(P['dates'])
    new = (dates >= R.NEW_TICK_FROM).tolist()
    pct = [R.limit_pct(d) for d in dates]
    moc = ex['entry'] == 'moc'
    strict = cost['strict_touch']
    S = len(r['ti'])
    if impact is None:
        impact = np.zeros(S)
    stats = dict(filled=0, limit_fill_above_high=0, reopen_exit=0, entry_day_exit=0,
                 waited_rows_max=0)
    last_row = {}
    for i in range(S):
        t, n = int(r['ti'][i]), int(r['ni'][i])
        if not r['filled'][i]:
            assert r['entry_t'][i] == -1 and r['exit_t'][i] == -1 and r['days'][i] == 0
            assert r['reason'][i] == 'none'
            assert all(math.isnan(r[k][i]) for k in ('entry_px', 'exit_px', 'gross', 'net'))
            assert not r['day1_target'][i] and not r['reopen_exit'][i]
            continue
        stats['filled'] += 1
        e, x = int(r['entry_t'][i]), int(r['exit_t'][i])
        why = str(r['reason'][i])
        ep, xp = float(r['entry_px'][i]), float(r['exit_px'][i])
        imp = 0.02 if math.isnan(impact[i]) else float(impact[i])
        slip = min(cost['s0'] + cost['impact_mult'] * imp, 0.02)
        col = lambda f, d: float(P[f][d, n])
        A = lambda f, d: float(P[f][d, n]) * float(P['adjf'][d, n])
        limits = lambda d: (R.lower_limit(col('ref', d), int(P['market'][d, n]), new[d], pct[d]),
                            R.upper_limit(col('ref', d), int(P['market'][d, n]), new[d], pct[d]))

        # ---- entry
        assert e == (t if moc else t + 1) and 0 <= e < T
        assert bool(P['tradable'][e, n])
        ep_raw = ep / col('adjf', e)
        if moc:
            assert close_to(ep_raw, col('close', e) * (1 + slip))
            assert col('close', e) < limits(e)[1]
        else:
            assert col('step', e) == 1.0 and not bool(P['reopen'][e, n]) and col('close', t) > 0
            # the fill is inside the day's range: never below the low, and never above the high
            # plus slippage (a resting limit on a band edge is the one exception, counted)
            assert ep_raw >= col('low', e) * (1 - REL)
            if ep_raw > col('high', e) * (1 + slip) * (1 + REL):
                stats['limit_fill_above_high'] += 1
                assert ex['entry'] == 'limit' and strict
            if ex['entry'] in ('moo', 'loo'):                        # opening auction only
                assert ep_raw <= col('open', e) * (1 + slip) * (1 + REL)
                assert ep_raw >= col('open', e) * (1 - REL)

        # ---- bookkeeping
        assert r['days'][i] == x - e + 1 and x >= e
        assert close_to(r['gross'][i], xp / ep - 1)
        assert r['net'][i] <= r['gross'][i]
        assert r['net'][i] < r['gross'][i] or xp == 0.0
        assert bool(r['day1_target'][i]) == (why == 'target' and x == e)
        stats['entry_day_exit'] += x == e
        tax = max(R.tax_rate(dates[x]), cost['tax_floor']) if cost['tax_schedule'] else cost['tax_floor']
        assert close_to(r['net'][i], xp * (1 - cost['commission'] - tax) / (ep * (1 + cost['commission'])) - 1)

        # ---- exit
        if n not in last_row:
            last_row[n] = int(np.flatnonzero(np.asarray(P['present'][:, n]))[-1])
        z = last_row[n]
        assert why in SALE_REASONS + END_REASONS
        if why in END_REASONS:
            assert x == z and (why == 'open_at_end') == (z == T - 1)
            if not bool(P['tradable'][z, n]):
                allowed = [A('close', z) * (1 - cost['halt_end_haircut'])]
            elif z == T - 1:
                allowed = [A('close', z) * (1 - slip)]
            else:
                allowed = [A('close', z) * (1 - cost['delist_haircut'])]
            if z < T - 1:
                allowed.append(0.0)                                  # liquidation trading
            assert any(close_to(xp, v) for v in allowed)
            assert not r['reopen_exit'][i]
            continue
        assert x <= z and bool(P['tradable'][x, n])                  # never sold on a halted row
        low = limits(x)[0]
        locked = col('high', x) <= low and col('low', x) >= low
        assert not locked                                            # never sold into a lower-limit lock
        assert xp <= A('high', x) * (1 + REL)                        # never sold above the day's high
        k = x - e
        halted_inside = [d for d in range(e + 1, x) if not bool(P['tradable'][d, n])]
        if r['reopen_exit'][i]:
            stats['reopen_exit'] += 1
            assert bool(P['reopen'][x, n]) and why in ('time', 'stop_close', 'post_halt')
            assert close_to(xp, A('open', x) * (1 - cost['halt_end_haircut']))
            continue
        same_grid = (col('adjf', e) == col('adjf', x) and new[e] == new[x]
                     and int(P['market'][e, n]) == int(P['market'][x, n]))
        if why == 'target':
            assert not (moc and k == 0)
            assert k <= ex['max_days'] - 1 and not halted_inside     # otherwise a sell was waiting
            assert xp <= A('high', x) * (1 + REL)                    # target exits never above the high
            if strict:                                               # the high went THROUGH the target
                assert xp < A('high', x)
            if same_grid:
                assert xp >= A('low', x) * (1 - REL)
            if k == 0 and (cost['entry_day_target'] == 'close'):
                assert xp <= A('close', x) * (1 + REL)
        elif why == 'target_gap':
            assert 1 <= k <= ex['max_days'] - 1 and not halted_inside
            assert xp <= A('open', x) * (1 + REL) and xp >= A('open', x) * (1 - slip) * (1 - REL)
        elif why == 'time':
            assert k >= ex['max_days'] - 1
            at_close = close_to(xp, A('close', x) * (1 - slip))
            at_open = close_to(xp, A('open', x) * (1 - slip))
            if k == ex['max_days'] - 1:                              # the closing sale of step 7
                assert at_close and ex['time_exit'] == 'moc' and not (moc and k == 0)
                assert col('close', x) > low or col('low', x) < low
                assert not halted_inside                             # else a sell was waiting
            else:                                                    # waited for an open
                assert at_open
                stats['waited_rows_max'] = max(stats['waited_rows_max'], k - (ex['max_days'] - 1))
        else:                                                        # stop_close, post_halt: an open
            assert k >= 1 and close_to(xp, A('open', x) * (1 - slip))
            if why == 'post_halt':
                assert halted_inside
            else:
                # some earlier close was at the stop: ST = fill * (1 - stop) * adjf[e] and
                # fill <= EPraw, so that close is at most EP * (1 - stop)
                assert ex['stop'] is not None
                assert any(bool(P['tradable'][d, n]) and d - e < ex['max_days'] - 1
                           and A('close', d) <= ep * (1 - ex['stop']) * (1 + 1e-9) for d in range(e, x))
    return stats


def check_portfolio(P, tr, r, score, slots, start_t, end_t, adv, cap_frac=0.002, fill_cap=0.02,
                    max_new=None):
    """r: result of R.portfolio on the trades tr."""
    T = len(P['dates'])
    eq, cash = r['equity'], r['cash']
    assert np.isnan(eq[:start_t]).all() and np.isnan(eq[end_t + 1:]).all()
    assert np.isfinite(eq[start_t:end_t + 1]).all()
    assert (cash[start_t:end_t + 1] >= -1e-6).all()                  # the cash never goes negative
    assert np.allclose(r['invested'][start_t:end_t + 1], (eq - cash)[start_t:end_t + 1], rtol=0, atol=1e-3)
    tk = r['taken']
    order_day = np.where(np.asarray(tr['entry']) == 'moc', tr['ti'], tr['ti'] + 1)
    assert not (tk & ~tr['filled']).any() and not (tk & np.isnan(score)).any()
    assert not (r['ordered'] & np.isnan(score)).any() and not (tk & ~r['ordered']).any()
    assert ((order_day[r['ordered']] >= start_t) & (order_day[r['ordered']] <= end_t)).all()
    assert (r['notional'][tk] > 0).all() and (r['notional'][~tk] == 0).all()
    # positions held after each close never exceed the slots; orders per day never exceed max_new;
    # a code is never bought on a day on which it is still held (or sold)
    held = np.zeros(T + 1, dtype=np.int64)
    by_code = {}
    for s in np.flatnonzero(tk).tolist():
        a, b = int(tr['entry_t'][s]), int(tr['exit_t'][s])           # held after the closes a .. b-1
        held[a:min(b, T)] += 1
        by_code.setdefault(int(tr['ni'][s]), []).append((a, b))
        t, n = int(tr['ti'][s]), int(tr['ni'][s])
        assert r['notional'][s] <= cap_frac * float(adv[t, n]) * (1 + 1e-6)
        assert r['notional'][s] <= fill_cap * float(P['amount'][a, n]) * (1 + 1e-6)
    assert held.max() <= slots
    assert np.array_equal(r['n_open'][start_t:end_t + 1], held[start_t:end_t + 1])
    for spans in by_code.values():
        spans.sort()
        assert all(spans[j + 1][0] > spans[j][1] for j in range(len(spans) - 1))
    per_day = np.bincount(order_day[r['ordered']], minlength=T + 1)
    assert per_day.max() <= slots
    if max_new is not None:
        assert per_day.max() <= max_new
    return dict(taken=int(tk.sum()), ordered=int(r['ordered'].sum()), max_held=int(held.max()),
                max_orders_per_day=int(per_day.max()))
