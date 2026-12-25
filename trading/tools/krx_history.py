"""KRX's daily all-stock file for every trading day of a range, from the KRX Open API, written as
yearly parquet files in the layout of the FinanceData/marcap dataset (which the point-in-time
research used until it disappeared from GitHub in 2026-12):

    python tools/krx_history.py --start 2014-01-01 --end 2026-12-08 --out DIR [--cache CACHE]

Columns: Code, Name, Market, Date, Open, High, Low, Close, Volume, Amount, Changes, Marcap, Stocks.
`Changes` is the exchange's change against the reference price (CMPPREVDD_PRC), so
tools/krx_delisted_bars.py can rebuild adjusted bars of delisted members exactly as before
(reference = Close - Changes). Every listed stock of the day is in the file, including those that
were delisted later. Days the exchange did not trade come back empty and are skipped.

Needs KRX_API_KEY (repository secret) with the KOSPI and KOSDAQ daily-trade services approved.
Research tooling only: nothing here touches the ledger, the rules or the signals.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from swing_engine import krx  # noqa: E402

MARKETS = {"KOSPI": "STK", "KOSDAQ": "KSQ"}
FIELDS = {"TDD_OPNPRC": "Open", "TDD_HGPRC": "High", "TDD_LWPRC": "Low", "TDD_CLSPRC": "Close",
          "ACC_TRDVOL": "Volume", "ACC_TRDVAL": "Amount", "CMPPREVDD_PRC": "Changes",
          "MKTCAP": "Marcap", "LIST_SHRS": "Stocks"}
COLUMNS = ["Code", "Name", "Market", "Date"] + list(FIELDS.values())


def day_rows(market: str, date: str, key: str, cache: Path | None, pause: float, retries: int = 4) -> list[dict]:
    """The exchange's rows for one market and day; cached when non-empty. Retries network errors."""
    p = cache / market / f"{date}.json" if cache else None
    if p is not None and p.exists():
        return json.loads(p.read_text())
    service = krx.STOCK_SERVICE[market]
    for attempt in range(retries):
        try:
            rows = krx.fetch_rows(service, date, key)
            break
        except krx.KRXError as e:
            if "network" not in str(e) or attempt == retries - 1:
                raise
            time.sleep(5 * (attempt + 1))
    time.sleep(pause)
    if p is not None and rows:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(rows, ensure_ascii=False))
    return rows


def to_frame(market: str, date: str, rows: list[dict]) -> pd.DataFrame:
    out = []
    for r in rows:
        rec = {"Code": krx.short_code(r.get("ISU_CD", "")).upper(), "Name": str(r.get("ISU_NM", "")).strip(),
               "Market": market, "Date": pd.Timestamp(date)}
        for src, dst in FIELDS.items():
            rec[dst] = krx.num(r.get(src))
        out.append(rec)
    return pd.DataFrame(out, columns=COLUMNS)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", required=True, help="YYYY-MM-DD")
    ap.add_argument("--end", required=True, help="YYYY-MM-DD (inclusive)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache", default=None, help="per-day JSON cache, so an interrupted run resumes")
    ap.add_argument("--markets", nargs="*", default=list(MARKETS))
    ap.add_argument("--pause", type=float, default=0.15, help="seconds between calls")
    a = ap.parse_args(argv)
    key = krx.api_key()
    if not key:
        print("KRX_API_KEY is not set", file=sys.stderr)
        return 2
    out, cache = Path(a.out), Path(a.cache) if a.cache else None
    out.mkdir(parents=True, exist_ok=True)
    days = pd.bdate_range(a.start, a.end)
    by_year: dict[int, list] = {}
    calls = empty = 0
    t0 = time.time()
    for n, d in enumerate(days):
        ds = d.strftime("%Y%m%d")
        for m in a.markets:
            rows = day_rows(m, ds, key, cache, a.pause)
            calls += 1
            if not rows:
                empty += 1
                continue
            by_year.setdefault(d.year, []).append(to_frame(m, ds, rows))
        if n % 250 == 0:
            print(f"{ds}: {n + 1}/{len(days)} days, {calls} calls, {empty} empty, {time.time() - t0:.0f}s", flush=True)
    for y, parts in sorted(by_year.items()):
        df = pd.concat(parts, ignore_index=True).sort_values(["Date", "Market", "Code"])
        df.to_parquet(out / f"marcap-{y}.parquet", index=False, compression="zstd")
        print(f"marcap-{y}.parquet: {len(df):,} rows, {df['Date'].nunique()} days, {df['Code'].nunique()} codes")
    print(f"done: {calls} calls, {empty} empty (holidays), {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
