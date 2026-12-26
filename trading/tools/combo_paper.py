"""Forward paper trading of the KOSDAQ oversold candidate (docs/redesign-2026-12/combo/PAPER.md).

    python tools/combo_paper.py --marcap-dir DIR --ledger DIR      # daily run
    python tools/combo_paper.py --check PANEL_DIR                  # against the 2015-2024 backtest

No state besides the signal files: a day's file is written once and never changed, and trades are replayed
from those files. Prices stay in memory; the ledger gets codes, names, dates, RSI and returns only."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import combo_lab as cl  # noqa: E402
from dtlab import panel  # noqa: E402
from dtlab.feat import Feat  # noqa: E402

START, SLOTS, HOLD = "2026-12-28", 20, 10
BOOKS = {"A": ("익절 +5% / 손절 -10%", .05, .10, "+5/-10"), "B": ("10일 보유", None, None, "10일 보유")}
TAX = [("1900-01-01", .0030), ("2019-06-03", .0025), ("2021-01-01", .0023), ("2023-01-01", .0020)]
KST = timezone(timedelta(hours=9))
warnings.simplefilter("ignore"); np.seterr(all="ignore")


class Day:
    """Everything the rule needs, on the KOSDAQ columns of a panel."""
    def __init__(self, P):
        F = Feat(P); trd = np.asarray(P["tradable"]); adj = np.asarray(P["adjf"], float)
        U = F.universe() & (np.asarray(P["market"]) == 2); k = U.any(0)
        f = lambda n: pd.DataFrame(np.where(trd, np.asarray(P[n], float) * adj, np.nan)[:, k])
        self.dates, self.codes, self.names, self.U = np.asarray(P["dates"]).astype("datetime64[D]"), np.asarray(P["codes"])[k], np.asarray(P["names"])[k], U[:, k]
        o, h, l, c = f("open"), f("high"), f("low"), f("close")
        o = o.where((trd & (np.asarray(P["open"], float) < np.nan_to_num(F.upper)))[:, k])
        self.o, self.h, self.l, self.c = o, h, l, c
        self.raw_open = f("open").to_numpy()
        self.O, self.H, self.L, self.C = (z.to_numpy() for z in (o, h, l, c)); self.F = c.ffill().to_numpy()
        self.cost = np.zeros(len(self.dates))
        for d, x in TAX: self.cost[self.dates >= np.datetime64(d)] = x + 2 * (.0025 + .00015)
        q = cl.conditions(h, l, c, pd.DataFrame(np.ones(c.shape)))
        b = q["RSI"]["RSI<30"] & q["볼린저"]["하단 이탈"] & q["스토캐스틱"]["스토 과매도(<20)"]
        self.sig = (b & ~b.shift(1, fill_value=False)).to_numpy() & self.U
        d = c.diff(); a = 1 / 14
        self.rsi = (100 - 100 / (1 + d.clip(lower=0).ewm(alpha=a, min_periods=60).mean() / (-d.clip(upper=0)).ewm(alpha=a, min_periods=60).mean())).to_numpy()

    def signals(self, t):
        js = sorted(np.flatnonzero(self.sig[t]), key=lambda j: self.rsi[t, j])
        return [{"code": str(self.codes[j]), "name": str(self.names[j]), "rsi": round(float(self.rsi[t, j]), 1)} for j in js]


def replay(D: Day, picks: dict[int, list[int]], t0: int, tp, sl, slots=None):
    """picks[t] = columns signalled at the close of row t, best first. slots=None: every signal, no money limit.
    Returns closed trades, open positions, and the equity per row (slots only)."""
    cash, pos, eq, done = 1., {}, [], []
    def exit_px(j, t, e, bp):
        if not np.isfinite(D.C[t, j]): return (D.F[t, j] * .7, "정지") if t - e > 40 else None
        o = D.raw_open[t, j]
        if tp and t > e and np.isfinite(o) and not bp * (1 - sl) < o < bp * (1 + tp): return o, "손절" if o < bp else "익절"
        if tp and D.L[t, j] <= bp * (1 - sl): return bp * (1 - sl), "손절"
        if tp and D.H[t, j] >= bp * (1 + tp): return bp * (1 + tp), "익절"
        return (D.C[t, j], "기간") if t - e >= HOLD - 1 else None
    for t in range(t0, len(D.dates)):
        sold = []
        def sell(j):
            e, bp, a, s = pos[j]; x = exit_px(j, t, e, bp)
            if x: sold.append((j, a * (x[0] / bp - D.cost[t]))); done.append({"s": s, "e": e, "x": t, "j": j, "net": x[0] / bp - 1 - D.cost[t], "why": x[1]})
        for j in list(pos): sell(j)
        val = cash + sum(a * D.F[t - 1, j] / bp for j, (e, bp, a, s) in pos.items())
        new = [j for j in picks.get(t - 1, []) if np.isfinite(D.O[t, j]) and j not in pos]
        for j in new if slots is None else new[:max(0, slots - len(pos))]:
            a = 1. if slots is None else min(val / slots, cash)
            if slots and a < val / slots * .2: break
            if slots: cash -= a
            pos[j] = (t, D.O[t, j], a, t - 1); sell(j)
        for j, got in sold: pos.pop(j); cash += got if slots else 0
        eq.append(cash + sum(a * D.F[t, j] / bp for j, (e, bp, a, s) in pos.items()))
    return done, pos, eq


def summary(x):
    if not len(x): return {"n": 0}
    top = x.groupby("code").net.sum().nlargest(5).index; r = x[~x.code.isin(top)].net
    return {"n": len(x), "win": round(float((x.net > 0).mean()), 4), "mean": round(float(x.net.mean()), 5), "ex_top5": round(float(r.mean()), 5) if len(r) else None,
            "excess": round(float(x.excess.mean()), 5) if x.excess.notna().any() else None, "late": int(x.late.sum())}


def daily(a):
    now = datetime.now(KST); led = Path(a.ledger); (led / "signals").mkdir(parents=True, exist_ok=True)
    df = panel.load_marcap(Path(a.marcap_dir)); rows = df[df.Date == df.Date.max()].Market.value_counts(); D = Day(panel.build(df)); T = len(D.dates); last = str(D.dates[-1])
    print(f"KRX file to {last}: {T} rows, {int(D.U[-1].sum())} KOSDAQ stocks in the universe")
    if min(rows.get("KOSPI", 0), rows.get("KOSDAQ", 0)) < 700 or T < 290: raise SystemExit("the KRX file looks incomplete")
    t0 = int(np.searchsorted(D.dates, np.datetime64(a.start)))
    col = {c: j for j, c in enumerate(D.codes)}; picks, meta, bad = {}, {}, []
    for t in range(t0, T):
        d = str(D.dates[t]); p = led / "signals" / f"{d}.json"; s = D.signals(t)
        if not p.exists(): p.write_text(json.dumps({"date": d, "made_at": now.isoformat(timespec="seconds"), "universe": int(D.U[t].sum()), "signals": s}, ensure_ascii=False, indent=1) + "\n")
        z = json.loads(p.read_text())
        if sorted(q["code"] for q in z["signals"]) != sorted(q["code"] for q in s): bad.append(d)
        picks[t] = [col[q["code"]] for q in z["signals"] if q["code"] in col]; nxt = D.dates[t + 1] if t + 1 < T else None
        made = datetime.fromisoformat(z["made_at"])
        meta[t] = (z, bool(nxt is not None and made >= datetime.fromisoformat(f"{nxt}T09:00:00+09:00")))
    base = {}
    if t0 < T:
        for b, (_, tp, sl, name) in BOOKS.items():
            r = np.where(D.U, outcomes(D, tp, sl), np.nan); base[b] = np.nanmean(r, 1)
    out = {"start": a.start, "as_of": last, "updated": now.isoformat(timespec="minutes"), "signal_days": T - t0, "signals": sum(len(m[0]["signals"]) for m in meta.values()),
           "late_days": [str(D.dates[t]) for t, m in meta.items() if m[1]], "changed_days": bad, "latest_signals": meta[T - 1][0]["signals"] if t0 < T else [], "books": {}}
    trades = []
    for b, (title, tp, sl, _) in BOOKS.items():
        res = {"rule": title}
        for kind, slots in (("signals", None), ("account", SLOTS)):
            done, pos, eq = replay(D, picks, t0, tp, sl, slots) if t0 < T else ([], {}, [])
            rows = [{"book": b, "kind": kind, "code": D.codes[q["j"]], "name": D.names[q["j"]], "signal": str(D.dates[q["s"]]), "buy": str(D.dates[q["e"]]), "sell": str(D.dates[q["x"]]), "why": q["why"],
                     "net": round(q["net"], 5), "excess": round(q["net"] - base[b][q["s"]], 5) if np.isfinite(base[b][q["s"]]) else None, "late": meta[q["s"]][1]} for q in done]
            trades += rows; x = pd.DataFrame(rows, columns=["code", "net", "excess", "late"]); x["excess"] = x["excess"].astype(float); res[kind] = summary(x)
            if slots:
                q = pd.Series([1.] + eq); res[kind].update({"return": round(float(q.iloc[-1] - 1), 5), "mdd": round(float((q / q.cummax() - 1).min()), 5)})
                res["open"] = [{"code": str(D.codes[j]), "name": str(D.names[j]), "buy": str(D.dates[e]), "days": T - e, "now": round(float(D.F[-1, j] / bp - 1), 4)} for j, (e, bp, _, s) in pos.items()]
        out["books"][b] = res
    if t0 < T: missed = [q for q in range(t0 + 1, T) for j in picks[q - 1] if not np.isfinite(D.O[q, j])]; out["not_bought"] = len(missed)
    (led / "latest.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    with open(led / "trades.csv", "w", newline="") as f:
        w = csv.DictWriter(f, ["book", "kind", "code", "name", "signal", "buy", "sell", "why", "net", "excess", "late"]); w.writeheader(); w.writerows(trades)
    (led / "report.md").write_text(report(out)); print(report(out))


def outcomes(D, tp, sl):
    """combo_lab's outcome of buying any stock the next open, used for the same-day average. Unripe days stay empty."""
    keep, cl.EXITS = cl.EXITS, {"x": (tp, sl, HOLD)}
    try: return cl.outcomes(D.o, D.h, D.l, D.c, D.cost)["x"]
    finally: cl.EXITS = keep


def report(z):
    p = lambda v: "-" if v is None else f"{v:+.2%}"
    L = ["# 코스닥 과매도 반등 모의투자", "", f"- 자료 기준일 {z['as_of']}, 갱신 {z['updated']}", f"- 첫 신호일 {z['start']}, 신호일 {z['signal_days']}일, 신호 {z['signals']}건, 개장 뒤 기록된 날 {len(z['late_days'])}, 자료가 바뀐 날 {len(z['changed_days'])}", "",
         "## 다음 개장 때 살 종목", "", *([f"- {s['name']} ({s['code']}) RSI {s['rsi']}" for s in z["latest_signals"]] or ["- 없음"]), "",
         "## 성적 (비용 뺀 값)", "", "| 매도 방식 | 닫힌 거래 | 승률 | 거래당 평균 | 같은 날 평균 대비 | 계좌 수익 | 최대 낙폭 | 보유 |", "|---|---|---|---|---|---|---|---|"]
    for b in z["books"].values():
        s, c = b["signals"], b["account"]; L.append(f"| {b['rule']} | {s['n']} | {'-' if not s['n'] else format(s['win'], '.1%')} | {p(s.get('mean'))} | {p(s.get('excess'))} | {p(c['return'])} | {p(c['mdd'])} | {len(b['open'])} |")
    for b in z["books"].values():
        L += ["", f"## 보유: {b['rule']}", "", *([f"- {q['name']} ({q['code']}) {q['buy']} 매수, {q['days']}일째, {q['now']:+.1%}" for q in b["open"]] or ["- 없음"])]
    return "\n".join(L + ["", "실제 주문이 아닌 기록입니다. 규칙과 판정 기준: docs/redesign-2026-12/combo/PAPER.md", ""])


def wait_krx(until="09:20"):
    """Hold until the exchange has published the last weekday (about 08:00-08:35 KST the next morning)."""
    import time
    from krx_history import MARKETS, day_rows
    from swing_engine import krx
    now = lambda: datetime.now(KST); d = now().date() - timedelta(days=1)
    while d.weekday() > 4: d -= timedelta(days=1)
    while True:
        try: n = {m: len(day_rows(m, d.strftime("%Y%m%d"), krx.api_key(), None, .2)) for m in MARKETS}
        except krx.KRXError as e: n = {}; print("KRX:", e, flush=True)
        if n and min(n.values()) >= 700: print(f"{d} is published {n} at {now():%H:%M} KST"); return
        if f"{now():%H:%M}" >= until: print(f"{d}: nothing published by {now():%H:%M} KST (a holiday, or late)"); return
        time.sleep(90)


def check(path):
    """The engine on the closed 2015-2024 panel, and the same signals from a 300-day window as from ten years."""
    P = panel.load(path); D = Day(P); T = len(D.dates); assert str(D.dates[-1]) <= "2024-06-28"
    t0 = int(np.searchsorted(D.dates, np.datetime64("2015-01-01"))); picks = {t: sorted(np.flatnonzero(D.sig[t]), key=lambda j: D.rsi[t, j]) for t in range(t0, T)}
    for b, (n, tp, sl, _) in BOOKS.items():
        for slots in (None, SLOTS):
            q, pos, eq = replay(D, picks, t0, tp, sl, slots); r = np.array([x["net"] for x in q]); e = pd.Series(eq)
            print(b, "account" if slots else "signals", f"n {len(r)} win {(r > 0).mean():.4f} mean {r.mean():+.5f}", f"CAGR {(e.iloc[-1] / e.iloc[0]) ** (252 / len(e)) - 1:+.4f} MDD {(e / e.cummax() - 1).min():.4f}" if slots else "")
    diff = tot = 0
    for t in [t for t in range(t0 + 300, T) if picks[t]][::15]:
        W = Day(panel.truncate(P, t, 300)); x, y = {s["code"] for s in W.signals(-1)}, {s["code"] for s in D.signals(t)}; diff += len(x ^ y); tot += len(y)
    print(f"300-day window against the full history: {diff} different of {tot} signals")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--marcap-dir"); ap.add_argument("--ledger"); ap.add_argument("--start", default=START); ap.add_argument("--check"); ap.add_argument("--wait-krx", action="store_true"); a = ap.parse_args()
    check(a.check) if a.check else wait_krx() if a.wait_krx else daily(a)
