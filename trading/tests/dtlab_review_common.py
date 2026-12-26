"""Shared helpers of the regression tests in test_dtlab_review.py (hand-made and random-walk panels)."""
import numpy as np

D0 = np.datetime64("2020-01-02")


def mk(bars, market=1, start=D0, step=None):
    """bars: list of codes, each a list of (o, h, l, c) rows; (0, 0, 0, c) = halted; None = no row.
    Same layout as tests/test_dtlab.py::mk (v2)."""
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


def walk_panel(T=400, N=8, seed=1, vol=0.02, market=2):
    rng = np.random.default_rng(seed)
    px = (10000 * np.cumprod(1 + rng.normal(0, vol, (T, N)), axis=0)).round(0)
    return mk([[(float(px[t, n]),) * 4 for t in range(T)] for n in range(N)], market=market)


def walk_lab(tmp_path, T=400, N=8, seed=1, vol=0.02, tail=8, start_row=150, **kw):
    """A Lab on a random-walk panel saved under tmp_path (a pathlib.Path)."""
    from dtlab import lab, panel
    P = walk_panel(T, N, seed, vol)
    panel.save(P, tmp_path / "p")
    if kw.get("log") is None:
        kw["scratch"] = True                    # v3: a lab without a trial log must say so
    return lab.Lab(tmp_path / "p", start=str(P["dates"][start_row]), tail=tail, **kw)


def fwd(x, k=1, fill=np.nan):
    """x of k rows LATER (a peek). The last k rows get `fill`, as a careless research function would do."""
    out = np.empty_like(x)
    out[-k:] = fill
    out[:-k] = x[k:]
    return out
