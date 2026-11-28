"""Big scheduled days (backend/events.py + docs/models/events.json): the calendar file, the session each event hits, countdowns, result
headlines and reaction, alerts, the RBI-day entry delay and the live call around an event."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import events as EVT   # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
CFG = EVT.load(ROOT / "docs/models/events.json")
STUDY = {"rbi_day": {"days": 30, "avg_abs_move_pct": 0.73, "up_pct": 50.0, "vix_fell_pct": 66.7}, "normal_day": {"days": 1140, "avg_abs_move_pct": 0.63, "vix_fell_pct": 51.5}}
T = lambda s: datetime.fromisoformat(s).replace(tzinfo=IST)


def test_calendar_file_is_complete_and_sourced():
    ids = {e["id"] for e in CFG["events"]}
    assert {"msci-2026-11", "in-gdp-2026-q2", "rbi-2026-12", "us-nfp-2026-11", "fed-2026-12"} <= ids
    for e in CFG["events"]:
        assert e["sources"] and e["expected"] and e["keywords"] and e["hits"] and "in_session" in e
        datetime.fromisoformat(e["at"])


def test_session_each_event_hits():
    by = {e["id"]: e for e in CFG["events"]}
    assert str(EVT.impact_day(by["rbi-2026-12"])) == "2026-12-04"                 # 10:00, inside the session
    assert str(EVT.impact_day(by["in-gdp-2026-q2"])) == "2026-12-01"              # 16:00 Monday: Tuesday's session
    assert str(EVT.impact_day(by["us-nfp-2026-11"])) == "2026-12-07"              # Friday evening: Monday
    assert str(EVT.impact_day(by["fed-2026-12"])) == "2026-12-10"                 # 00:30 IST Thursday: that morning


def test_status_countdown_headlines_and_reaction():
    st = {}
    rows = EVT.build(T("2026-11-28T11:00"), CFG, st, [], {}, STUDY)
    rbi = next(r for r in rows if r["id"] == "rbi-2026-12")
    assert rbi["status"] == "upcoming" and rbi["countdown"].startswith("in 5 days") and "0.73%" in rbi["measured"]
    EVT.build(T("2026-12-04T10:01"), CFG, st, [], {"nifty": {"last": 25600.0}, "banknifty": {"last": 57900.0}}, STUDY)
    news = [{"time": "04 Dec 10:03", "source": "ET", "headline": "RBI hikes repo rate by 25 bps to 5.75%"},
            {"time": "03 Dec 18:00", "source": "ET", "headline": "RBI policy preview: what to expect"}]
    rows = EVT.build(T("2026-12-04T10:30"), CFG, st, news, {"nifty": {"last": 25700.0}, "banknifty": {"last": 58000.0}}, STUDY)
    rbi = next(r for r in rows if r["id"] == "rbi-2026-12")
    assert rbi["status"] == "just out" and [h["headline"] for h in rbi["headlines"]] == ["RBI hikes repo rate by 25 bps to 5.75%"]
    assert abs(rbi["reaction"]["nifty_pct"] - 0.39) < 0.01 and "since the release" in rbi["reaction"]["basis"]
    mon = EVT.build(T("2026-12-07T09:40"), CFG, {}, [], {"nifty": {"last": 25500.0, "prev": 25600.0, "open": 25520.0}}, STUDY)
    nfp = next(r for r in mon if r["id"] == "us-nfp-2026-11")                        # still shown on the session it hits
    assert nfp["status"] == "out" and nfp["reaction"]["basis"] == "today's session" and abs(nfp["reaction"]["gap_pct"] + 0.31) < 0.01


def test_alerts_sent_once():
    st = {}
    eve = EVT.build(T("2026-12-03T18:30"), CFG, st, [], {}, STUDY)
    a = EVT.alerts(eve, CFG, st, T("2026-12-03T18:30"))
    assert any(t.startswith("Tomorrow 10:00 IST: RBI") for t, _ in a) and not EVT.alerts(eve, CFG, st, T("2026-12-03T18:31"))
    night = EVT.build(T("2026-12-09T19:00"), CFG, st, [], {}, STUDY)
    assert any(t.startswith("Tonight 00:30 IST: US Fed") for t, _ in EVT.alerts(night, CFG, st, T("2026-12-09T19:00")))
    soon = EVT.build(T("2026-12-04T09:45"), CFG, st, [], {}, STUDY)
    assert any(t.startswith("In 15 min: RBI") for t, _ in EVT.alerts(soon, CFG, st, T("2026-12-04T09:45")))


def test_rbi_day_entry_and_live_call():
    assert EVT.entry_time(CFG, T("2026-12-04T09:00"))[0] == "10:15" and EVT.entry_time(CFG, T("2026-12-03T09:00"))[0] == "10:00"
    c = {"direction": "UP", "headline": "x", "basis": "y"}
    assert "event" in EVT.adjust_call(c, CFG, T("2026-12-04T09:30")) and EVT.adjust_call(c, CFG, T("2026-12-04T09:30"))["direction"] == "UP"
    held = EVT.adjust_call(c, CFG, T("2026-12-04T10:05"))
    assert held["direction"] == "SIDEWAYS" and "15 minutes" in held["basis"]
    assert EVT.adjust_call(c, CFG, T("2026-12-04T10:20"))["direction"] == "UP"
