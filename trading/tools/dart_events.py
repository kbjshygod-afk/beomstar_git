"""DART filings for methods 1 and 3 of docs/redesign-2026-12/methods/PLAN.md.
    python tools/dart_events.py --start 2015-01 --end 2024-06 --members A.csv.gz B.csv.gz --out DIR [--max-calls N]
list.jsonl: every exchange notice / material report of a listed company whose name matches WANT.
earnings.jsonl: table rows of each preliminary-earnings filing by a company that was in the membership files in
the month of the filing. Both files are appended to, so a run that hits the call limit is resumed by the next."""
import argparse
import io
import json
import os
import re
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
import requests

WANT = re.compile(r"영업\(잠정\)실적|매출액또는손익구조|자기주식취득|무상증자|유상증자|단일판매|현금ㆍ현물배당|주식소각|전환사채|최대주주변경")
LABEL = re.compile(r"매출액|영업이익|당기순이익|구\s*분|단위")
KEY = os.environ.get("DART_API_KEY", "")
calls, lock = 0, threading.Lock()


class Limit(Exception):
    pass


def get(path, cap, **kw):
    global calls
    for k in range(4):
        with lock:
            if calls >= cap:
                raise Limit
            calls += 1
        try:
            r = requests.get(f"https://opendart.fss.or.kr/api/{path}", params={"crtfc_key": KEY, **kw}, timeout=60)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass                                          # the message would hold the key
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"{path} failed after 4 tries")


class Rows(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows, self.row, self.cell = [], None, None

    def handle_starttag(self, t, a):
        if t == "tr": self.row = []
        elif t in ("td", "th") and self.row is not None: self.cell = []

    def handle_data(self, d):
        if self.cell is not None: self.cell.append(d)

    def handle_endtag(self, t):
        if t in ("td", "th") and self.cell is not None:
            self.row.append(re.sub(r"\s+", " ", "".join(self.cell)).strip()); self.cell = None
        elif t == "tr" and self.row is not None:
            self.rows.append(self.row); self.row = None


def table(raw):
    for enc in ("utf-8", "cp949"):
        try:
            t = raw.decode(enc); break
        except UnicodeDecodeError:
            t = raw.decode("utf-8", "replace")
    p = Rows(); p.feed(t)
    out, last = [], 0
    for i, r in enumerate(p.rows):
        if any(LABEL.search(c) for c in r[:2]): last = i
        if any(LABEL.search(c) for c in r[:2]) or (last and i - last <= 1): out.append(r[:12])
    return out[:40]


def read(p):
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def main():
    ap = argparse.ArgumentParser()
    for a in ("--start", "--end", "--out"): ap.add_argument(a, required=True)
    ap.add_argument("--members", nargs="+", required=True); ap.add_argument("--max-calls", type=int, default=16000)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    mem = {}
    for f in a.members:
        m = pd.read_csv(f); m.columns = ["date", "codes"]
        for mo, g in m.groupby(m["date"].str[:7]): mem.setdefault(mo, set()).update(",".join(g["codes"]).split(","))
    rows, done = read(out / "list.jsonl"), set((out / "months.txt").read_text().split()) if (out / "months.txt").exists() else set()
    capped = False
    try:
        for mo in map(str, pd.period_range(a.start, a.end, freq="M")):
            if mo in done: continue
            e, got = pd.Period(mo).end_time.strftime("%Y%m%d"), {}
            for ty in ("I", "B"):
                page = 1
                while True:
                    j = get("list.json", a.max_calls, bgn_de=mo.replace("-", "") + "01", end_de=e, pblntf_ty=ty, page_no=page, page_count=100).json()
                    if j["status"] == "013": break
                    if j["status"] != "000": raise RuntimeError(f"{mo} {ty} {j['status']} {j.get('message')}")
                    for x in j["list"]:
                        if x["corp_cls"] in "YK" and x["stock_code"].strip() and WANT.search(x["report_nm"]):
                            got[x["rcept_no"]] = {k: x[k].strip() for k in ("rcept_no", "rcept_dt", "stock_code", "corp_cls", "report_nm")}
                    if page >= int(j["total_page"]): break
                    page += 1
            with open(out / "list.jsonl", "a") as f: f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in got.values())
            with open(out / "months.txt", "a") as f: f.write(mo + "\n")
            rows += got.values()
        have = {x["rcept_no"] for x in read(out / "earnings.jsonl")}
        todo = [x for x in rows if "영업(잠정)실적" in x["report_nm"] and not x["report_nm"].startswith("[") and x["rcept_no"] not in have
                and x["stock_code"] in mem.get(f"{x['rcept_dt'][:4]}-{x['rcept_dt'][4:6]}", ())]
        print("list", len(rows), "calls", calls, "documents to read", len(todo), flush=True)
        with open(out / "earnings.jsonl", "a") as f, ThreadPoolExecutor(4) as ex:
            def one(x):
                try:
                    z = zipfile.ZipFile(io.BytesIO(get("document.xml", a.max_calls, rcept_no=x["rcept_no"]).content))
                    r = table(z.read(z.namelist()[0]))
                except Limit:
                    return False
                except (zipfile.BadZipFile, RuntimeError):
                    return None
                with lock:
                    f.write(json.dumps({**x, "rows": r}, ensure_ascii=False) + "\n")
                return True
            res = list(ex.map(one, todo))
        capped = False in res
        print("read", res.count(True), "unreadable", res.count(None), "left for the next run", res.count(False))
    except Limit:
        capped = True
    print("calls", calls, "CAPPED, run again" if capped else "COMPLETE")


if __name__ == "__main__":
    sys.exit(main())
