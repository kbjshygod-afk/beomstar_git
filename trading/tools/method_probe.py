"""How far back can each data source for the seven-method plan be read? Prints counts and date ranges only.
Run by .github/workflows/method-probe.yml. Research only."""
import collections
import io
import os
import re
import sys
import time
import zipfile
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
KEY = os.environ.get("DART_API_KEY", "")
S = requests.Session()


def safe(name, fn):
    print(f"\n== {name}", flush=True)
    try:
        fn()
    except Exception as e:                                   # a key must never reach the log
        print("ERROR", type(e).__name__, str(e).replace(KEY or "\0", "***")[:200])


def dart(path, **kw):
    r = S.get(f"https://opendart.fss.or.kr/api/{path}", params={"crtfc_key": KEY, **kw}, timeout=40)
    r.raise_for_status()
    return r


def dart_list():
    pat = {"잠정실적": r"영업\(잠정\)실적", "손익구조변동": r"매출액또는손익구조", "자기주식취득": r"자기주식취득", "무상증자": r"무상증자", "단일판매공급": r"단일판매"}
    first = None
    for y in (2010, 2013, 2015, 2018, 2021, 2024):
        n, page, tot = collections.Counter(), 1, 1
        calls = 0
        for ty in ("I", "B"):
            page = 1
            while True:
                j = dart("list.json", bgn_de=f"{y}0501", end_de=f"{y}0515", pblntf_ty=ty, page_no=page, page_count=100).json()
                calls += 1
                if j.get("status") != "000":
                    print(y, ty, j.get("status"), j.get("message")); break
                for x in j["list"]:
                    if x["corp_cls"] in "YK":
                        n[ty] += 1
                        for k, p in pat.items():
                            if re.search(p, x["report_nm"]):
                                n[k] += 1
                                if k == "잠정실적" and y in (2015, 2021) and first is None:
                                    first = x
                if page >= int(j["total_page"]):
                    break
                page += 1; time.sleep(.1)
        print(y, "05-01..15 calls", calls, dict(n), flush=True)
    if first:
        z = zipfile.ZipFile(io.BytesIO(dart("document.xml", rcept_no=first["rcept_no"]).content))
        raw = z.read(z.namelist()[0]); t = raw.decode("utf-8", "ignore") if b"utf-8" in raw[:200].lower() else raw.decode("cp949", "ignore")
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
        print("sample document:", first["rcept_dt"], first["report_nm"], "|", t[:900])


def dart_accounts():
    for y in (2013, 2015, 2016, 2019):
        for c, n in (("11013", "Q1"), ("11011", "annual")):
            j = dart("fnlttSinglAcnt.json", corp_code="00126380", bsns_year=str(y), reprt_code=c).json()
            print(y, n, j.get("status"), len(j.get("list", [])))


def etfs():
    import yfinance as yf
    for t in ("069500.KS", "229200.KS", "251340.KS", "132030.KS", "148070.KS", "114260.KS", "261240.KS", "360750.KS", "SPY", "QQQ", "TLT", "IEF", "GLD", "DBC", "EFA", "BTC-USD"):
        d = yf.download(t, start="2000-01-01", end="2024-06-29", progress=False, auto_adjust=False)
        print(t, len(d), d.index[0].date() if len(d) else None, d.index[-1].date() if len(d) else None, "zero-volume days", int((d["Volume"].to_numpy() == 0).sum()) if len(d) else "")
        time.sleep(.5)


def krx_services():
    k = os.environ.get("KRX_API_KEY", "")
    for s in ("etp/etf_bydd_trd", "sto/stk_isu_base_info", "sto/ksq_isu_base_info", "idx/kosdaq_dd_trd"):
        for d in ("20120104", "20200106"):
            r = S.get(f"https://data-dbg.krx.co.kr/svc/apis/{s}", params={"basDd": d}, headers={"AUTH_KEY": k}, timeout=40)
            j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
            print(s, d, r.status_code, len(j.get("OutBlock_1", [])), list((j.get("OutBlock_1") or [{}])[0])[:12])


safe("DART filings", dart_list)
safe("DART accounts", dart_accounts)
safe("ETF prices", etfs)
safe("KRX services", krx_services)
