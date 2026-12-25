"""Date x code panel from KRX's daily all-stock file (tools/krx_history.py layout).

    python -m dtlab.panel --marcap-dir DIR --out PANEL_DIR [--end 2021-12-31]

Every array is [T, N] (T trading days of the exchange, N codes) and holds 0/False where the code has
no row that day. Prices are the exchange's UNADJUSTED prices; `adjf` is the factor that makes them
continuous across corporate actions (price * adjf is comparable over time, volume / adjf likewise).

Fields
  open, high, low, close   unadjusted prices (0 on a halted day except close, which the file carries)
  volume, amount           shares and traded value (KRW)
  marcap, stocks           market cap (KRW) and listed shares
  ref                      the exchange's reference price of the day = close - Changes. On a normal
                           day it is the previous close; on an ex-date (split, bonus or rights issue,
                           capital reduction, ...) the exchange resets it. Daily price limits and
                           every "% from yesterday" quantity are measured from it.
  present                  the code has a row that day
  tradable                 present and open, high, low, volume > 0 (not halted)
  adjf                     product of the adjustment steps of all LATER days (1.0 on the last day);
                           step_t = ref_t / (previous row's close) when it differs from 1 by more
                           than FACTOR_TOLERANCE, else 1. Two exceptions keep real price moves out
                           of the factor: (a) a stock reopened by auction after a halt (ref == open,
                           previous row halted) with an unchanged share count has step 1, so the
                           reopening gap is a return; (b) a market transfer whose reference differs
                           from the previous close only by tick rounding has step 1.
  reopen                   the row reopens a halted stock by auction with a CHANGED share count
                           (spin-off, consolidation ...): the step is kept, i.e. the holder's value
                           is assumed unchanged over the halt, which the file cannot confirm
  market                   1 = KOSPI, 2 = KOSDAQ (0 = no row)
  common                   present, an ordinary share (code ends with 0, first character is not 9,
                           i.e. not a foreign issuer) and the day's name is not a SPAC, REIT or
                           infrastructure fund
  listed_n                 number of rows of the code up to and including the day (rows before the
                           file's first day are not counted)
  seas_n                   number of rows up to and including the day on which the code was an
                           ordinary share AND traded (a SPAC shell's rows do not count)
`end` cuts the file at a date BEFORE anything is computed, so a panel built with --end never
contains information from later days (adjf is then relative to the cut's last day).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

FACTOR_TOLERANCE = 0.002
PRICE_FIELDS = ("open", "high", "low", "close")
SRC = {"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume",
       "amount": "Amount", "marcap": "Marcap", "stocks": "Stocks", "changes": "Changes"}
_REIT = re.compile(r"리츠")
_NOT_REIT = re.compile(r"메리츠")
_FUND = re.compile(r"(맥쿼리인프라|발해인프라|인프라펀드|유전|선박투자|하이골드|니켈|베트남개발|패러랠|맵스리얼티|코크렙|트러스제|\d+호$)")


def name_excluded(name: str) -> bool:
    """SPACs, REITs and listed funds by the day's name (a SPAC that merged trades on under a new name)."""
    if "스팩" in name or "기업인수목적" in name:
        return True
    if _REIT.search(name) and not _NOT_REIT.search(name):
        return True
    return bool(_FUND.search(name))


def load_marcap(marcap_dir: Path, end: str | None = None) -> pd.DataFrame:
    files = sorted(Path(marcap_dir).glob("marcap-*.parquet"))
    if not files:
        raise FileNotFoundError(f"no marcap-*.parquet in {marcap_dir}")
    years = [int(f.stem.split("-")[1]) for f in files]
    if years != list(range(years[0], years[-1] + 1)):
        raise ValueError(f"marcap years are not contiguous: {years}")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df["Date"] = pd.to_datetime(df["Date"])
    if end is not None:
        df = df[df["Date"] <= pd.Timestamp(end)]
    df["Code"] = df["Code"].astype(str).str.zfill(6).str.upper()
    df = df.sort_values(["Date", "Code"]).drop_duplicates(["Date", "Code"], keep="last")
    return df.reset_index(drop=True)


def build(df: pd.DataFrame) -> dict:
    dates = np.sort(df["Date"].unique())
    codes = np.sort(df["Code"].unique())
    ti = np.searchsorted(dates, df["Date"].to_numpy())
    ci = np.searchsorted(codes, df["Code"].to_numpy())
    T, N = len(dates), len(codes)
    out: dict = {"dates": dates.astype("datetime64[D]"), "codes": codes.astype(str)}
    raw = {}
    for dst, src in SRC.items():
        a = np.zeros((T, N), dtype=np.float64)
        a[ti, ci] = np.nan_to_num(pd.to_numeric(df[src], errors="coerce").to_numpy(float))
        raw[dst] = a
    present = np.zeros((T, N), dtype=bool)
    present[ti, ci] = True
    market = np.zeros((T, N), dtype=np.int8)
    mk = df["Market"].map({"KOSPI": 1, "KOSDAQ": 2})
    if mk.isna().any():
        raise ValueError(f"unknown market labels: {sorted(df.loc[mk.isna(), 'Market'].astype(str).unique())}")
    market[ti, ci] = mk.to_numpy(np.int8)
    excl = np.zeros((T, N), dtype=bool)
    names = df["Name"].astype(str)
    uniq = {n: name_excluded(n) for n in names.unique()}
    excl[ti, ci] = names.map(uniq).to_numpy(bool)
    ordinary = np.array([c[-1] == "0" and c[0] != "9" for c in codes])
    common = present & ordinary[None, :] & ~excl

    close = raw["close"]
    ref = np.where(present, close - raw["changes"], 0.0)
    tradable = present & (raw["open"] > 0) & (raw["high"] > 0) & (raw["low"] > 0) & (raw["volume"] > 0)

    # previous ROW's close per code (a halted row still carries the close)
    prev_close = np.zeros((T, N))
    last = np.zeros(N)
    for t in range(T):
        prev_close[t] = last
        p = present[t] & (close[t] > 0)
        last = np.where(p, close[t], last)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where((prev_close > 0) & present & (ref > 0), ref / prev_close, 1.0)
    step = np.where(np.isfinite(r) & (r > 0) & (np.abs(r - 1) > FACTOR_TOLERANCE), r, 1.0)
    # previous row's tradable flag and market, and the share count of the last TRADED row, per code.
    # The file already carries the new share count on the halted rows before a reopening, so the
    # previous row cannot tell whether the share count changed during the halt.
    prev_trad = np.zeros((T, N), bool)
    traded_stocks = np.zeros((T, N))
    prev_mkt = np.zeros((T, N), np.int8)
    lt, ls, lm = np.zeros(N, bool), np.zeros(N), np.zeros(N, np.int8)
    seen = np.zeros(N, bool)
    for t in range(T):
        prev_trad[t], traded_stocks[t], prev_mkt[t] = lt, ls, lm
        p = present[t]
        lt = np.where(p, tradable[t], lt)
        ls = np.where(p & tradable[t], raw["stocks"][t], ls)
        lm = np.where(p, market[t], lm)
        prev_trad[t] |= ~seen                       # a first row is not "after a halt"
        seen |= p
    # (a) reopened by auction after a halt: the gap is a price move, not a corporate action, when the
    # share count is the one of the last traded row; otherwise the holder's result is unknown
    after_halt = present & tradable & ~prev_trad & (step != 1.0) & (ref == raw["open"])
    with np.errstate(divide="ignore", invalid="ignore"):
        same_shares = np.abs(np.where(traded_stocks > 0, raw["stocks"] / traded_stocks, 0.0) - 1.0) <= 0.001
    step = np.where(after_halt & same_shares, 1.0, step)
    reopen = after_halt & ~same_shares
    # (b) market transfer: the reference is the previous close rounded to the new market's tick
    moved = present & (prev_mkt > 0) & (market != prev_mkt) & (np.abs(step - 1.0) <= 0.006)
    step = np.where(moved, 1.0, step)
    # adjf[t] = product of step[s] for s > t
    rev = np.cumprod(step[::-1], axis=0)[::-1]
    adjf = np.ones((T, N))
    adjf[:-1] = rev[1:]

    out.update({k: raw[k] for k in ("open", "high", "low", "close", "volume", "amount", "marcap", "stocks")})
    out.update({"ref": ref, "present": present, "tradable": tradable, "adjf": adjf, "step": step,
                "market": market, "common": common, "reopen": reopen,
                "listed_n": np.cumsum(present, axis=0).astype(np.int32),
                "seas_n": np.cumsum(common & tradable, axis=0).astype(np.int32)})
    last_name = df.drop_duplicates("Code", keep="last").set_index("Code")["Name"]
    out["names"] = np.array([str(last_name.get(c, "")) for c in codes])
    return out


F32 = ("volume", "amount", "marcap", "stocks")


def restrict(panel: dict, keep: np.ndarray) -> dict:
    """Keep only the code columns in the boolean vector `keep`."""
    out = {}
    for k, v in panel.items():
        if k in ("codes", "names"):
            out[k] = v[keep]
        elif getattr(v, "ndim", 0) == 2:
            out[k] = v[:, keep]
        else:
            out[k] = v
    return out


def truncate(panel: dict, t_end: int, keep: int | None = None) -> dict:
    """The panel as it would have been built on day index `t_end` (rows 0..t_end). Adjustment factors
    are rescaled to that day, so nothing in the result depends on later rows. keep: only the last
    `keep` of those rows (faster; rolling windows longer than that are then undefined at the end)."""
    lo = 0 if keep is None else max(0, t_end + 1 - int(keep))
    out = {}
    for k, v in panel.items():
        if k in ("codes", "names"):
            out[k] = v
        elif k == "dates":
            out[k] = v[lo: t_end + 1]
        else:
            out[k] = np.asarray(v[lo: t_end + 1])
    out["adjf"] = out["adjf"] / out["adjf"][-1][None, :]
    return out


def save(panel: dict, path: Path) -> None:
    """One .npy per field in a directory, so several processes can memory-map the same pages."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    for k, v in panel.items():
        a = np.asarray(v)
        if k in F32:
            a = a.astype(np.float32)
        np.save(path / f"{k}.npy", a)


def fingerprint(path: Path | str) -> str:
    """SHA-256 of a saved panel: every .npy file's name and bytes, in name order."""
    import hashlib
    h = hashlib.sha256()
    for f in sorted(Path(path).glob("*.npy")):
        h.update(f.name.encode() + b"\0")
        with f.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 24), b""):
                h.update(chunk)
    return h.hexdigest()


def load(path: Path | str, mmap: bool = True) -> dict:
    path = Path(path)
    out = {}
    for f in sorted(path.glob("*.npy")):
        out[f.stem] = np.load(f, mmap_mode="r" if mmap and f.stem not in ("codes", "names", "dates") else None)
    if not out:
        raise FileNotFoundError(f"no panel in {path}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--marcap-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--end", default=None, help="last date kept (YYYY-MM-DD); later rows are dropped before anything is computed")
    ap.add_argument("--all-codes", action="store_true", help="keep preferred shares, SPACs, REITs and funds (default: only codes that are ever an ordinary share)")
    a = ap.parse_args(argv)
    df = load_marcap(Path(a.marcap_dir), a.end)
    p = build(df)
    if not a.all_codes:
        p = restrict(p, p["common"].any(axis=0))
    save(p, Path(a.out))
    T, N = p["close"].shape
    print(f"{a.out}: {T} days {str(p['dates'][0])}..{str(p['dates'][-1])}, {N} codes, "
          f"rows {int(p['present'].sum()):,}, halted {int((p['present'] & ~p['tradable']).sum()):,}, "
          f"adjustment steps {int((p['step'] != 1).sum()):,}, common rows {int(p['common'].sum()):,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
