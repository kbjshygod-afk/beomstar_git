"""Slot decisions of the kis-ws workflow (.github/workflows/kis-ws.yml), kept here so they are tested.

    python3 trading/tools/kis_ws_slot.py slot      # env EVENT, CRON, SLOT_IN, ALERT_IN -> slot, kst, state
    python3 trading/tools/kis_ws_slot.py decide    # env EVENT, SLOT, HIT               -> run
    python3 trading/tools/kis_ws_slot.py minutes am|pm   # prints the whole minutes left in the slot

`slot` and `decide` append their results to $GITHUB_OUTPUT. Standard library only: the workflow calls
this with the runner's own python3, before any setup.

A slot run listens only when it starts on a weekday inside its own window. GitHub's schedule has
started the backup runs 9-19 hours late in this repository: on 2026-12-10 and 12-11 the pm backup of
the day before started after midnight (01:25 and 02:57 KST), took itself for that day's pm slot,
listened to a closed market for 5.7 hours and saved the slot's "done" marker, so the real 12:05 start
found the marker and stopped. A run that starts before its window now ends at once and saves nothing.
"""
import os
import sys
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))              # Korea has no daylight saving time
SLOTS = {"am": (8 * 60 + 50, 12 * 60),          # minutes after midnight KST: [start, end)
         "pm": (12 * 60 + 5, 15 * 60 + 35)}
AM_CRON = "50 23 * * 0-4"                       # the am backup schedule; any other schedule is pm
EARLY_GRACE = 5                                 # a start up to this many minutes before the window still listens
MAX_MINUTES = 340                               # one job may listen this long at most
MIN_MINUTES = 2                                 # less than this left: the slot is over
SMOKE_QUIET = (8 * 60 + 45, 15 * 60 + 40)       # weekdays: no push smoke run (KIS allows one session per key)


def resolve_slot(event: str, cron: str, slot_in: str) -> str:
    """'am', 'pm' or '' (a manual test or a push smoke run)."""
    if event == "schedule":
        return "am" if cron == AM_CRON else "pm"
    if slot_in in ("", "am", "pm"):
        return slot_in
    raise ValueError("slot must be am, pm or empty")


def minutes_left(slot: str, now: datetime) -> int:
    """Whole minutes from `now` (KST) to the end of the slot, at most MAX_MINUTES; may be negative."""
    seconds = SLOTS[slot][1] * 60 - (now.hour * 3600 + now.minute * 60 + now.second)
    return min(seconds // 60, MAX_MINUTES)


def decide(event: str, slot: str, now: datetime, marker_hit: bool) -> tuple[bool, str]:
    """(listen?, reason when not). `now` is the KST time at which the job runs this step, so a run
    that waited in the concurrency group is judged by when it really starts."""
    minute, weekday = now.hour * 60 + now.minute, now.isoweekday() <= 5
    if not slot:
        if event == "push" and weekday and SMOKE_QUIET[0] <= minute <= SMOKE_QUIET[1]:
            return False, "KRX session hours: smoke run skipped so it cannot take the app key from the daily listener"
        return True, ""
    if not weekday:
        return False, f"slot {slot}: no KRX session at the weekend; nothing to do"
    if minute < SLOTS[slot][0] - EARLY_GRACE:
        return False, (f"slot {slot} has not begun (a late backup schedule of an earlier day, or an early start); "
                       "not listening and not marking the slot, so the on-time start covers it")
    if marker_hit:
        return False, f"slot {slot} was already covered today by another run; nothing to do"
    if minutes_left(slot, now) < MIN_MINUTES:
        return False, f"slot {slot} is over (started too late); nothing to do"
    return True, ""


def _output(**values) -> None:
    lines = "".join(f"{k}={v}\n" for k, v in values.items())
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(lines)
    print(lines, end="")


def main(argv=None, now: datetime | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    now = now or datetime.now(KST)
    env = os.environ.get
    if argv[:1] == ["slot"]:
        try:
            slot = resolve_slot(env("EVENT", ""), env("CRON", ""), env("SLOT_IN", ""))
        except ValueError as e:
            print(f"::error::{e}")
            return 2
        # Alerts already sent today are shared by the slot runs and by manual tests that alert.
        state = bool(slot) or (env("EVENT") == "workflow_dispatch" and env("ALERT_IN") == "true")
        _output(slot=slot, kst=now.strftime("%Y-%m-%d"), state=str(state).lower())
        return 0
    if argv[:1] == ["decide"]:
        run, reason = decide(env("EVENT", ""), env("SLOT", ""), now, env("HIT") == "true")
        if reason:
            print(f"::notice::{reason}")
        _output(run=str(run).lower())
        return 0
    if len(argv) == 2 and argv[0] == "minutes" and argv[1] in SLOTS:
        print(minutes_left(argv[1], now))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
