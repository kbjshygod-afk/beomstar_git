"""Exchange rules needed to turn daily bars into fills: tick sizes and daily price limits.

Tick tables (KRW). Until 2023-01-24 KOSPI and KOSDAQ had different tables; from 2023-01-25 one table.
Price limit: +-30% of the reference price since 2015-06-15 (+-15% before); see limit_pair.
"""
from __future__ import annotations

import numpy as np

TICK_CHANGE = np.datetime64("2023-01-25")
LIMIT_CHANGE = np.datetime64("2015-06-15")
KOSPI, KOSDAQ = 1, 2

_OLD_KOSPI = (np.array([1000, 5000, 10000, 50000, 100000, 500000], float), np.array([1, 5, 10, 50, 100, 500, 1000], float))
_OLD_KOSDAQ = (np.array([1000, 5000, 10000, 50000], float), np.array([1, 5, 10, 50, 100], float))
_NEW = (np.array([2000, 5000, 20000, 50000, 200000, 500000], float), np.array([1, 5, 10, 50, 100, 500, 1000], float))
_EPS = 1e-7


def tick_size(price, market, new_table):
    """Tick of the band that holds `price`. market: 1 KOSPI / 2 KOSDAQ; new_table: date >= 2023-01-25."""
    price = np.asarray(price, float)
    market = np.broadcast_to(np.asarray(market), price.shape)
    new_table = np.broadcast_to(np.asarray(new_table, bool), price.shape)
    out = np.empty(price.shape, float)
    for sel, (bounds, ticks) in ((new_table, _NEW), (~new_table & (market == KOSPI), _OLD_KOSPI),
                                 (~new_table & (market != KOSPI), _OLD_KOSDAQ)):
        if sel.any():
            out[sel] = ticks[np.searchsorted(bounds, price[sel], side="right")]
    return out


def floor_tick(price, market, new_table):
    t = tick_size(price, market, new_table)
    return np.floor(np.asarray(price, float) / t + _EPS) * t


def ceil_tick(price, market, new_table):
    t = tick_size(price, market, new_table)
    return np.ceil(np.asarray(price, float) / t - _EPS) * t


def limit_pct(dates):
    """Daily price limit as a fraction, per date."""
    return np.where(np.asarray(dates, "datetime64[D]") >= LIMIT_CHANGE, 0.30, 0.15)


def limit_pair(ref, market, new_table, pct):
    """(upper, lower) limit prices, element-wise. The exchange cuts the limit WIDTH (ref * pct) down to
    the tick of the reference price, then snaps ref +- width to the grid of the band it lands in
    (upper down, lower up). On the panel this equals floor_tick(ref * (1 + pct)) for the upper limit
    in every cell, but the lower limit is higher than ceil_tick(ref * (1 - pct)) in 19% of cells."""
    ref = np.maximum(np.asarray(ref, float), 1.0)
    tk = tick_size(ref, market, new_table)
    w = np.floor(ref * pct / tk + _EPS) * tk
    return floor_tick(ref + w, market, new_table), ceil_tick(np.maximum(ref - w, 1.0), market, new_table)


def limit_prices(ref, market, dates):
    """(upper, lower) limit prices for [T, N] reference prices. 0 where ref is 0."""
    ref = np.asarray(ref, float)
    d = np.asarray(dates, "datetime64[D]")[:, None]
    new = np.broadcast_to(d >= TICK_CHANGE, ref.shape)
    pct = np.broadcast_to(limit_pct(d), ref.shape)
    up, lo = limit_pair(ref, market, new, pct)
    z = ref <= 0
    return np.where(z, 0.0, up), np.where(z, 0.0, lo)
