"""Features on the [T, N] panel. Every feature of day t uses rows 0..t only.

All features are float32 arrays with NaN where undefined (boolean ones are bool). `Feat` caches what
it computes; `Feat(panel.truncate(P, t))` gives the features as they would have been known on day t,
which is what the look-ahead check in lab.py compares against.

Prices are always in the units of their own day. `close`, `open`, `high`, `low` are the prices that
were printed; `ma`, `hh`, `ll` and `ret` adjust the EARLIER rows of their window for the corporate
actions between those rows and day t, never for later ones (a price multiplied by the panel's `adjf`
would carry every future split and capital reduction into day t, so no such series is offered).
"""
from __future__ import annotations

from collections import OrderedDict

import numpy as np
import pandas as pd

from . import krx

CACHE_MAX = 48


def lag(x, k=1):
    """x of k rows earlier (NaN / False for the first k rows). k >= 0: a negative lag would read later rows."""
    if k < 0:
        raise ValueError("lag(x, k) needs k >= 0: a negative lag reads later rows")
    if k == 0:
        return np.array(x)
    out = np.empty_like(x)
    if x.dtype == bool:
        out[:k] = False
    else:
        out[:k] = np.nan
    out[k:] = x[:-k]
    return out


def _roll(x, w, how, minp=None, dtype=np.float32):
    """Rolling statistic over the last w rows (NaN skipped; NaN when fewer than minp values).
    Sums and means use cumulative sums (pandas walks the columns one by one, which costs more than
    the arithmetic on a wide panel); sums of whole numbers such as prices come out exact."""
    minp = w if minp is None else minp
    if how in ("sum", "mean"):
        x = np.asarray(x, np.float64)
        ok = np.isfinite(x)
        s = np.cumsum(np.where(ok, x, 0.0), axis=0)
        n = np.cumsum(ok, axis=0, dtype=np.int32)
        s[w:] = s[w:] - s[:-w]
        n[w:] = n[w:] - n[:-w]
        with np.errstate(invalid="ignore"):
            out = s if how == "sum" else s / np.maximum(n, 1)
        return np.where(n >= max(minp, 1), out, np.nan).astype(dtype)
    x = np.asarray(x, dtype)
    if how in ("median", "max", "min") and x.ndim == 2 and w > 1:
        # pandas walks a frame column by column, and on a wide panel the per-column overhead is most
        # of the time. These three statistics depend on the window's content only, so all columns
        # can go through one call as a single series, each column followed by w-1 empty rows.
        T, N = x.shape
        buf = np.full((T + w - 1, N), np.nan, dtype)
        buf[:T] = x
        r = pd.Series(buf.T.reshape(-1)).rolling(w, min_periods=minp)
        return np.ascontiguousarray(getattr(r, how)().to_numpy(dtype).reshape(N, T + w - 1).T[:T])
    r = pd.DataFrame(x).rolling(w, min_periods=minp)
    return getattr(r, how)().to_numpy(dtype).reshape(x.shape)


def rmean(x, w, minp=None): return _roll(x, w, "mean", minp)
def rstd(x, w, minp=None): return _roll(x, w, "std", minp)
def rmax(x, w, minp=None): return _roll(x, w, "max", minp)
def rmin(x, w, minp=None): return _roll(x, w, "min", minp)
def rsum(x, w, minp=None): return _roll(x, w, "sum", minp)
def rmed(x, w, minp=None): return _roll(x, w, "median", minp)


def xrank(x, mask=None):
    """Cross-sectional percentile rank in [0, 1] per day among `mask` (NaN elsewhere)."""
    a = np.where(mask, x, np.nan) if mask is not None else np.asarray(x, np.float32)
    return pd.DataFrame(a).rank(axis=1, pct=True).to_numpy(np.float32)


def _frozen(v):
    """The cache hands the same array to every caller: make it read-only, so that an in-place
    operation in a signal function raises instead of changing the feature for every later run."""
    for a in (v if isinstance(v, (tuple, list)) else v.values() if isinstance(v, dict) else (v,)):
        if isinstance(a, np.ndarray) and a.flags.writeable:
            a.flags.writeable = False
    return v


class Feat:
    def __init__(self, P: dict):
        self.P = P
        self.dates = np.asarray(P["dates"])
        self.T, self.N = P["close"].shape
        self._c: OrderedDict = OrderedDict()

    def _get(self, key, fn):
        if key in self._c:
            self._c.move_to_end(key)
            return self._c[key]
        v = _frozen(fn())
        self._c[key] = v
        while len(self._c) > CACHE_MAX:
            self._c.popitem(last=False)
        return v

    # ---- raw fields -------------------------------------------------------------------------
    @property
    def trd(self): return self._get("trd", lambda: np.asarray(self.P["tradable"]))
    @property
    def present(self): return self._get("present", lambda: np.asarray(self.P["present"]))
    @property
    def common(self): return self._get("common", lambda: np.asarray(self.P["common"]))
    @property
    def market(self): return self._get("market", lambda: np.asarray(self.P["market"]))
    @property
    def close(self): return self._get("close", lambda: np.asarray(self.P["close"], np.float64))
    @property
    def amount(self): return self._get("amount", lambda: np.where(self.trd, self.P["amount"], np.nan).astype(np.float32))
    @property
    def marcap(self): return self._get("marcap", lambda: np.where(self.present, self.P["marcap"], np.nan).astype(np.float32))

    @property
    def open(self): return self._get("open", lambda: self._raw("open").astype(np.float32))
    @property
    def high(self): return self._get("high", lambda: self._raw("high").astype(np.float32))
    @property
    def low(self): return self._get("low", lambda: self._raw("low").astype(np.float32))

    def _raw(self, f):
        """Printed price, float64, NaN where there is none (close: carried on halted rows)."""
        raw = np.asarray(self.P[f], np.float64)
        ok = self.present & (raw > 0) if f == "close" else self.trd
        return np.where(ok, raw, np.nan)

    def _adj(self, f):
        """Price times adjf (float64). Internal: its LEVEL depends on later corporate actions; only
        ratios of two rows, or a level divided by adjf of the row it is used on, may leave this class."""
        return self._get("adj" + f, lambda: self._raw(f) * np.asarray(self.P["adjf"], np.float64))

    def _steps(self, w):
        """Number of corporate-action steps in the last w rows (today included)."""
        return self._get(("steps", w), lambda: rsum((np.asarray(self.P["step"]) != 1.0).astype(np.float32), w, minp=1))

    def _level(self, f, w, how, minp):
        """Rolling statistic of a price over w rows, in the units of day t. Without a corporate action
        inside the window this is the statistic of the printed prices (the same numbers whatever
        happens later); with one, earlier rows are rescaled to day t."""
        plain = _roll(self._raw(f), w, how, minp)
        clean = self._steps(w) == 0
        if clean.all():
            return plain
        adj = _roll(self._adj(f), w, how, minp, np.float64) / np.asarray(self.P["adjf"], np.float64)
        return np.where(clean, plain, adj).astype(np.float32)

    def _vs_ref(self, f):
        def mk():
            ref = np.asarray(self.P["ref"], np.float64)
            ok = self.trd & (ref > 0)
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.where(ok, np.asarray(self.P[f], np.float64) / np.where(ok, ref, 1.0) - 1.0, np.nan).astype(np.float32)
        return self._get(f + "_ref", mk)

    @property
    def r1(self): return self._vs_ref("close")   # the day's change against the exchange's reference price
    @property
    def gap(self): return self._vs_ref("open")   # open against the reference price
    @property
    def hi(self): return self._vs_ref("high")
    @property
    def lo(self): return self._vs_ref("low")

    @property
    def intra(self):                             # close / open - 1
        def mk():
            o = np.asarray(self.P["open"], np.float64)
            return np.where(self.trd, np.asarray(self.P["close"], np.float64) / np.where(self.trd, o, 1.0) - 1.0, np.nan).astype(np.float32)
        return self._get("intra", mk)

    @property
    def rng(self):                               # (high - low) / reference price
        return self._get("rng", lambda: (self.hi - self.lo).astype(np.float32))

    @property
    def clv(self):                               # close location in the day's range, 0 = low, 1 = high
        def mk():
            h, l, c = (np.asarray(self.P[k], np.float64) for k in ("high", "low", "close"))
            w = np.where(self.trd & (h > l), h - l, np.nan)
            return ((c - l) / w).astype(np.float32)
        return self._get("clv", mk)

    # ---- rolling -----------------------------------------------------------------------------
    def ret(self, k):
        """Return over the last k rows (close to close), corporate actions inside removed."""
        def mk():
            c, a = self._raw("close"), self._adj("close")
            with np.errstate(divide="ignore", invalid="ignore"):
                adj = a / lag(a, k) - 1.0
                adj = np.where(np.abs(adj) < 1e-9, 0.0, adj)       # float noise of the rescaling
                return np.where(self._steps(k) == 0, c / lag(c, k) - 1.0, adj).astype(np.float32)
        return self._get(("ret", k), mk)

    def ma(self, w):
        """Average close of the last w rows, in the units of day t (compare with F.close)."""
        return self._get(("ma", w), lambda: self._level("close", w, "mean", min(w, max(2, int(w * 0.8)))))

    def tvmed(self, w=20):
        """Median traded value (KRW) of the last w rows, halted days skipped."""
        return self._get(("tvmed", w), lambda: rmed(self.amount, w, min(w, max(2, int(w * 0.75)))))

    def tvmean(self, w=20):
        return self._get(("tvmean", w), lambda: rmean(self.amount, w, min(w, max(2, int(w * 0.75)))))

    def vol(self, w=20):
        return self._get(("vol", w), lambda: rstd(self.r1, w, min(w, max(3, int(w * 0.75)))))

    def atrp(self, w=20):
        return self._get(("atrp", w), lambda: rmean(self.rng, w, min(w, max(2, int(w * 0.75)))))

    def rsi(self, w=3):
        """Cutler's RSI (simple sums, no warm-up dependence), 0..100."""
        def mk():
            up = np.where(np.isnan(self.r1), np.nan, np.maximum(self.r1, 0))
            dn = np.where(np.isnan(self.r1), np.nan, np.maximum(-self.r1, 0))
            su, sd = rsum(up, w), rsum(dn, w)
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.where(su + sd > 0, 100.0 * su / (su + sd), 50.0).astype(np.float32) + (su * 0)
        return self._get(("rsi", w), mk)

    def hh(self, w):
        """Highest high of the last w rows (today included), in the units of day t."""
        return self._get(("hh", w), lambda: self._level("high", w, "max", min(w, max(2, int(w * 0.75)))))

    def ll(self, w):
        """Lowest low of the last w rows (today included), in the units of day t."""
        return self._get(("ll", w), lambda: self._level("low", w, "min", min(w, max(2, int(w * 0.75)))))

    def halt_recent(self, w=20):
        """True when any of the last w rows (today included) was a halted day."""
        def mk():
            halted = (self.present & ~self.trd).astype(np.float32)
            return rsum(halted, w, 1) > 0
        return self._get(("halt", w), mk)

    # ---- exchange limits ---------------------------------------------------------------------
    @property
    def limits(self):
        return self._get("limits", lambda: krx.limit_prices(self.P["ref"], self.market, self.dates))

    @property
    def upper(self): return self.limits[0]
    @property
    def lower(self): return self.limits[1]

    @property
    def limit_up(self):                          # closed at the upper limit
        return self._get("lu", lambda: self.trd & (np.asarray(self.P["close"]) >= self.upper) & (self.upper > 0))

    @property
    def limit_dn(self):
        return self._get("ld", lambda: self.trd & (np.asarray(self.P["close"]) <= self.lower) & (self.lower > 0))

    # ---- universe ----------------------------------------------------------------------------
    def halt_count(self, w):
        """Number of halted rows (present, not traded) in the last w rows including today."""
        return self._get(("haltn", w), lambda: rsum((self.present & ~self.trd).astype(np.float32), w, minp=1))

    def overheat(self, w_after=10):
        """Proxy of the exchange's investment-warning / short-term-overheat designations, which the
        file does not carry: close up 60% or more over 5 rows, or 100% or more over 15 rows,
        and the 10 rows after the condition last held."""
        def mk():
            hot = (np.nan_to_num(self.ret(5)) >= 0.60) | (np.nan_to_num(self.ret(15)) >= 1.00)
            return rsum(hot.astype(np.float32), w_after + 1, minp=1) > 0
        return self._get(("overheat", w_after), mk)

    def ca_recent(self, w=5):
        """A corporate-action step (or an uncertain reopening) today or in the previous w rows."""
        def mk():
            ev = (np.asarray(self.P["step"]) != 1.0)
            if "reopen" in self.P:
                ev = ev | np.asarray(self.P["reopen"])
            return rsum(ev.astype(np.float32), w + 1, minp=1) > 0
        return self._get(("ca", w), mk)

    def universe(self, min_tv=3e9, min_price=1000.0, min_listed=120, min_marcap=5e10, tv_w=20, overheat=True):
        """The protocol floor (pre-registration section 3), using rows up to today only: ordinary share,
        traded today, at least `min_listed` rows as a traded ordinary share, no halted row in the last
        20 and at most 3 in the last 60, no corporate-action step in the last 5 rows, close >=
        `min_price`, market cap >= `min_marcap`, median traded value of the last `tv_w` rows >=
        `min_tv`, and not under the overheat proxy. A candidate may be stricter, never looser."""
        key = ("univ", min_tv, min_price, min_listed, min_marcap, tv_w, overheat)
        def mk():
            seas = np.asarray(self.P["seas_n"] if "seas_n" in self.P else self.P["listed_n"])
            u = self.common & self.trd & (seas >= min_listed)
            u &= np.nan_to_num(self.tvmed(tv_w)) >= min_tv
            u &= (self.close >= min_price) & (self.marcap >= min_marcap)
            u &= (self.halt_count(20) == 0) & (self.halt_count(60) <= 3)
            u &= ~self.ca_recent(5)
            if overheat:
                u &= ~self.overheat()
            return u
        return self._get(key, mk)

    # ---- market aggregates (per day, shape [T]) -----------------------------------------------
    def mkt_ret(self, market=0, weight="cap"):
        """Daily return of all ordinary shares of a market (0 = both), weighted by the previous day's
        market cap ('cap') or equally ('eq'). A proxy of the index, built from the panel itself."""
        def mk():
            ok = self.common & self.trd & ~np.isnan(self.r1)
            if market:
                ok &= self.market == market
            r = np.where(ok, self.r1, 0.0).astype(np.float64)
            if weight == "cap":
                w = np.where(ok, np.nan_to_num(lag(self.marcap, 1)), 0.0).astype(np.float64)
            else:
                w = ok.astype(np.float64)
            s = w.sum(axis=1)
            return np.where(s > 0, (w * r).sum(axis=1) / np.where(s > 0, s, 1.0), 0.0)
        return self._get(("mkt", market, weight), mk)

    def index(self, market):
        """Official index close of a market (1 KOSPI, 2 KOSDAQ), shape [T]; the panel's own cap-weighted
        proxy when the panel has no index file (see dtlab/index.py)."""
        key = f"ix{market}"
        return np.asarray(self.P[key], np.float64) if key in self.P else self.mkt_level(market, "cap")

    def index_ret(self, market):
        """Daily index return, shape [T] (0 on the first row). market 0 = the 50/50 blend, rebalanced daily."""
        def one(m):
            v = self.index(m)
            r = np.zeros(len(v))
            r[1:] = v[1:] / v[:-1] - 1
            return r
        return self._get(("ixret", market), lambda: one(market) if market else 0.5 * one(1) + 0.5 * one(2))

    def mkt_level(self, market=0, weight="cap"):
        return self._get(("mktlvl", market, weight), lambda: np.cumprod(1.0 + self.mkt_ret(market, weight)))

    def breadth(self, w=20, min_tv=5e9):
        """Share of the universe whose close is above its w-day average."""
        def mk():
            u = self.universe(min_tv)
            above = u & (self.close > self.ma(w))
            n = u.sum(axis=1)
            return np.where(n > 0, above.sum(axis=1) / np.maximum(n, 1), np.nan)
        return self._get(("breadth", w, min_tv), mk)

    def day(self, x):
        """Broadcast a per-day vector [T] to [T, N]."""
        return np.broadcast_to(np.asarray(x)[:, None], (self.T, self.N))
