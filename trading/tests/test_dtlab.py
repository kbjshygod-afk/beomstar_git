"""dtlab: the fill model of SPEC.md on hand-made bars, the portfolio accounting and the panel build."""
import numpy as np
import pandas as pd
import pytest

from dtlab import feat, krx, lab, panel, port, sim
from dtlab.sim import Costs, Exec

# no costs, touch fills: the arithmetic of the rules alone
FREE = Costs(commission=0, tax_floor=0, tax_schedule=False, s0=0, impact_mult=0, strict_touch=False,
             halt_end_haircut=0, delist_haircut=0)
STRICT = Costs(commission=0, tax_floor=0, tax_schedule=False, s0=0, impact_mult=0, halt_end_haircut=0, delist_haircut=0)
D0 = np.datetime64("2020-01-02")


def mk(bars, market=1, start=D0, step=None):
    """bars: list of codes, each a list of (o, h, l, c) rows; (0, 0, 0, c) = halted; None = no row."""
    T, N = len(bars[0]), len(bars)
    P = {k: np.zeros((T, N)) for k in ("open", "high", "low", "close", "volume", "amount", "ref", "marcap", "stocks")}
    P["present"] = np.zeros((T, N), bool)
    for n, rows in enumerate(bars):
        prev = None
        for t, r in enumerate(rows):
            if r is None:
                continue
            o, h, l, c = r
            P["open"][t, n], P["high"][t, n], P["low"][t, n], P["close"][t, n] = o, h, l, c
            P["present"][t, n] = True
            P["volume"][t, n] = 1000 if o > 0 else 0
            P["amount"][t, n] = 1e10 if o > 0 else 0
            P["ref"][t, n] = prev if prev else (o if o > 0 else c)
            prev = c
    P["step"] = np.ones((T, N))
    if step:
        for (t, n), s in step.items():
            P["step"][t, n] = s
            P["ref"][t, n] = P["close"][t - 1, n] * s
    rev = np.cumprod(P["step"][::-1], axis=0)[::-1]
    P["adjf"] = np.ones((T, N))
    P["adjf"][:-1] = rev[1:]
    P["tradable"] = P["present"] & (P["open"] > 0) & (P["volume"] > 0)
    P["market"] = np.where(P["present"], market, 0).astype(np.int8)
    P["common"] = P["present"].copy()
    P["reopen"] = np.zeros((T, N), bool)
    P["marcap"][:] = 1e12
    P["listed_n"] = np.cumsum(P["present"], axis=0).astype(np.int32)
    P["seas_n"] = np.cumsum(P["common"] & P["tradable"], axis=0).astype(np.int32)
    P["dates"] = (start + np.arange(T)).astype("datetime64[D]")
    P["codes"] = np.array([f"{i:06d}" for i in range(N)])
    P["names"] = P["codes"].copy()
    return P


def one(P, ex, cs=FREE, t=0, n=0, **kw):
    r = sim.simulate(P, [t], [n], ex, cs, **kw)
    return {k: (v[0] if isinstance(v, np.ndarray) else v) for k, v in r.items()}


def why(r):
    return sim.REASONS[r["reason"]]


FLAT = (10000, 10000, 10000, 10000)


def test_tick_tables_and_limits():
    new, old = True, False
    assert krx.tick_size(1999, 1, new) == 1 and krx.tick_size(2000, 1, new) == 5
    assert krx.tick_size(19990, 2, new) == 10 and krx.tick_size(20000, 2, new) == 50
    assert krx.tick_size(60000, 2, old) == 100 and krx.tick_size(60000, 1, old) == 100
    assert krx.tick_size(120000, 2, old) == 100 and krx.tick_size(120000, 1, old) == 500
    assert krx.floor_tick(10449, 1, new) == 10440 and krx.ceil_tick(10441, 1, new) == 10450
    assert krx.ceil_tick(10400, 1, new) == 10400
    assert krx.ceil_tick(30 * 1.1, 1, old) == 33                                      # 33.000000000000004 stays 33
    up, lo = krx.limit_prices(np.array([[4990.0]]), np.array([[1]]), np.array(["2016-01-04"], "datetime64[D]"))
    assert up[0, 0] == 6480 and lo[0, 0] == 3495
    up, lo = krx.limit_prices(np.array([[10000.0]]), np.array([[1]]), np.array(["2015-06-12"], "datetime64[D]"))
    assert up[0, 0] == 11500 and lo[0, 0] == 8500


def test_lower_limit_uses_the_width_cut_to_the_reference_tick():
    d = np.array(["2015-12-21"], "datetime64[D]")
    up, lo = krx.limit_prices(np.array([[1310.0]]), np.array([[2]]), d)                # width 393 -> 390; 1310 - 390
    assert up[0, 0] == 1700 and lo[0, 0] == 920
    up, lo = krx.limit_prices(np.array([[10000.0]]), np.array([[1]]), d)
    assert up[0, 0] == 13000 and lo[0, 0] == 7000
    # locked all day at 920 (the exchange's limit; ceil_tick(1310 * 0.7) would be 917 and miss the lock)
    P = mk([[(1310,) * 4, (1310, 1320, 1300, 1310), (920, 920, 920, 920), (880, 900, 870, 890)]], market=2,
           start=np.datetime64("2015-12-17"))
    r = one(P, Exec("moo", target=0.04, max_days=2))
    assert r["exit_t"] == 3 and r["exit_px"] == pytest.approx(880.0) and why(r) == "time"


def test_moo_entry_target_same_day_touch_and_trade_through():
    P = mk([[FLAT, (10000, 10400, 9900, 10100), (10100, 10100, 10100, 10100)]])
    r = one(P, Exec("moo", target=0.04, max_days=2))
    assert r["filled"] and r["entry_t"] == 1 and r["exit_t"] == 1 and why(r) == "target" and r["day1_target"]
    assert r["gross"] == pytest.approx(0.04) and r["days"] == 1
    r = one(P, Exec("moo", target=0.04, max_days=2), STRICT)
    assert why(r) == "time" and r["gross"] == pytest.approx(0.01)                     # 10,400 touched, 10,450 never traded
    P = mk([[FLAT, (10000, 10450, 9900, 10100), (10100, 10100, 10100, 10100)]])
    r = one(P, Exec("moo", target=0.04, max_days=2), STRICT)
    assert why(r) == "target" and r["exit_px"] == pytest.approx(10400)                # traded through: sold AT the target
    e0 = Costs(commission=0, tax_floor=0, tax_schedule=False, s0=0, impact_mult=0, entry_day_target="close")
    assert why(one(P, Exec("moo", target=0.04, max_days=2), e0)) == "time"            # E0: the close did not reach it


def test_costs_slippage_cap_and_tax_schedule():
    P = mk([[FLAT, (10000, 10450, 9900, 10100), (10100, 10100, 10100, 10100)]])
    cs = Costs(commission=0.001, tax_floor=0.002, tax_schedule=False, s0=0.01, impact_mult=1.0)
    r = one(P, Exec("moo", target=0.04, max_days=2), cs, impact=[0.005])
    # buy slips 1.5% above the open; the target is anchored to the open; a limit sell pays no slippage
    assert r["entry_px"] == pytest.approx(10150) and r["net"] == pytest.approx(10400 * (1 - 0.003) / (10150 * 1.001) - 1)
    r = one(P, Exec("moo", target=0.5, max_days=1), cs, impact=[0.005])               # time exit at the close slips too
    assert r["exit_px"] == pytest.approx(10100 * (1 - 0.015))
    r = one(P, Exec("moo", target=0.5, max_days=1), cs, impact=[0.5])                 # slippage is capped at 2% per side
    assert r["entry_px"] == pytest.approx(10200)
    d = np.array(["2019-05-29", "2019-05-30", "2021-06-01", "2023-06-01", "2024-06-01", "2025-06-01", "2026-06-01"], "datetime64[D]")
    assert sim.sell_tax(d, Costs()).tolist() == pytest.approx([0.0030, 0.0025, 0.0023, 0.0020, 0.0020, 0.0020, 0.0020])
    assert sim.sell_tax(d, Costs(tax_floor=0)).tolist() == pytest.approx([0.0030, 0.0025, 0.0023, 0.0020, 0.0018, 0.0015, 0.0020])


def test_moo_is_a_capped_limit_and_needs_a_clean_tradable_row():
    P = mk([[FLAT, (11000, 11500, 11000, 11200), FLAT]])
    assert one(P, Exec("moo", max_days=1))["filled"]                                  # +10%: at the cap (touch fills)
    assert not one(P, Exec("moo", max_days=1), STRICT)["filled"]                      # trade-through: one tick below the cap needed
    P = mk([[FLAT, (11100, 11500, 11000, 11200), FLAT]])
    assert not one(P, Exec("moo", max_days=1))["filled"]                              # opened above +10%
    P = mk([[FLAT, (5000, 5100, 4900, 5000), (5000, 5000, 5000, 5000)]], step={(1, 0): 0.5})
    assert not one(P, Exec("moo", max_days=1))["filled"]                              # ex-date
    P = mk([[FLAT, (0, 0, 0, 10000), FLAT]])
    assert not one(P, Exec("moo", max_days=1))["filled"]                              # halted


def test_loo_fills_only_on_a_gap_down_at_the_open():
    P = mk([[FLAT, (9700, 10200, 9600, 10000), FLAT]])
    r = one(P, Exec("loo", off=-0.03, target=0.04, max_days=1))
    assert r["filled"] and r["entry_px"] == pytest.approx(9700)                       # open == limit: a touch fill
    assert why(r) == "target" and r["exit_px"] == pytest.approx(10100)                # ceil_tick(9700 * 1.04 = 10,088), 50-won ticks
    assert not one(P, Exec("loo", off=-0.03, max_days=1), STRICT)["filled"]           # trade-through needs 9,690 or lower
    assert not one(P, Exec("loo", off=-0.04, max_days=1))["filled"]                   # the day's low reached 9,600, the OPEN did not
    r = one(P, Exec("loo", off=-0.02, max_days=1), Costs(commission=0, tax_floor=0, tax_schedule=False, s0=0.02, impact_mult=0))
    assert r["entry_px"] == pytest.approx(9800)                                       # slippage never lifts the fill above the limit
    r = one(P, Exec("loo", off=-0.25, max_days=1), off=[-0.02], target=[0.05])  # per-signal offset and target override
    assert r["filled"] and r["off"] == pytest.approx(-0.02)
    with pytest.raises(ValueError):
        Exec("loo", off=0.2)


def test_limit_entry_fill_price_and_entry_day_target_needs_the_close():
    bars = [[FLAT, (9900, 10200, 9600, 9700), (9700, 10100, 9700, 9800), (9800, 9800, 9800, 9800)]]
    P = mk(bars)
    r = one(P, Exec("limit", off=-0.03, target=0.04, max_days=2))
    assert r["filled"] and r["entry_px"] == pytest.approx(9700)                       # limit 9,700 reached, open above it
    assert why(r) == "target" and r["exit_t"] == 2                                    # day 1 high 10,200 >= 10,100 does NOT count
    assert r["exit_px"] == pytest.approx(10100) and not r["day1_target"]
    assert not one(P, Exec("limit", off=-0.05, max_days=2))["filled"]                 # 9,500 not reached
    assert not one(P, Exec("limit", off=-0.04, max_days=2), STRICT)["filled"]         # 9,600 only touched
    assert one(P, Exec("limit", off=-0.03, max_days=2), STRICT)["filled"]             # 9,700 traded through (low 9,600)
    P = mk([[FLAT, (9500, 9900, 9400, 9890), (9890, 9890, 9890, 9890)]])
    r = one(P, Exec("limit", off=-0.03, target=0.04, max_days=2))
    assert r["entry_px"] == pytest.approx(9500)                                       # opened below the limit: filled at the open
    assert why(r) == "target" and r["exit_t"] == 1 and r["day1_target"]               # filled at the open: the day's high counts
    with pytest.raises(ValueError):
        Exec("limit", off=0.01)


def test_moc_entry_next_day_target_gap_and_time():
    P = mk([[FLAT, (10600, 10700, 10500, 10600), (10600, 10600, 10600, 10600)]])
    r = one(P, Exec("moc", target=0.04, max_days=2))
    assert r["entry_t"] == 0 and r["exit_t"] == 1 and why(r) == "target_gap" and r["gross"] == pytest.approx(0.06)
    cs = Costs(commission=0, tax_floor=0, tax_schedule=False, s0=0.03, impact_mult=0, strict_touch=False)
    r = one(P, Exec("moc", target=0.04, max_days=2), cs)
    assert r["exit_px"] == pytest.approx(10400)                                       # gap fill = max(target, open less slippage)
    P = mk([[FLAT, (10400, 10400, 10300, 10300), (10300, 10300, 10300, 10300)]])
    assert why(one(P, Exec("moc", target=0.04, max_days=2), STRICT)) == "time"        # open exactly at the target: not through
    P = mk([[FLAT, (10100, 10300, 9900, 10200), (10200, 10200, 10200, 10200)]])
    r = one(P, Exec("moc", target=0.04, max_days=2))
    assert why(r) == "time" and r["gross"] == pytest.approx(0.02) and r["days"] == 2
    r = one(P, Exec("moc", target=0.04, max_days=1, time_exit="moo"))                 # pure overnight
    assert why(r) == "time" and r["exit_t"] == 1 and r["gross"] == pytest.approx(0.01)
    with pytest.raises(ValueError):
        Exec("moc", max_days=1, time_exit="moc")
    P = mk([[(10000, 13000, 10000, 13000), (13000, 13000, 13000, 13000)]])           # closed at the upper limit: no fill
    assert not one(P, Exec("moc", max_days=2))["filled"]


def test_close_stop_sells_at_the_next_open():
    P = mk([[FLAT, (10000, 10500, 9400, 9900), (9900, 9900, 9900, 9900), (9900, 9900, 9900, 9900)]])
    assert why(one(P, Exec("moo", target=0.04, stop=0.05, max_days=3))) == "target"   # a close-based stop does not act intraday
    P = mk([[FLAT, (10000, 10100, 9300, 9400), (9000, 9200, 8900, 9100), (9100, 9100, 9100, 9100)]])
    r = one(P, Exec("moo", target=0.04, stop=0.05, max_days=5))
    assert why(r) == "stop_close" and r["exit_t"] == 2 and r["gross"] == pytest.approx(-0.10)
    r = one(P, Exec("moo", target=0.04, stop=0.05, max_days=1))                       # on the time-limit row the time exit wins
    assert why(r) == "time" and r["exit_t"] == 1


def test_stop_level_hit_exactly_despite_binary_rounding():
    # 1000 * (1 - 0.07) is 929.9999999999999 in floating point; a close of exactly 930 is at the stop
    P = mk([[(1000,) * 4, (1000, 1010, 925, 930), (900, 910, 890, 900), (900,) * 4]])
    r = one(P, Exec("moo", target=0.04, stop=0.07, max_days=5))
    assert why(r) == "stop_close" and r["exit_t"] == 2 and r["gross"] == pytest.approx(-0.10)


def test_a_waiting_sell_has_no_row_limit_and_an_unknown_reopening_takes_the_haircut():
    cs = Costs(commission=0, tax_floor=0, tax_schedule=False, s0=0, impact_mult=0)     # default haircuts
    halt = [(0, 0, 0, 10000)] * 600
    P = mk([[FLAT, (10000, 10100, 9900, 10000)] + halt + [(3000, 3100, 2900, 3000), (6000, 6000, 6000, 6000), FLAT]])
    r = one(P, Exec("moo", target=0.04, max_days=2), cs)                               # sold at the first open after 600 halted rows
    assert why(r) == "post_halt" and r["exit_t"] == 602 and r["gross"] == pytest.approx(-0.70) and not r["reopen_exit"]
    # the same reopening after a capital reduction: the exchange's base price is the auction price itself,
    # so the holder's result cannot be read from the file -> previous close less the halt haircut
    Q = mk([[FLAT, (10000, 10100, 9900, 10000)] + halt + [(3000, 3100, 2900, 3000), FLAT]], step={(602, 0): 0.3})
    Q["reopen"][602, 0] = True
    r = one(Q, Exec("moo", target=0.04, max_days=2), cs)
    assert r["exit_t"] == 602 and r["reopen_exit"] and r["gross"] == pytest.approx(-0.5)
    r = one(Q, Exec("moo", target=0.04, max_days=2), sim.WORST)
    assert r["exit_px"] == pytest.approx(0.0)
    # locked at the lower limit for longer than the vectorised part of the loop
    lock = [(7000, 7000, 7000, 7000), (4900, 4900, 4900, 4900), (3430, 3430, 3430, 3430), (2405, 2405, 2405, 2405),
            (1685, 1685, 1685, 1685), (1180, 1180, 1180, 1180), (1000, 1100, 950, 1000)]
    P = mk([[FLAT, (10000, 10100, 9900, 10000)] + lock + [(1000,) * 4]])
    r = one(P, Exec("moo", target=0.04, max_days=1, time_exit="moo"), cs)
    assert why(r) == "time" and r["exit_t"] == 8 and r["exit_px"] == pytest.approx(1000.0)


def test_time_exit_moo_halt_and_lower_limit_lock():
    P = mk([[FLAT, (10000, 10100, 9900, 10000), (10200, 10300, 10100, 10250), (1, 1, 1, 1)]])
    r = one(P, Exec("moo", target=0.04, max_days=1, time_exit="moo"))
    assert r["exit_t"] == 2 and r["gross"] == pytest.approx(0.02)
    P = mk([[FLAT, (10000, 10100, 9900, 10000), (0, 0, 0, 10000), (0, 0, 0, 10000), (9000, 9100, 8900, 9000), FLAT]])
    r = one(P, Exec("moo", target=0.04, max_days=5))                                   # a halt while held: sold at the first open after it
    assert r["exit_t"] == 4 and r["gross"] == pytest.approx(-0.10) and why(r) == "post_halt"
    P = mk([[FLAT, (10000, 10100, 9900, 10000), (7000, 7000, 7000, 7000), (4900, 5200, 4900, 5000)]])
    r = one(P, Exec("moo", target=0.04, max_days=2))                                   # locked at the lower limit on the exit day
    assert r["exit_t"] == 3 and r["gross"] == pytest.approx(-0.51) and why(r) == "time"
    P = mk([[FLAT, (10000, 10100, 9900, 10000), (6000, 6500, 5000, 5500), (5500, 5500, 5500, 5500)]])
    r = one(P, Exec("moo", target=0.04, max_days=2))                                   # outside the limit band (liquidation trading): no lock
    assert r["exit_t"] == 2 and r["gross"] == pytest.approx(-0.45)


def test_rows_run_out_delisting_and_panel_end():
    halted_end = [[FLAT, (10000, 10100, 9900, 10000), (0, 0, 0, 10000), None, None]]
    r = one(mk(halted_end), Exec("moo", target=0.04, max_days=3))
    assert why(r) == "delisted" and r["gross"] == pytest.approx(0.0)
    cs = Costs(commission=0, tax_floor=0, tax_schedule=False, s0=0, impact_mult=0)     # default haircuts
    assert one(mk(halted_end), Exec("moo", target=0.04, max_days=3), cs)["gross"] == pytest.approx(-0.5)
    traded_end = [[FLAT, (10000, 10100, 9900, 10000), (10000, 10100, 9900, 10000), None, None]]
    r = one(mk(traded_end), Exec("moo", target=0.04, max_days=5), cs)
    assert why(r) == "delisted" and r["gross"] == pytest.approx(-0.02)                 # merger / tender: last close less 2%
    liquidation = [[FLAT, (10000, 10100, 9900, 10000), (0, 0, 0, 10000), (1000, 1200, 800, 900), None]]
    r = one(mk(liquidation), Exec("moo", target=0.04, max_days=9), cs)
    assert why(r) == "post_halt" and r["gross"] == pytest.approx(-0.9)                 # sold at the first liquidation open
    r = one(mk(liquidation), Exec("moo", target=0.5, max_days=9), cs, t=2)             # bought IN liquidation trading, then the rows end
    assert why(r) == "delisted" and r["gross"] == pytest.approx(-1.0)
    alive = [[FLAT, (10000, 10100, 9900, 10000), (10000, 10100, 9900, 10100)]]
    r = one(mk(alive), Exec("moo", target=0.04, max_days=5), cs)
    assert why(r) == "open_at_end" and r["gross"] == pytest.approx(0.01)               # the panel ended: marked at the last close
    alive_halted = [[FLAT, (10000, 10100, 9900, 10000), (0, 0, 0, 10000)]]
    r = one(mk(alive_halted), Exec("moo", target=0.04, max_days=5), cs)
    assert why(r) == "open_at_end" and r["gross"] == pytest.approx(-0.5)               # the panel ended inside a halt


def test_split_inside_a_trade():
    bars = [[FLAT, (10000, 10100, 9900, 10000), (5000, 5250, 4950, 5100), (5100, 5100, 5100, 5100)]]
    P = mk(bars, step={(2, 0): 0.5})                                                   # 2:1 split on day 2
    r = one(P, Exec("moo", target=0.04, max_days=3))
    assert why(r) == "target" and r["exit_t"] == 2 and r["gross"] == pytest.approx(0.04)


def test_portfolio_accounting_slots_cash_and_reservation():
    a = [(100, 100, 100, 100), (100, 110, 100, 110), (110, 110, 110, 110), (110, 110, 110, 110)]
    P = mk([a, a, a])
    ex = Exec("loo", off=0.0, target=0.5, max_days=1)
    tr = sim.simulate(P, [0, 0, 0, 1], [0, 1, 2, 2], ex, FREE)
    assert np.allclose(tr["gross"], [0.10, 0.10, 0.10, 0.0])
    pf = port.run(P, tr, [3, 2, 1, 1], slots=2, cap_frac=None, initial=1000.0)
    assert pf["taken"].tolist() == [True, True, False, True]           # two slots on day 1; day 1's proceeds buy on day 2
    assert pf["equity"][1] == pytest.approx(1100.0) and pf["equity"][3] == pytest.approx(1100.0)
    # proceeds of a sale are NOT usable on the day of the sale: X is sold at day 2's open, Y's order is for day 2
    x = sim.simulate(P, [0, 1, 2], [0, 1, 1], Exec("loo", off=0.0, target=0.5, max_days=1, time_exit="moo"), FREE)
    assert x["exit_t"].tolist()[:2] == [2, 3]
    pf = port.run(P, x, [1, 1, 1], slots=2, weight=1.0, cap_frac=None, initial=1000.0)
    assert pf["taken"].tolist() == [True, False, True]
    pf = port.run(P, x, [1, 1, 1], slots=1, cap_frac=None, initial=1000.0)
    assert pf["taken"].tolist() == [True, False, True]                 # the slot is still held at day 2's open
    pf = port.run(P, tr, [3, 2, 1, 1], slots=4, cap_frac=None, initial=1000.0)
    assert pf["taken"].tolist() == [True, True, True, True]
    assert pf["equity"][1] == pytest.approx(1000 + 3 * 25) and pf["equity"][2] == pytest.approx(1075.0)
    tv = np.full(P["close"].shape, 1000.0)
    pf = port.run(P, tr, [3, 2, 1, 1], slots=4, tvmed=tv, cap_frac=0.01, initial=1000.0)
    assert pf["notional"][0] == pytest.approx(10.0)                    # capped at 1% of the median traded value
    with pytest.raises(ValueError):
        port.run(P, tr, [3, 2, 1, 1], slots=4, initial=1000.0)         # the order cap needs the median traded value
    pf = port.run(P, tr, [3, 2, 1, 1], slots=4, cap_frac=None, initial=1000.0, max_new=1)
    assert pf["taken"].tolist() == [True, False, False, True]
    pf = port.run(P, tr, [3, np.nan, 1, 1], slots=4, cap_frac=None, initial=1000.0)
    assert pf["taken"].tolist() == [True, False, True, True]           # a NaN score is never ordered
    # a 'moo' order is a limit at +10%: the broker blocks 110% of the order, so 3 full-size orders need 330
    m = sim.simulate(P, [0, 0, 0], [0, 1, 2], Exec("moo", target=0.5, max_days=1), FREE)
    pf = port.run(P, m, [3, 2, 1], slots=3, weight=1 / 3, cap_frac=None, initial=300.0)
    assert pf["notional"].tolist() == pytest.approx([100.0, 100.0, 80 / 1.1])
    Q = mk([a, a, a])
    Q["amount"][1, 0] = 1000.0                                         # thin fill day: the fill is cut to 2% of the day's value
    pf = port.run(Q, tr, [3, 2, 1, 1], slots=4, cap_frac=None, initial=1000.0)
    assert pf["notional"][0] == pytest.approx(20.0)
    mm = port.metrics(P["dates"], np.array([100.0, 110.0, 99.0, 99.0]), 0, 3)
    assert mm["total"] == pytest.approx(-0.01) and mm["mdd"] == pytest.approx(-0.10)
    mm = port.metrics(P["dates"], np.array([90.0, 99.0, 99.0, 99.0]), 0, 3, initial=100.0)   # the first day's loss counts
    assert mm["total"] == pytest.approx(-0.01) and mm["mdd"] == pytest.approx(-0.10)
    eq, inv, b = np.array([100.0, 102.0, 102.0]), np.array([50.0, 0.0, 0.0]), np.array([0.0, 0.02, 0.0])
    mm = port.metrics(P["dates"], eq, 0, 2, b, inv, initial=100.0)
    assert mm["xB"] == pytest.approx(0.02 - 0.5 * 0.02) and mm["bench_total"] == pytest.approx(0.02)


def _rows(code, name, market, closes, changes, opens=None, stocks=None, start="2020-01-02"):
    out = []
    for i, d in enumerate(pd.bdate_range(start, periods=len(closes))):
        c = closes[i]
        o = c if opens is None else opens[i]
        out.append(dict(Code=code, Name=name, Market=market, Date=d, Open=o, High=max(o, c), Low=min(o, c) if o else 0, Close=c,
                        Volume=10 if o else 0, Amount=1e6 if o else 0, Changes=changes[i], Marcap=1e9,
                        Stocks=1e5 if stocks is None else stocks[i]))
    return out


def test_panel_build_adjustment_and_filters():
    rows = _rows("000010", "가나", "KOSPI", [10000, 10500, 5300, 5400], [0, 500, 50, 100])
    rows += _rows("000015", "가나우", "KOSPI", [10000, 10500, 5300, 5400], [0, 0, 0, 0])
    rows += _rows("000020", "다라스팩1호", "KOSDAQ", [2000] * 4, [0] * 4, opens=[0] * 4)
    rows += _rows("000030", "아시아12호", "KOSPI", [2000] * 4, [0] * 4)
    p = panel.build(pd.DataFrame(rows))
    assert p["ref"][2, 0] == 5250 and p["step"][2, 0] == pytest.approx(0.5)            # 2:1 split: reference 5,250 vs close 10,500
    assert p["adjf"][:, 0].tolist() == pytest.approx([0.5, 0.5, 1.0, 1.0])
    assert p["common"][:, 0].all() and not p["common"][:, 1].any() and not p["common"][:, 2].any() and not p["common"][:, 3].any()
    assert not p["tradable"][:, 2].any() and p["market"][0].tolist() == [1, 1, 2, 1]
    assert p["seas_n"][:, 0].tolist() == [1, 2, 3, 4] and p["seas_n"][:, 2].tolist() == [0, 0, 0, 0]
    q = panel.truncate(p, 1)
    assert q["close"].shape[0] == 2 and q["adjf"][:, 0].tolist() == pytest.approx([1.0, 1.0])
    assert panel.name_excluded("메리츠화재") is False and panel.name_excluded("이리츠코크렙") is True


def test_panel_reopening_after_a_halt_is_a_return_unless_shares_changed():
    # halted on days 1-2, reopened by auction on day 3 at 4,000 (reference == open): a real -60% move
    rows = _rows("000010", "가나", "KOSPI", [10000, 10000, 10000, 4200], [0, 0, 0, 200], opens=[10000, 0, 0, 4000])
    # the same prices with a 1:10 consolidation over the halt: the step is kept and the row is flagged
    rows += _rows("000020", "다라", "KOSPI", [1000, 1000, 1000, 4200], [0, 0, 0, 200], opens=[1000, 0, 0, 4000],
                  stocks=[1e6, 1e6, 1e6, 1e5])
    # a market transfer: reference 10,050 is the previous close 10,040 rounded to the new tick
    t = _rows("000030", "마바", "KOSDAQ", [10040, 10100], [0, 50])
    t[1]["Market"] = "KOSPI"
    p = panel.build(pd.DataFrame(rows + t))
    assert p["step"][3, 0] == 1.0 and not p["reopen"][3, 0] and p["adjf"][0, 0] == 1.0
    assert p["step"][3, 1] == pytest.approx(4.0) and p["reopen"][3, 1]
    assert p["step"][1, 2] == 1.0
    r = one(p, Exec("moo", target=0.04, max_days=1), STRICT, t=0, n=0)                # not filled: day 1 is halted
    assert not r["filled"]


def test_universe_floor_and_overheat_proxy(tmp_path):
    T = 200
    calm = [(10000.0,) * 4] * T
    hot = [(10000.0,) * 4] * 150 + [(10000.0 * 1.15 ** (i + 1),) * 4 for i in range(5)] + [(20113.0,) * 4] * 45
    young = [None] * 100 + [(10000.0,) * 4] * 100
    halted = [(10000.0,) * 4] * 170 + [(0, 0, 0, 10000.0)] + [(10000.0,) * 4] * 29
    P = mk([calm, hot, young, halted])
    F = feat.Feat(P)
    u = F.universe()
    assert u[130:, 0].all() and not u[:118, 0].any()                                  # 120 rows of seasoning
    assert u[150, 1] and not u[153:175, 1].any() and u[176, 1]                        # +60% in 5 rows / +100% in 15, then 10 more rows
    assert not u[:, 2].any()                                                          # listed 100 rows only
    assert u[169, 3] and not u[170:190, 3].any() and u[191, 3]                        # a halt blocks 20 rows
    assert F.universe(overheat=False)[158, 1]


def _lab(tmp_path, T=260, N=6, tail=8):
    rng = np.random.default_rng(1)
    px = 10000 * np.cumprod(1 + rng.normal(0, 0.02, (T, N)), axis=0).round(4)
    bars = [[(float(px[t, n]),) * 4 for t in range(T)] for n in range(N)]
    P = mk(bars)
    panel.save(P, tmp_path / "p")
    return lab.Lab(tmp_path / "p", start=str(P["dates"][150]), tail=tail)


def test_lookahead_check_catches_a_peeking_signal_every_time(tmp_path):
    L = _lab(tmp_path)

    def honest(F):
        return F.trd & (F.ret(3) < 0), -F.ret(3)

    def peeking(F):
        nxt = np.roll(F.r1, -1, axis=0)
        return F.trd & (nxt > 0), -F.ret(3)

    ok, bad = L.check_lookahead(honest), L.check_lookahead(peeking)
    assert ok["ok"] and ok["signals_compared"] > 0 and not bad["ok"]
    ex = Exec("moo", target=0.04, max_days=2)
    res = L.run("h", honest, ex, slots=3)
    assert res["trades"]["n"] > 0 and "portfolio" in res and "gates" in res and set(res["variants"]) == {"C2", "E0"}
    assert res["lookahead"]["signals_compared"] > 0
    with pytest.raises(ValueError):
        L.run("p", peeking, ex)

    def sig(F):
        return honest(F)
    L.run("first", sig, ex, slots=3)

    def sig(F):                                    # a second function of the SAME name is checked again
        return peeking(F)
    with pytest.raises(ValueError):
        L.run("second", sig, ex, slots=3)
    assert L.run("unchecked", honest, ex, slots=3, check=False)["lookahead"] is None

    def make(thr, lag):
        def f(F):
            return F.trd & (feat.lag(F.ret(3), lag) < thr), -F.ret(3)
        return f
    assert "reused" not in L.run("a", make(-0.01, 0), ex, slots=3)["lookahead"]
    assert L.run("b", make(-0.02, 0), ex, slots=3)["lookahead"]["reused"]         # only a threshold changed
    assert "reused" not in L.run("c", make(-0.02, 1), ex, slots=3)["lookahead"]   # an int may be a lag: checked again
    with pytest.raises(ValueError):                # trades of 10 rows cannot finish in a tail of 8
        L.run("long", honest, Exec("moo", target=0.04, max_days=10), slots=3)


def test_lookahead_check_covers_the_gate_and_refuses_outside_data(tmp_path):
    L = _lab(tmp_path)
    ex = Exec("moo", target=0.04, max_days=2)

    def honest(F):
        return F.trd & (F.ret(3) < 0), -F.ret(3)

    def gate_ok(F):
        return np.nan_to_num(F.mkt_ret(0, "eq")) > -0.5

    def gate_peek(F):
        return np.roll(np.nan_to_num(F.mkt_ret(0, "eq")), -1) > 0

    assert L.check_lookahead(honest, gate_ok)["ok"] and not L.check_lookahead(honest, gate_peek)["ok"]
    with pytest.raises(ValueError):
        L.run("g", honest, ex, gate=gate_peek)
    full = L.F                                     # a signal built on the lab's own features cannot be tested by cutting

    def outside(F):
        return full.trd & (np.roll(full.r1, -1, axis=0) > 0), -full.ret(3)
    with pytest.raises(ValueError, match="outside its argument"):
        L.run("o", outside, ex)
    nxt = np.roll(np.asarray(L.F.r1), -1, axis=0)

    def outside_array(F):
        return F.trd & (nxt[: F.T] > 0), -F.ret(3)
    with pytest.raises(ValueError, match="outside its argument"):
        L.run("oa", outside_array, ex)


def test_price_levels_do_not_change_when_later_corporate_actions_are_added():
    rows = [(10000 + 100 * (t % 7),) * 4 for t in range(40)] + [(5000 + 50 * (t % 7),) * 4 for t in range(40, 60)]
    P = mk([rows, [FLAT] * 60], step={(40, 0): 0.5})                   # 2:1 split on row 40
    F = feat.Feat(P)
    cut = feat.Feat(panel.truncate(P, 30))                             # the split is still in the future
    for name in ("ma", "hh", "ll"):
        a, b = getattr(F, name)(5)[:31], getattr(cut, name)(5)[:31]
        assert np.array_equal(a, b, equal_nan=True)
    assert np.array_equal(F.ret(3)[:31], cut.ret(3)[:31], equal_nan=True)
    assert F.ma(5)[30, 0] == pytest.approx(np.mean([r[3] for r in rows[26:31]]))        # printed prices, not halved
    # in the window that holds the split, earlier rows are rescaled to the day's units
    assert F.ma(5)[41, 0] == pytest.approx(np.mean([rows[37][3] / 2, rows[38][3] / 2, rows[39][3] / 2, rows[40][3], rows[41][3]]))
    assert F.hh(5)[41, 0] == pytest.approx(max(rows[37][3] / 2, rows[38][3] / 2, rows[39][3] / 2, rows[40][3], rows[41][3]))
    assert F.ret(1)[40, 0] == pytest.approx(rows[40][3] / (rows[39][3] / 2) - 1)
    assert not hasattr(F, "aC")


def test_t_statistic_is_clustered_on_blocks_of_entry_rows():
    net = np.array([0.01, 0.03, 0.02, 0.04, -0.01, 0.01])
    day = np.array([0, 1, 2, 10, 11, 12])
    m1, t1 = lab.cluster_t(net, day)
    m2, t2 = lab.cluster_t(net, day, block=5)                           # blocks {0,1,2} and {10,11,12}
    s = np.array([0.06, 0.04])
    var = ((s - m2 * 3) ** 2).sum() / 36 * 2
    assert m1 == pytest.approx(m2) and t2 == pytest.approx(m2 / np.sqrt(var)) and t1 != pytest.approx(t2)
    assert lab.block_rows(1) == 5 and lab.block_rows(3) == 12
