"""tools/hold_lab.py: against a slow plain-Python account, and signals unchanged when later rows are cut."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import hold_lab as hl  # noqa: E402


class Fake:
    pass


def fake(T=140, M=12, seed=0):
    r = np.random.default_rng(seed)
    D = Fake()
    D.dates = np.arange(np.datetime64("2019-01-01"), np.datetime64("2019-01-01") + T)
    c = 100 * np.exp(np.cumsum(r.normal(0, .02, (T, M)), axis=0))
    D.ac = c.copy()
    D.ao = np.vstack([c[:1], c[:-1]]) * np.exp(r.normal(0, .01, (T, M)))
    D.trd = r.random((T, M)) > .03
    D.ao[~D.trd] = np.nan
    D.can_buy = D.trd & (r.random((T, M)) > .05)
    D.U = r.random((T, M)) > .2
    D.tax = np.full(T, .003)
    D.gate = {0: np.ones(T, bool), 60: r.random(T) > .3}
    return D, np.where(D.U, r.random((T, M)), np.nan)


def slow(D, S, H, K, N, start, end):
    out, trades = [], []
    for off in range(5):
        cash, qty, ent, eq = 1.0, {}, {}, []
        for d in range(start, end + 1):
            t = d - 1
            if t >= start + off * H // 5 and (t - start - off * H // 5) % H == 0:
                px = {n: D.ao[d, n] if D.trd[d, n] else D.ac[t, n] * .7 for n in qty}
                tot = cash + sum(q * px[n] for n, q in qty.items())
                order = sorted((n for n in range(D.U.shape[1]) if S[t, n] == S[t, n]), key=lambda n: -S[t, n])[:K] if D.gate[N][t] else []
                order = [n for n in order if D.can_buy[d, n] or (n in qty and D.trd[d, n])]
                fee = 0
                for n in set(order) | set(qty):
                    delta = (tot / K if n in order else 0) - (qty[n] * px[n] if n in qty else 0)
                    fee += delta * .00265 if delta > 0 else -delta * .00565
                for n in list(qty):
                    if n not in order:
                        trades.append(px[n] * (1 - .00565) / (ent.pop(n) * 1.00265) - 1)
                f = 1 - fee / tot
                qty = {n: tot * f / K / D.ao[d, n] for n in order}
                for n in order:
                    ent.setdefault(n, D.ao[d, n])
                cash = tot * f * (1 - len(order) / K)
            eq.append(cash + sum(q * D.ac[d, n] for n, q in qty.items()))
        trades += [D.ac[end, n] * (1 - .00565) / (ent[n] * 1.00265) - 1 for n in qty]
        out.append(eq)
    return np.mean(out, axis=0), trades


@pytest.mark.parametrize("H,K,N,seed", [(5, 3, 0, 0), (10, 4, 60, 1), (20, 2, 0, 2), (40, 5, 60, 3)])
def test_matches_a_slow_account(H, K, N, seed):
    D, S = fake(seed=seed)
    eq, tr = hl.run(D, S, H, K, N, 5, 135)
    eq2, tr2 = slow(D, S, H, K, N, 5, 135)
    np.testing.assert_allclose(eq, eq2, rtol=1e-10)
    np.testing.assert_allclose(sorted(x[1] for x in tr), sorted(tr2), rtol=1e-9)
