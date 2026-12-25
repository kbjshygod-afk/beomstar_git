"""When a kis-ws slot run listens and when it may save the slot's "done" marker
(tools/kis_ws_slot.py, called by .github/workflows/kis-ws.yml)."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import kis_ws_slot as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
PM_CRON = "5 3 * * 1-5"


def kst(text):
    fmt = "%Y-%m-%d %H:%M:%S" if text.count(":") == 2 else "%Y-%m-%d %H:%M"
    return datetime.strptime(text, fmt).replace(tzinfo=S.KST)


class Day:
    """The workflow's steps for a sequence of runs, with the marker cache between them: Slot ->
    marker lookup -> Decide -> Listen (to the end of the slot) -> save the marker."""

    def __init__(self):
        self.markers = set()

    def run(self, start, event="workflow_dispatch", cron="", slot_in=""):
        now = kst(start)
        slot = S.resolve_slot(event, cron, slot_in)
        key = (now.strftime("%Y-%m-%d"), slot)
        listen, reason = S.decide(event, slot, now, key in self.markers)
        minutes = S.minutes_left(slot, now) if listen else 0
        if listen:
            self.markers.add(key)                 # "Mark the slot as done": only after a successful Listen
        return listen, minutes, reason


def test_2026_12_10_a_late_pm_schedule_after_midnight_does_not_take_the_slot():
    """Run 48348768554: the pm backup of 12-09 started at 01:25 KST on 12-10 (Thursday), listened for
    340 minutes and marked 12-10 pm done; run 48461651402, the keeper's 12:05 start, stopped on it."""
    day = Day()
    listen, _, reason = day.run("2026-12-10 01:25:08", event="schedule", cron=PM_CRON)
    assert not listen and "has not begun" in reason and day.markers == set()
    listen, minutes, _ = day.run("2026-12-10 12:05:31", slot_in="pm")
    assert listen and minutes == 209                                 # to 15:35 KST
    assert day.markers == {("2026-12-10", "pm")}


def test_2026_12_11_the_same_again():
    """Runs 48610442701 (schedule, 02:57 KST) and 48703140355 (the 12:05 dispatch)."""
    day = Day()
    listen, _, reason = day.run("2026-12-11 02:57:41", event="schedule", cron=PM_CRON)
    assert not listen and "has not begun" in reason and day.markers == set()
    listen, minutes, _ = day.run("2026-12-11 12:05:17", slot_in="pm")
    assert listen and minutes == 209 and day.markers == {("2026-12-11", "pm")}


def test_a_late_am_schedule_does_not_take_the_next_morning_either():
    """Monday's am backup 19 hours late: 03:50 KST on Tuesday. It used to listen until 09:30, hold the
    daily concurrency group over the 08:50 start and mark the am slot done."""
    day = Day()
    assert not day.run("2026-12-08 03:50", event="schedule", cron=S.AM_CRON)[0] and not day.markers
    assert day.run("2026-12-08 08:50:20", slot_in="am") == (True, 189, "")
    # 9 hours late, the same evening: the slot is over
    assert not day.run("2026-12-08 17:50", event="schedule", cron=S.AM_CRON)[0]
    listen, reason = S.decide("schedule", "am", kst("2026-12-08 17:50"), False)       # even had the morning failed
    assert not listen and "is over" in reason
    assert day.markers == {("2026-12-08", "am")}


def test_a_backup_that_starts_inside_the_window_still_covers_the_slot():
    day = Day()
    assert day.run("2026-12-10 13:00", event="schedule", cron=PM_CRON) == (True, 155, "")   # no marker: listens
    listen, _, reason = day.run("2026-12-10 13:02", slot_in="pm")                            # the marker stops the next
    assert not listen and "already covered" in reason
    # a backup a whole day late that lands in the next day's window is that day's backup
    assert day.run("2026-12-11 12:30", event="schedule", cron=PM_CRON)[0]


def test_the_window_edges():
    d = S.decide
    assert not d("workflow_dispatch", "am", kst("2026-12-10 08:44"), False)[0]      # more than 5 min early
    assert d("workflow_dispatch", "am", kst("2026-12-10 08:45"), False)[0]
    assert d("workflow_dispatch", "am", kst("2026-12-10 11:58:00"), False)[0]       # 2 minutes left
    assert not d("workflow_dispatch", "am", kst("2026-12-10 11:58:01"), False)[0]
    assert not d("workflow_dispatch", "pm", kst("2026-12-10 11:59"), False)[0]      # the am slot is still running
    assert d("workflow_dispatch", "pm", kst("2026-12-10 12:00"), False)[0]
    assert not d("workflow_dispatch", "pm", kst("2026-12-10 15:34"), False)[0]
    assert not d("workflow_dispatch", "pm", kst("2026-12-10 23:59"), False)[0]
    assert not d("workflow_dispatch", "pm", kst("2026-12-11 00:00"), False)[0]      # the date has rolled over
    assert S.minutes_left("am", kst("2026-12-10 08:50:00")) == 190
    assert S.minutes_left("pm", kst("2026-12-10 12:05:00")) == 210
    assert S.minutes_left("pm", kst("2026-12-10 01:25")) == S.MAX_MINUTES           # capped (the old 5.7 h listen)
    assert S.minutes_left("am", kst("2026-12-10 12:00:30")) < 0


def test_no_slot_run_listens_at_the_weekend_but_a_weekday_holiday_is_listened_to():
    for start in ("2026-12-12 08:50", "2026-12-12 12:05", "2026-12-13 13:00"):       # Saturday, Sunday
        for slot in ("am", "pm"):
            listen, reason = S.decide("schedule", slot, kst(start), False)
            assert not listen and "weekend" in reason
    # Friday 2026-12-25 is a KRX holiday the workflow cannot know: it listens (and, with no trade
    # in the whole window, ends green and marks the slot, as before)
    assert S.decide("workflow_dispatch", "am", kst("2026-12-25 08:50"), False) == (True, "")


def test_runs_without_a_slot():
    d = S.decide
    assert d("workflow_dispatch", "", kst("2026-12-10 03:00"), False) == (True, "")  # manual test: any time
    assert d("workflow_dispatch", "", kst("2026-12-10 10:00"), False) == (True, "")
    assert d("push", "", kst("2026-12-10 08:44"), False)[0] and d("push", "", kst("2026-12-10 15:41"), False)[0]
    for hm in ("08:45", "12:00", "15:40"):                                          # session hours on a weekday
        listen, reason = d("push", "", kst(f"2026-12-10 {hm}"), False)
        assert not listen and "smoke run skipped" in reason
    assert d("push", "", kst("2026-12-12 10:00"), False)[0]                          # Saturday


def test_resolve_slot():
    assert S.resolve_slot("schedule", S.AM_CRON, "") == "am" and S.resolve_slot("schedule", PM_CRON, "") == "pm"
    assert S.resolve_slot("workflow_dispatch", "", "am") == "am" and S.resolve_slot("workflow_dispatch", "", "") == ""
    assert S.resolve_slot("push", "", "") == ""
    with pytest.raises(ValueError):
        S.resolve_slot("workflow_dispatch", "", "noon")


def test_cli_writes_the_step_outputs(tmp_path, monkeypatch, capsys):
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))

    def call(args, now, **env):
        for k in ("EVENT", "CRON", "SLOT_IN", "ALERT_IN", "SLOT", "HIT"):
            monkeypatch.delenv(k, raising=False)
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        out.write_text("")
        rc = S.main(args, now=kst(now))
        return rc, dict(ln.split("=", 1) for ln in out.read_text().splitlines())

    # the stale schedule run of 12-10: the date it sees is the 10th, and it does not run
    assert call(["slot"], "2026-12-10 01:25", EVENT="schedule", CRON=PM_CRON, SLOT_IN="", ALERT_IN="") == (
        0, {"slot": "pm", "kst": "2026-12-10", "state": "true"})
    assert call(["decide"], "2026-12-10 01:25", EVENT="schedule", SLOT="pm", HIT="") == (0, {"run": "false"})
    assert "::notice::slot pm has not begun" in capsys.readouterr().out
    assert call(["decide"], "2026-12-10 12:05", EVENT="workflow_dispatch", SLOT="pm", HIT="") == (0, {"run": "true"})
    assert call(["decide"], "2026-12-10 12:05", EVENT="workflow_dispatch", SLOT="pm", HIT="true") == (0, {"run": "false"})
    # alerts already sent today are shared with manual tests that alert, and with nothing else
    assert call(["slot"], "2026-12-10 10:00", EVENT="workflow_dispatch", SLOT_IN="", ALERT_IN="true")[1]["state"] == "true"
    assert call(["slot"], "2026-12-10 10:00", EVENT="workflow_dispatch", SLOT_IN="", ALERT_IN="false")[1] == {
        "slot": "", "kst": "2026-12-10", "state": "false"}
    assert call(["slot"], "2026-12-10 10:00", EVENT="push")[1]["state"] == "false"
    assert call(["slot"], "2026-12-10 10:00", EVENT="workflow_dispatch", SLOT_IN="noon")[0] == 2
    capsys.readouterr()
    assert S.main(["minutes", "pm"], now=kst("2026-12-10 12:05:31")) == 0 and capsys.readouterr().out == "209\n"
    assert S.main(["minutes", "noon"]) == 2 and S.main([]) == 2


def test_the_workflow_uses_these_decisions_and_marks_only_after_a_listen():
    yaml = pytest.importorskip("yaml")
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "kis-ws.yml").read_text())
    steps = wf["jobs"]["listen"]["steps"]
    names = [s.get("name") or s.get("uses") or s.get("run") for s in steps]
    by = {s.get("name"): s for s in steps if s.get("name")}
    # the helper needs the checkout; the marker lookup sits between its two calls
    assert names[:4] == ["actions/checkout@v4", "Slot", "Slot already done today?", "Decide"]
    assert "if" not in steps[0]
    assert by["Slot"]["run"] == "python3 trading/tools/kis_ws_slot.py slot" and by["Slot"]["id"] == "slot"
    assert by["Decide"]["run"] == "python3 trading/tools/kis_ws_slot.py decide" and by["Decide"]["id"] == "go"
    assert by["Decide"]["env"]["HIT"] == "${{ steps.marker.outputs.cache-hit }}"
    assert 'MINUTES=$(python3 tools/kis_ws_slot.py minutes "$SLOT")' in by["Listen"]["run"]
    # every step after Decide that listens or marks is gated on its answer
    gate = "steps.go.outputs.run == 'true'"
    mark = by["Mark the slot as done"]
    save = steps[steps.index(mark) + 1]
    for s in (by["Listen"], by["Alerts already sent today"], mark, save):
        assert gate in s["if"]
    for s in (mark, save):
        assert s["if"].startswith("success()") and "steps.slot.outputs.slot != ''" in s["if"]
    assert save["uses"].startswith("actions/cache/save@") and by["Slot already done today?"]["with"]["key"] == save["with"]["key"]
    # the schedule the helper tells apart is the one in the workflow
    assert [c["cron"] for c in wf[True]["schedule"]] == [S.AM_CRON, PM_CRON]


def test_the_keeper_uses_the_same_slot_windows():
    """The keeper's shell loop has the windows as minutes; they must be the helper's."""
    text = (ROOT / ".github" / "workflows" / "swing-paper-keeper.yml").read_text()
    (am0, am1), (pm0, pm1) = S.SLOTS["am"], S.SLOTS["pm"]
    assert f'if [ "$slot" = am ]; then from={am0}; to={am1 - 5}; else from={pm0}; to={pm1 - 5}; fi' in text
