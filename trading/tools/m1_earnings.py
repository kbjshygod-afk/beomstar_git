"""Method 1 of docs/redesign-2026-12/methods: buy the open after a strong preliminary-earnings filing.
    python tools/m1_earnings.py PANEL earnings.jsonl OUT.json     (--parse stops after the parsing check)"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1])]
import hold_lab as hl  # noqa: E402
from dtlab import panel  # noqa: E402
from m3_filings import trades  # noqa: E402
from m4_trend import report  # noqa: E402


def num(s):
    s = re.sub(r"[\s,]", "", s)
    m = re.fullmatch(r"([-△▲(]?)(\d+(?:\.\d+)?)\)?", s)
    return None if not m else float(m[2]) * (-1 if m[1] else 1)


def months(s):
    """Length in months of a period such as 2016.07.01~2016.09.30; None when it is not written as a range."""
    s = re.sub(r"\d{2,4}\s*년?\s*\d\s*분기", "", s)
    d = re.findall(r"(\d{2,4})\s*[.\-/년]\s*(\d{1,2})", s)
    if "~" in s and len(d) >= 2:
        (y0, m0), (y1, m1) = d[0], d[-1]
        return (int(y1) % 100 - int(y0) % 100) * 12 + int(m1) - int(m0) + 1
    if re.search(r"\d\s*월", s) and "~" not in s: return 1
    if re.fullmatch(r"\(?\s*\d{2,4}\s*년?도?\s*\)?", s): return 12
    return None


def parse(x):
    """(sales, sales a year ago, operating profit, a year ago, stated growth) or a reason."""
    if "자회사" in x["report_nm"]: return "자회사"
    if "월별" in x["report_nm"]: return "월별"
    R = x["rows"]
    h = next((i for i, r in enumerate(R) if any("전년동기실적" in re.sub(r"\s", "", c) for c in r)), None)
    if h is None: return "표 없음"
    c = [re.sub(r"\s", "", v) for v in R[h]]
    cur, ago = next((i for i, v in enumerate(c) if v.startswith("당기실적")), None), c.index(next(v for v in c if "전년동기실적" in v))
    if cur is None: return "표 없음"
    if h + 1 < len(R) and R[h + 1]:
        k = months(R[h + 1][0])
        if k is not None and not 3 <= k <= 4: return "분기 아님"
    v = {}
    for r in R[h + 1:]:
        lab = re.sub(r"\s", "", r[0]) if r else ""
        if lab in ("매출액", "영업이익") and lab not in v and len(r) > ago + 1 and "당해" in r[1]:
            v[lab] = num(r[cur + 1]), num(r[ago + 1]), r[ago + 2] if len(r) > ago + 2 else ""
    if len(v) < 2 or None in v["매출액"][:2] + v["영업이익"][:2]: return "값 없음"
    return *v["매출액"][:2], *v["영업이익"]


def main():
    X = [json.loads(s) for s in open(sys.argv[2])]
    why, ev, agree, last = Counter(), [], [], {}
    for x in sorted(X, key=lambda x: (x["rcept_dt"], "연결" not in x["report_nm"], x["rcept_no"])):
        p = parse(x)
        if isinstance(p, str): why[p] += 1; continue
        s, s0, o, o0, g = p
        m = re.findall(r"-?\d[\d,]*\.\d+|-?\d+(?=\s*%)", g)
        if m and o0 > 0 and o > 0: agree.append(abs(float(m[-1].replace(",", "")) - (o / o0 - 1) * 100) <= max(1, abs(o / o0 - 1)))
        r = x["rcept_dt"]; day = np.datetime64(f"{r[:4]}-{r[4:6]}-{r[6:]}")
        if x["stock_code"] in last and (day - last[x["stock_code"]]).astype(int) < 45: why["같은 분기 재공시"] += 1; continue
        last[x["stock_code"]] = day
        ev.append((str(day), x["stock_code"], s, s0, o, o0))
    print("used", len(ev), "left out", dict(why)); print("stated growth agrees", f"{np.mean(agree):.1%} of {len(agree)}")
    if "--parse" in sys.argv: return
    assert np.mean(agree) >= .95
    P = panel.load(sys.argv[1]); D = hl.Data(P); col = {c: i for i, c in enumerate(P["codes"])}
    assert str(D.dates[-1]) <= "2024-06-28"
    r1 = np.full(D.ac.shape, np.nan); r1[1:] = D.ac[1:] / D.ac[:-1] - 1
    ev = [(d, col[c], s, s0, o, o0) for d, c, s, s0, o, o0 in ev if c in col]
    up = lambda d, n: r1[np.searchsorted(D.dates, np.datetime64(d), side="right") - 1, n] > 0
    res = []
    for X_ in (.3, .5, 1.0):
        sig = [(d, n) for d, n, s, s0, o, o0 in ev if o0 > 0 and o / o0 - 1 >= X_ and s > s0]
        for name, z in (("", sig), (" 당일상승", [e for e in sig if up(*e)])):
            res += [report(f"영업익+{X_:.0%}{name} H{H}", trades(D, z, H)) for H in (5, 20, 40)]
    turn = [(d, n) for d, n, s, s0, o, o0 in ev if o0 <= 0 < o and s > s0]
    print("참고:"); res.append(report("흑자전환 H20", trades(D, turn, 20)))
    json.dump(res, open(sys.argv[3], "w"), ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
    main()
