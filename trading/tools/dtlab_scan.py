"""Looks at conditions over the result bank (see dtlab_bank.py). EVERY look is appended to the scan log:
the number of conditions examined is part of the final report.

    B = Bank(PANEL_DIR, BANK_DIR, LOG)
    m = B.f(B.F.r1) <= -0.10                      # a condition: bool over the bank's cells
    B.look("crash close buy", "moc_t4_d2", m)
    B.table("by r1", "moc_t4_d2", B.f(B.F.r1), [-1, -.1, -.05, 0, .05, .1, 1])
"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from dtlab import lab, sim

YEARS = (2015, 2016, 2017, 2018, 2019, 2020, 2021)


class Bank:
    def __init__(self, panel_dir, bank_dir, log, quiet=False):
        self.L = lab.Lab(panel_dir, family="scan", tail=15, scratch=True)
        self.F = self.L.F
        self.dir = Path(bank_dir)
        c = np.load(self.dir / "cells.npz")
        self.ti, self.ni = c["ti"], c["ni"]
        self.n_cells = self.ti.size
        self.styles = json.load(open(self.dir / "styles.json"))
        self._r = {}
        self.log = Path(log)
        self.quiet = quiet
        self.year = self.L.dates[self.ti].astype("datetime64[Y]").astype(int) + 1970
        self.looks = 0

    def f(self, x):
        """A [T, N] feature at the bank's cells."""
        return np.asarray(x)[self.ti, self.ni]

    def day(self, v):
        """A [T] vector at the bank's cells."""
        return np.asarray(v)[self.ti]

    def r(self, style):
        if style not in self._r:
            self._r[style] = dict(np.load(self.dir / f"{style}.npz"))
        return self._r[style]

    def stats(self, style, mask, variant="BASE", cap=10, score=None):
        """All-signals statistics of a condition. cap / score: also the mean when at most `cap` signals a
        day are taken (highest score first; random order when score is None), which is what a portfolio
        with that many slots can hold at best."""
        R = self.r(style)
        m = np.asarray(mask, bool) & R[f"{variant}_filled"]
        n = int(m.sum())
        out = {"n_signals": int(np.asarray(mask, bool).sum()), "n": n}
        if n < 2:
            return out
        net, et = R[f"{variant}_net"][m].astype(np.float64), R[f"{variant}_entry_t"][m]
        blk = lab.block_rows(self.styles[style]["max_days"])
        mean, t = lab.cluster_t(net, et, blk)
        bm, tb, nb = lab.block_mean_t(net, et, blk)
        days, inv, cnt = np.unique(et, return_inverse=True, return_counts=True)
        dm = np.bincount(inv, weights=net) / cnt
        yr = self.year[m]
        out.update({"mean": mean * 100, "t": t, "block_mean": bm * 100, "t_block": tb, "blocks": int(nb), "t_gate": float(min(t, tb)),
                    "entry_days": int(days.size), "win": float((net > 0).mean()),
                    "gross": float(R[f"{variant}_gross"][m].mean()) * 100, "sd": float(net.std()) * 100,
                    "mean_per_day": float(dm.mean()) * 100, "avg_days": float(R[f"{variant}_days"][m].mean()),
                    "top10_days_share": float(np.sort(cnt)[::-1][:10].sum() / n),
                    "by_year": {int(y): [int((yr == y).sum()), round(float(net[yr == y].mean()) * 100, 3)] for y in YEARS if (yr == y).any()},
                    "worst": float(net.min()) * 100, "p01": float(np.quantile(net, 0.01)) * 100})
        if cap:
            idx = np.nonzero(m)[0]
            key = np.random.default_rng(7).random(idx.size) if score is None else -np.asarray(score, float)[idx]
            o = np.lexsort((key, et))
            rank = np.arange(idx.size) - np.searchsorted(et[o], et[o], side="left")
            take = o[rank < cap]
            mc, tc = lab.cluster_t(net[take], et[take], blk)
            out.update({"n_cap": int(take.size), "mean_cap": mc * 100, "t_cap": tc})
        return out

    def look(self, name, style, mask, note="", cap=10, score=None, variants=("C2", "E0"), show=True):
        s = self.stats(style, mask, "BASE", cap, score)
        rec = {"name": name, "style": style, "note": note, **s}
        if s.get("n", 0) >= 2:
            for v in variants:
                sv = self.stats(style, mask, v, cap, score)
                rec[f"{v}_mean"] = sv.get("mean")
                rec[f"{v}_mean_cap"] = sv.get("mean_cap")
        self.looks += 1
        with self.log.open("a") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False, default=float) + "\n")
        if show and not self.quiet:
            print(self.line(rec))
        return rec

    @staticmethod
    def line(rec):
        if rec.get("n", 0) < 2:
            return f"{rec['name'][:34]:34s} {rec['style']:14s} n {rec.get('n', 0)}"
        by = " ".join(f"{str(y)[2:]}:{v[1]:+.1f}" for y, v in rec["by_year"].items())
        return (f"{rec['name'][:34]:34s} {rec['style']:14s} n {rec['n']:6d} d {rec['entry_days']:4d} mean {rec['mean']:+6.2f}% t {rec['t']:+5.1f} "
                f"| cap{'' if 'n_cap' not in rec else ' n ' + str(rec['n_cap'])} {rec.get('mean_cap', float('nan')):+6.2f}% t {rec.get('t_cap', float('nan')):+5.1f} "
                f"| C2 {rec.get('C2_mean_cap', float('nan')):+6.2f}% E0 {rec.get('E0_mean_cap', float('nan')):+6.2f}% | win {rec['win']:.2f} sd {rec['sd']:.1f} top10d {rec['top10_days_share']:.2f} | {by}")

    def table(self, name, style, x, edges, base=None, **kw):
        base = np.ones(self.n_cells, bool) if base is None else np.asarray(base, bool)
        x = np.asarray(x, float)
        out = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            out.append(self.look(f"{name} [{lo:g},{hi:g})", style, base & (x >= lo) & (x < hi), **kw))
        return out
