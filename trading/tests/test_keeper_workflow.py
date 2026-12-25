"""The swing-paper-keeper loop, run exactly as written in the workflow file with a virtual clock.

The keeper is the heart of the paper ledger (it dispatches every run), so its shell loop is tested
here instead of being trusted: `date`, `sleep` and `gh` are replaced by stubs on PATH, `sleep`
advances the clock, and the script runs under the same `bash -e -o pipefail` GitHub uses.
"""
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[2]
KEEPER = ROOT / ".github" / "workflows" / "swing-paper-keeper.yml"
KIS_WS = ROOT / ".github" / "workflows" / "kis-ws.yml"
KST = ZoneInfo("Asia/Seoul")
REAL_DATE = shutil.which("date")

pytestmark = pytest.mark.skipif(not (shutil.which("bash") and REAL_DATE), reason="needs bash and date")

FAKE_DATE = """#!/bin/bash
for a in "$@"; do if [ "$a" = "-d" ]; then exec {real} "$@"; fi; done
exec {real} -d "@$(cat "$CLOCK")" "$@"
"""
# sleep stub: advances the clock by its argument; once the clock has passed $STATE/fast_after (set by
# tests that have seen what they came for) it advances 15 minutes at a time so the run ends quickly.
FAKE_SLEEP = """#!/bin/bash
now=$(cat "$CLOCK"); step=${1%.*}
if [ -e "$STATE/fast_after" ] && [ "$now" -ge "$(cat "$STATE/fast_after")" ] && [ "$step" -lt 900 ]; then step=900; fi
echo $((now + step)) > "$CLOCK"
"""
# gh stub: logs "<epoch> <args>" and plays the kis-ws slot runs the keeper dispatches.
#   `workflow run kis-ws.yml -f slot=X` starts a run of slot X that stays alive for $STATE/run_lasts
#       seconds (default: for ever); when it ends it leaves the slot's done marker only if
#       $STATE/run_ok exists (a full listen), otherwise nothing (it failed or lost its runner).
#   `api .../actions/caches?key=kis-ws-slot-<day>-X` (the marker): $STATE/marker if present, else
#       whether such a run has ended well; fails when $STATE/api_fail exists.
#   `run list --workflow kis-ws.yml` (runs of slot X queued or running): $STATE/have if present, else
#       whether such a run is alive; fails when $STATE/list_fail exists.
#   `run list --workflow swing-paper-keeper.yml` (waiting keepers): $STATE/keepers (default 0);
#       fails when $STATE/list_fail exists.
#   `workflow run <file>` fails while $STATE/kis_fail (kis-ws.yml) or $STATE/keeper_fail
#       (swing-paper-keeper.yml) holds a count > 0.
FAKE_GH = """#!/bin/bash
now=$(cat "$CLOCK")
echo "$now $*" >> "$STATE/gh.log"
slot=""
case "$*" in *"slot am"*|*"slot=am"*|*"-am "*) slot=am ;; *"slot pm"*|*"slot=pm"*|*"-pm "*) slot=pm ;; esac
ends=$(cat "$STATE/ends_$slot" 2>/dev/null || echo "")
if [ "$1" = "api" ]; then
  [ -e "$STATE/api_fail" ] && { echo "HTTP 502" >&2; exit 1; }
  if [ -e "$STATE/marker" ]; then cat "$STATE/marker"
  elif [ -e "$STATE/run_ok" ] && [ -n "$ends" ] && [ "$now" -ge "$ends" ]; then echo 1
  else echo 0; fi
  exit 0
fi
if [ "$1 $2" = "run list" ]; then
  [ -e "$STATE/list_fail" ] && { echo "gh: unknown flag" >&2; exit 1; }
  if [ "$4" = "swing-paper-keeper.yml" ]; then cat "$STATE/keepers" 2>/dev/null || echo 0
  elif [ -e "$STATE/have" ]; then cat "$STATE/have"
  elif [ -n "$ends" ] && [ "$now" -lt "$ends" ]; then echo 1
  else echo 0; fi
  exit 0
fi
if [ "$1 $2" = "workflow run" ]; then
  f=""
  [ "$3" = "kis-ws.yml" ] && f="$STATE/kis_fail"
  [ "$3" = "swing-paper-keeper.yml" ] && f="$STATE/keeper_fail"
  if [ -n "$f" ] && [ -e "$f" ]; then
    left=$(cat "$f")
    if [ "$left" -gt 0 ]; then echo $((left - 1)) > "$f"; echo "HTTP 502" >&2; exit 1; fi
  fi
  [ "$3" = "kis-ws.yml" ] && echo $((now + $(cat "$STATE/run_lasts" 2>/dev/null || echo 99999999))) > "$STATE/ends_$slot"
fi
exit 0
"""


def _steps():
    return yaml.safe_load(KEEPER.read_text())["jobs"]["keep"]["steps"]


def _step(name_part):
    return next(s for s in _steps() if name_part in s["name"])


def _epoch(text):
    return int(datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=KST).timestamp())


def _run(tmp_path, script, start, env=None, state=None):
    bindir, st = tmp_path / "bin", tmp_path / "state"
    bindir.mkdir(exist_ok=True)
    st.mkdir(exist_ok=True)
    for name, body in (("date", FAKE_DATE.format(real=REAL_DATE)), ("sleep", FAKE_SLEEP), ("gh", FAKE_GH)):
        f = bindir / name
        f.write_text(body)
        f.chmod(0o755)
    (st / "clock").write_text(str(start))
    for k, v in (state or {}).items():
        (st / k).write_text(str(v))
    e = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "CLOCK": str(st / "clock"), "STATE": str(st),
         "GH_REPO": "owner/repo", "GITHUB_RUN_ID": "777", **(env or {})}
    r = subprocess.run(["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", script],
                       env=e, capture_output=True, text=True, timeout=120)
    log = (st / "gh.log").read_text().splitlines() if (st / "gh.log").exists() else []
    calls = [(int(line.split(" ", 1)[0]), line.split(" ", 1)[1]) for line in log]
    return r, calls, int((st / "clock").read_text())


def _of(calls, text):
    return [(t, c) for t, c in calls if text in c]


LOOP = _step("keep the kis-ws slots running")["run"]
HAND_OVER = _step("next keeper is queued")["run"]
AM, PM = "workflow run kis-ws.yml -f slot=am", "workflow run kis-ws.yml -f slot=pm"
NEXT_KEEPER = "workflow run swing-paper-keeper.yml"


def test_a_weekday_keeper_dispatches_the_ledger_three_times_and_both_slots_on_time(tmp_path):
    start = _epoch("2026-11-16 08:00")                              # Monday; runs to 13:45 KST
    r, calls, end = _run(tmp_path, LOOP, start)
    assert r.returncode == 0, r.stderr
    paper = _of(calls, "workflow run swing-paper.yml -f tries=1")
    assert [t - start for t, _ in paper] == [0, 7200, 14400]
    am, pm = _of(calls, AM), _of(calls, PM)
    assert len(am) == 1 and 0 <= am[0][0] - _epoch("2026-11-16 08:50") < 30
    assert len(pm) == 1 and 0 <= pm[0][0] - _epoch("2026-11-16 12:05") < 30
    assert 20700 <= end - start < 20700 + 30                        # ends after 5 h 45 min
    assert "dispatched swing-paper 3/3" in r.stdout and "dispatched kis-ws slot pm" in r.stdout


def test_the_next_keeper_is_queued_first_and_only_once(tmp_path):
    """2026-12-07: a keeper lost its runner before the hand-over at its end and the chain stopped.
    The successor is queued at the start, so it starts whenever and however this run ends."""
    start = _epoch("2026-11-14 08:00")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"fast_after": start + 60})
    assert r.returncode == 0, r.stderr
    assert calls[0] == (start, NEXT_KEEPER)                         # before anything else
    assert len(_of(calls, NEXT_KEEPER)) == 1 and "queued the next keeper" in r.stdout


def test_a_failed_early_hand_over_is_retried_until_it_works(tmp_path):
    start = _epoch("2026-11-14 08:00")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"keeper_fail": 2, "fast_after": start + 300})
    assert r.returncode == 0, r.stderr
    assert [t - start for t, _ in _of(calls, NEXT_KEEPER)] == [0, 30, 60]
    assert r.stdout.count("could not queue the next keeper") == 2
    assert len(_of(calls, "swing-paper.yml -f tries=1")) == 3        # the ledger dispatches do not wait for it


def test_no_slot_is_dispatched_on_a_weekend(tmp_path):
    start = _epoch("2026-11-14 08:00")                              # Saturday
    r, calls, _ = _run(tmp_path, LOOP, start, state={"fast_after": _epoch("2026-11-14 12:40")})
    assert r.returncode == 0, r.stderr
    assert len(_of(calls, "swing-paper.yml -f tries=1")) == 3 and not _of(calls, "kis-ws")


def test_a_slot_that_is_queued_or_running_is_not_dispatched_again(tmp_path):
    start = _epoch("2026-11-16 09:05")                              # a new keeper 15 min into the am slot
    r, calls, _ = _run(tmp_path, LOOP, start, state={"have": 1, "fast_after": _epoch("2026-11-16 09:20")})
    assert r.returncode == 0, r.stderr
    assert not _of(calls, "workflow run kis-ws.yml")
    lists = _of(calls, "run list --workflow kis-ws.yml")
    assert 'kis-ws slot am' in lists[0][1] and lists[1][0] - lists[0][0] == 120      # a look every 2 minutes
    assert r.stdout.count("kis-ws slot am is queued or running") == 1                # said once, not at every look


def test_a_slot_with_todays_marker_is_left_alone(tmp_path):
    start = _epoch("2026-11-16 09:05")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"marker": 1, "fast_after": _epoch("2026-11-16 09:20")})
    assert r.returncode == 0, r.stderr
    assert not _of(calls, "workflow run kis-ws.yml") and not _of(calls, "run list")
    apis = _of(calls, "api ")
    assert [c for _, c in apis] == ["api repos/owner/repo/actions/caches?key=kis-ws-slot-2026-11-16-am --jq .total_count",
                                    "api repos/owner/repo/actions/caches?key=kis-ws-slot-2026-11-16-pm --jq .total_count"]
    assert "kis-ws slot am of 2026-11-16 is done" in r.stdout


def test_a_keeper_that_starts_in_the_middle_of_a_slot_takes_it_over(tmp_path):
    """No run, no marker: the slot is unwatched, whoever should have started it."""
    start = _epoch("2026-11-16 09:21")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"fast_after": _epoch("2026-11-16 09:30")})
    assert r.returncode == 0, r.stderr
    assert [t for t, _ in _of(calls, AM)] == [start]


def test_a_slot_whose_run_ended_early_is_restarted_while_time_remains(tmp_path):
    """2026-12-01: the am run dropped out mid-slot and 2 h 54 min went unwatched. Here every run
    dies after 50 minutes without a marker (08:50 -> 09:40 -> ...); each is replaced at the next look."""
    start = _epoch("2026-11-16 08:49")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"run_lasts": 3000})
    assert r.returncode == 0, r.stderr
    am = [t for t, _ in _of(calls, AM)]
    assert 0 <= am[0] - _epoch("2026-11-16 08:50") < 30
    assert len(am) == 4                                              # 08:50, 09:4x, 10:3x, 11:2x
    assert all(3000 <= b - a <= 3000 + 120 for a, b in zip(am, am[1:]))   # never while one is alive; within one look
    assert all(t < _epoch("2026-11-16 11:55") for t in am)


def test_a_slot_that_was_listened_to_the_end_is_not_restarted(tmp_path):
    start = _epoch("2026-11-16 08:49")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"run_lasts": 3000, "run_ok": 1, "fast_after": _epoch("2026-11-16 10:30")})
    assert r.returncode == 0, r.stderr
    assert len(_of(calls, AM)) == 1 and "kis-ws slot am of 2026-11-16 is done" in r.stdout
    assert not [c for t, c in _of(calls, "slot-2026-11-16-am") if t > _epoch("2026-11-16 09:45")]   # no more looks


def test_a_slot_that_fails_at_once_is_restarted_at_most_six_times(tmp_path):
    start = _epoch("2026-11-16 08:49")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"run_lasts": 20, "fast_after": _epoch("2026-11-16 09:25")})
    assert r.returncode == 0, r.stderr
    am = [t for t, _ in _of(calls, AM)]
    assert len(am) == 6 and all(b - a == 300 for a, b in zip(am, am[1:]))     # 5 minutes apart
    assert r.stdout.count("kis-ws slot am was dispatched 6 times today and is still not done; giving up") == 1
    assert 1 <= len(_of(calls, PM)) <= 6                              # counted per slot


def test_nothing_is_restarted_in_the_last_five_minutes_of_a_slot(tmp_path):
    start = _epoch("2026-11-16 11:55")                               # am ends at 12:00
    r, calls, _ = _run(tmp_path, LOOP, start, state={"fast_after": _epoch("2026-11-16 12:06")})
    assert r.returncode == 0, r.stderr
    assert not _of(calls, AM) and not _of(calls, "kis-ws-slot-2026-11-16-am")
    assert len(_of(calls, PM)) == 1
    start = _epoch("2026-11-16 15:30")                               # pm ends at 15:35
    (tmp_path / "pm").mkdir()
    r, calls, _ = _run(tmp_path / "pm", LOOP, start, state={"fast_after": start + 60})
    assert r.returncode == 0 and not _of(calls, "kis-ws")


def test_a_failed_slot_dispatch_is_retried_at_the_next_tick(tmp_path):
    start = _epoch("2026-11-16 08:49")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"kis_fail": 2, "fast_after": _epoch("2026-11-16 08:52")})
    assert r.returncode == 0, r.stderr
    am = _of(calls, AM)
    assert len(am) == 3 and am[2][0] - am[0][0] == 60               # two failures, then the one that worked
    assert r.stdout.count("dispatch failed; trying again") == 2 and r.stdout.count("dispatched kis-ws slot am") == 1
    assert "dispatch 1 of at most 6" in r.stdout                    # failed dispatches are not counted


def test_when_the_looks_fail_the_slot_is_dispatched_anyway(tmp_path):
    """Neither the marker nor the run list can be read: start the slot (kis-ws itself stops on the
    marker and serializes the daily runs), but not without limit."""
    start = _epoch("2026-11-16 08:49")
    r, calls, _ = _run(tmp_path, LOOP, start, state={"list_fail": 1, "api_fail": 1, "fast_after": _epoch("2026-11-16 12:10")})
    assert r.returncode == 0, r.stderr
    assert len(_of(calls, AM)) == 6


def test_the_slot_queries(tmp_path):
    start = _epoch("2026-11-16 08:49")
    _, calls, _ = _run(tmp_path, LOOP, start, state={"fast_after": _epoch("2026-11-16 08:52")})
    t, q = _of(calls, "run list")[0]
    since = datetime.fromtimestamp(t - 21600, ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert f"--workflow kis-ws.yml --created >={since}" in q
    assert '.displayTitle == "kis-ws slot am" and .status != "completed"' in q
    assert _of(calls, "api ")[0][0] == t                            # the marker is looked up first, at the same tick


@pytest.mark.skipif(not shutil.which("jq"), reason="needs jq")
def test_the_filters_count_the_right_runs(tmp_path):
    """The jq filters the keeper sends, taken from the calls it really makes and applied to
    representative run records (a gap named by the Codex/Gemini cross-review of 2026-11-13)."""
    import json

    def count(flt, records):
        r = subprocess.run(["jq", flt], input=json.dumps(records), capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return int(r.stdout)

    start = _epoch("2026-11-16 08:49")
    _, calls, _ = _run(tmp_path, LOOP, start, state={"fast_after": _epoch("2026-11-16 08:52")})
    flt = _of(calls, "run list")[0][1].split("--jq ", 1)[1]
    runs = [
        {"displayTitle": "kis-ws slot am", "status": "queued"},
        {"displayTitle": "kis-ws slot am", "status": "pending"},         # waiting in the concurrency group
        {"displayTitle": "kis-ws slot am", "status": "in_progress"},
        {"displayTitle": "kis-ws slot am", "status": "completed"},       # ended, however: the marker decides
        {"displayTitle": "kis-ws slot pm", "status": "in_progress"},     # the other slot
        {"displayTitle": "kis-ws", "status": "in_progress"},             # a manual test or a smoke run
    ]
    assert count(flt, runs) == 3 and count(flt, runs[3:]) == 0 and count(flt, []) == 0
    (tmp_path / "h").mkdir()
    _, calls, _ = _run(tmp_path / "h", HAND_OVER, 1_000_000, env={"LOOP": "success"})
    flt = _of(calls, "run list")[0][1].split("--jq ", 1)[1]
    keepers = [
        {"databaseId": 777, "status": "in_progress", "event": "workflow_dispatch"},   # this run itself
        {"databaseId": 778, "status": "pending", "event": "workflow_dispatch"},       # the queued successor
        {"databaseId": 779, "status": "in_progress", "event": "push"},                # a smoke test: another group
        {"databaseId": 770, "status": "completed", "event": "schedule"},
    ]
    assert count(flt, keepers) == 1 and count(flt, keepers[:1] + keepers[2:]) == 0


def test_the_hand_over_dispatches_only_when_no_successor_is_queued(tmp_path):
    r, calls, end = _run(tmp_path, HAND_OVER, 1_000_000, env={"LOOP": "success"}, state={"keepers": 1})
    assert r.returncode == 0 and end == 1_000_000
    assert not _of(calls, NEXT_KEEPER) and "already queued" in r.stdout
    for name, state in (("none", {}), ("unknown", {"list_fail": 1})):   # nobody waiting / the look failed
        (tmp_path / name).mkdir()
        r, calls, end = _run(tmp_path / name, HAND_OVER, 1_000_000, env={"LOOP": "success"}, state=state)
        assert r.returncode == 0 and end == 1_000_000
        assert [c for _, c in calls][-1] == NEXT_KEEPER and len(_of(calls, NEXT_KEEPER)) == 1


def test_the_hand_over_waits_when_the_loop_failed(tmp_path):
    """The successor is already queued; holding the group for 20 minutes keeps a keeper that fails
    at once from restarting itself in a tight circle."""
    r, calls, end = _run(tmp_path, HAND_OVER, 1_000_000, env={"LOOP": "failure"}, state={"keepers": 1})
    assert r.returncode == 0 and end == 1_000_000 + 1200
    assert not _of(calls, NEXT_KEEPER) and "waiting 20 minutes" in r.stdout
    (tmp_path / "none").mkdir()
    r, calls, end = _run(tmp_path / "none", HAND_OVER, 1_000_000, env={"LOOP": "failure"})
    assert end == 1_000_000 + 1200 and len(_of(calls, NEXT_KEEPER)) == 1


def test_workflow_wiring():
    steps = _steps()
    loop, hand, smoke = _step("keep the kis-ws slots running"), _step("next keeper is queued"), _step("Smoke test")
    assert loop["id"] == "loop" and "steps.loop.outcome" in hand["env"]["LOOP"]
    assert "!cancelled()" in hand["if"] and "push" in hand["if"] and loop["if"] == "github.event_name != 'push'"
    assert len(steps) == 3
    keeper = yaml.safe_load(KEEPER.read_text())
    # one chain: every keeper that is not a push smoke test shares one group, and none is cancelled
    assert keeper["concurrency"] == {"group": "swing-paper-keeper-${{ github.event_name == 'push' && 'smoke' || 'chain' }}",
                                     "cancel-in-progress": False}
    # the smoke run exercises the same read-only queries as the loop and the hand-over
    for clause in ('.status != \\"completed\\")', "actions/caches?key=kis-ws-slot-$day-$slot"):
        assert clause in loop["run"] and clause in smoke["run"]
    clause = '.status != \\"completed\\" and .event != \\"push\\" and .databaseId != $GITHUB_RUN_ID'
    assert clause in hand["run"] and clause in smoke["run"]
    kis = yaml.safe_load(KIS_WS.read_text())
    assert "format('kis-ws slot {0}', github.event.inputs.slot)" in kis["run-name"]
    group = kis["concurrency"]["group"]
    assert "'daily'" in group and "github.event_name == 'push' && 'smoke'" in group and "github.run_id" in group
    assert kis["concurrency"]["cancel-in-progress"] is False
    crons = [c["cron"] for c in kis[True]["schedule"]]                # YAML reads the key `on` as True
    assert crons == ["50 23 * * 0-4", "5 3 * * 1-5"] and "'50 23 * * 0-4'" in kis["run-name"]
