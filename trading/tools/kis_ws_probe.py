"""Listen to KIS real-time trades for the held symbols on the owner's Mac (checklist 2.5).

    python tools/kis_ws_probe.py [--minutes 60] [--symbols 425420,093320] [--venue J|NX|UN]
                                 [--env-file ~/.config/beomstar/kis.env] [--out ~/beomstar/kis_ws]

Without --symbols the held symbols (and their stop prices) of the Korean ledgers are read from
paper/latest.json on origin/paper-trading (the repository must be a clone with that remote).
Writes <out>/ticks_<date>.jsonl (every trade) and <out>/summary_<date>.json, prints a summary
every 5 minutes and at the end. With stop prices known (held symbols from the ledger) it also
raises a stop-proximity alert (checklist 2.6): a macOS notification and, when `gh` is logged in,
a comment on the GitHub issue "한국장 손절 근접 알림" — once per symbol and level (near / hit) per
session, logged to <out>/alerts_<date>.jsonl. Needs `pip install websocket-client`. Listening
only: no orders.
Market hours: KRX 09:00-15:30 KST (venue J); NXT 08:00-20:00 (NX); UN = both.
KIS allows one WebSocket session per app key: a second listener is refused ("ALREADY IN USE
appkey") and exits with status 4 without retrying.
On GitHub Actions (kis-ws workflow, weekdays in two runs) --state-file carries the alerts already
sent that KST day from the morning run to the afternoon run, and --none-ok makes "nothing held"
a normal, successful run.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from swing_engine import kis_ws  # noqa: E402
from swing_engine.kis import KST, KISError  # noqa: E402

KR_MARKETS = ("KOSPI", "KOSDAQ", "KOSDAQ_V2")
NO_TRADES = 3       # exit status: the listening window completed and no trade arrived (holiday, off-hours)
APPROVAL_WAITS = (10, 20, 30, 60)   # seconds between approval attempts; the last one repeats
APPROVAL_BUDGET = 600               # seconds after which the run gives up (red) and the keeper starts another
KEY_IN_USE = 4      # exit status: KIS refused the session because another listener holds this app key


def held_from_ledger(repo: Path, ref: str = "origin/paper-trading") -> dict | None:
    """{code: stop_price} of the Korean ledgers' open positions; None when the ledger could not be
    read (so a read failure is never mistaken for "nothing held")."""
    subprocess.run(["git", "-C", str(repo), "fetch", "-q", "origin", "paper-trading"], capture_output=True)
    r = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:paper/latest.json"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    out = {}
    for m, e in json.loads(r.stdout).get("markets", {}).items():
        if m in KR_MARKETS:
            for p in e.get("positions") or []:
                out[p["symbol"].split(".")[0]] = p.get("stop_price")
    return out


def approval_is_retryable(error: Exception) -> bool:
    """Whether asking again can help: no answer, a server-side error, or KIS's one-request-a-minute
    limit (EGW00133). A refused key or secret is final."""
    text = str(error)
    m = re.search(r"approval: HTTP (\d{3})", text)
    if m:
        return m.group(1)[0] == "5" or m.group(1) == "429" or "EGW00133" in text
    return text.startswith("approval: network")


def approval_with_retry(cred: dict, deadline: float) -> str:
    """The approval key, asking again while KIS does not answer (2026-12-28: four runs ended on one
    timeout each and the stops were unwatched until the keeper's next start). Gives up, raising the
    last error, after APPROVAL_BUDGET seconds or when the next attempt would start after `deadline`."""
    give_up = min(deadline, time.monotonic() + APPROVAL_BUDGET)
    attempt = 0
    while True:
        attempt += 1
        try:
            return kis_ws.approval_key(cred)
        except KISError as e:
            wait = APPROVAL_WAITS[min(attempt, len(APPROVAL_WAITS)) - 1]
            if not approval_is_retryable(e) or time.monotonic() + wait >= give_up:
                raise
            print(f"approval attempt {attempt} failed ({e}); next in {wait} s")
            time.sleep(wait)


def deliver_alert(text: str, issue_title: str) -> bool:
    """macOS notification; and a comment on the GitHub issue when `gh` is installed and logged in.
    Returns whether the issue comment was posted (True when no issue is configured). Failures are
    printed, never raised: the listener keeps running."""
    if sys.platform == "darwin":
        try:
            subprocess.run(["osascript", "-e", f'display notification {json.dumps(text)} with title "스윙 손절 근접"'],
                           capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as e:
            print(f"  (notification failed: {e})")
    if not issue_title:
        return True
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from signal_alert import post_github_issue
        n = post_github_issue(issue_title, text + "\n\n_장중 실시간 알림 (tools/kis_ws_probe.py). 주문 아님._", "한국장")
        print(f"  (commented on issue #{n})")
        return True
    except Exception as e:                                       # noqa: BLE001 - gh missing / not logged in
        print(f"  (issue comment failed: {str(e)[:160]})")
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--symbols", default=None, help="comma-separated 6-digit codes (default: held symbols)")
    ap.add_argument("--venue", default="J", choices=sorted(kis_ws.TR_ID))
    ap.add_argument("--env-file", default=os.path.expanduser("~/.config/beomstar/kis.env"))
    ap.add_argument("--out", default=os.path.expanduser("~/beomstar/kis_ws"))
    ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--report-every", type=float, default=300, help="seconds between interim summaries")
    ap.add_argument("--near-pct", type=float, default=kis_ws.NEAR_PCT, help="'near' = within this %% above the stop")
    ap.add_argument("--no-alert", action="store_true", help="record only, no notifications or issue comments")
    ap.add_argument("--github-issue", default="한국장 손절 근접 알림", help="issue title for alert comments ('' = none)")
    ap.add_argument("--state-file", default=None, help="alerts already sent today (shared between runs of one day)")
    ap.add_argument("--none-ok", action="store_true", help="exit 0 when the ledger holds no Korean symbol")
    a = ap.parse_args(argv)
    try:
        import websocket  # websocket-client
    except ImportError:
        print("pip install websocket-client", file=sys.stderr)
        return 2
    try:
        cred = kis_ws.env_file_credentials(a.env_file)
    except KISError as e:
        print(e, file=sys.stderr)
        return 2
    if cred is None:
        print(f"KIS_APP_KEY / KIS_APP_SECRET not set (env or {a.env_file})", file=sys.stderr)
        return 2
    if a.symbols:
        stops = {c.strip().split(".")[0]: None for c in a.symbols.split(",") if c.strip()}
    else:
        stops = held_from_ledger(Path(a.repo))
        if stops is None:
            print("could not read paper/latest.json from origin/paper-trading", file=sys.stderr)
            return 2
        if not stops:
            if a.none_ok:
                print("RESULT: no held Korean symbols in the ledger; nothing to watch")
                return 0
            print("no held Korean symbols in the ledger; pass --symbols", file=sys.stderr)
            return 2
    codes = sorted(stops)[:kis_ws.MAX_SUBSCRIPTIONS]
    print(f"KIS WebSocket probe · env {cred['env']} · venue {a.venue} ({kis_ws.TR_ID[a.venue]}) · "
          f"{len(codes)} symbols {codes} · {a.minutes:g} min · key length {len(cred['key'])} (never printed)")
    deadline = time.monotonic() + a.minutes * 60      # set before the approval: retries must not move the end
    try:
        key = approval_with_retry(cred, deadline)
    except KISError as e:
        print("APPROVAL FAILED:", e)
        return 1
    print(f"approval key ok (length {len(key)})")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    day = datetime.now(KST).strftime("%Y-%m-%d")
    log = open(out / f"ticks_{day}.jsonl", "a", encoding="utf-8")
    rec = kis_ws.Recorder(stops=stops)
    watcher = kis_ws.StopWatcher(stops, a.near_pct)
    delivered = set()                   # alerts actually posted today; only these are carried to the next run
    if a.state_file:
        delivered = kis_ws.load_fired(a.state_file, day)
        watcher.fired = set(delivered)
        if delivered:
            print(f"already alerted today: {sorted(delivered)}")
    alerts = open(out / f"alerts_{day}.jsonl", "a", encoding="utf-8")
    next_report = time.monotonic() + a.report_every
    reconnects = 0
    ended_early = key_in_use = False
    while time.monotonic() < deadline:
        try:
            ws = websocket.create_connection(kis_ws.WS_URL[cred["env"]], timeout=30)
            for c in codes:
                ws.send(kis_ws.subscribe_message(key, c, a.venue))
            while time.monotonic() < deadline:
                try:
                    text = ws.recv()
                except websocket.WebSocketTimeoutException:
                    continue
                kind, payload = rec.on_frame(text)
                if kind == "control":
                    if kis_ws.is_pingpong(payload):
                        ws.send(text)                              # echo the ping back
                    else:
                        trk, rt, msg = kis_ws.ack_status(payload)
                        if rt is not None:
                            print(f"  ack {trk}: rt_cd {rt} {msg}")
                        if "ALREADY IN USE" in str(msg).upper():
                            # KIS allows one WebSocket session per app key (seen 2026-11-13). Retrying
                            # only knocks on the session that holds it, so stop at once.
                            key_in_use = True
                            break
                elif kind == "ticks":
                    for t in payload:
                        log.write(json.dumps({"ts": datetime.now().isoformat(timespec="seconds"), **t}, ensure_ascii=False) + "\n")
                        for ev in watcher.check(t["code"], t.get("price")):
                            ev["ts"] = datetime.now().isoformat(timespec="seconds")
                            alerts.write(json.dumps(ev, ensure_ascii=False) + "\n")
                            alerts.flush()
                            text_ev = kis_ws.alert_text(ev)
                            print(f"[{datetime.now():%H:%M:%S}] ALERT {text_ev}")
                            if not a.no_alert and deliver_alert(text_ev, a.github_issue):
                                delivered.add((ev["code"], ev["level"]))
                                if a.state_file:
                                    kis_ws.save_fired(a.state_file, day, delivered)
                    log.flush()
                elif kind == "other":
                    print(f"  ? {text[:120]}")
                if time.monotonic() >= next_report:
                    print(f"[{datetime.now():%H:%M:%S}] {rec.summary_text()}")
                    next_report = time.monotonic() + a.report_every
            ws.close()
            if key_in_use:
                break
        except (OSError, websocket.WebSocketException) as e:
            reconnects += 1
            print(f"socket error ({e}); reconnect {reconnects}")
            if reconnects > 5:
                ended_early = True
                break
            time.sleep(5)
    log.close()
    alerts.close()
    sm = rec.summary()
    sm["alerts"] = sorted(f"{c}:{lv}" for c, lv in watcher.fired)
    sm["reconnects"], sm["venue"], sm["env"], sm["minutes"] = reconnects, a.venue, cred["env"], a.minutes
    (out / f"summary_{day}.json").write_text(json.dumps(sm, ensure_ascii=False, indent=1))
    print("\nRESULT:", rec.summary_text())
    print(f"files: {out / f'ticks_{day}.jsonl'} · {out / f'summary_{day}.json'} (send the summary, never the env file)")
    if key_in_use:
        print("KEY IN USE: another listener already holds this KIS app key (one session per key); nothing was heard")
        return KEY_IN_USE
    if ended_early:
        print("ENDED EARLY: too many socket errors before the listening window ended")
        return 1
    if not rec.stats:
        print(f"COMPLETED WITHOUT TRADES: the full {a.minutes:g}-minute window ran and no trade arrived "
              "(outside the session or a holiday)")
        return NO_TRADES
    return 0


if __name__ == "__main__":
    sys.exit(main())
