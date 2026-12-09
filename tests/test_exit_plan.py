"""Exit plans for the options you hold (backend/exit_plan.py) and the plan the study tests (quant/run_exit_plan.py plan_exit)."""
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "quant"))
import exit_plan as XP          # noqa: E402
import run_exit_plan as RX      # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
UPS = ("20", "30", "50", "75", "100", "150", "200", "300")
DOWNS = ("20", "30", "40", "50", "70")


def _row(n=400):
    return {"n": n, "touch_up_pct": dict(zip(UPS, (80, 70, 55, 45, 38, 30, 22, 12))), "touch_down_pct": dict(zip(DOWNS, (90, 85, 80, 72, 60))),
            "up_before_down_pct": {u: dict(zip(DOWNS, (v * 0.3, v * 0.5, v * 0.7, v * 0.8, v * 0.9))) for u, v in zip(UPS, (80, 70, 55, 45, 38, 30, 22, 12))},
            "expires_worthless_pct": 52.0, "settles_above_now_pct": 33.0, "hold_avg_pct": -4.0, "hold_median_pct": -100.0, "median_best_pct": 60.0,
            "halves_before_up50_pct": 54.0}


MODEL = {"odds": {f"{nl}|{tm}|{mb}": _row() for nl in range(1, 6) for tm in ("morning", "afternoon")
                  for mb in ("ITM 150+", "ITM 50-150", "ATM", "OTM 50-150", "OTM 150-250", "OTM 250-350", "OTM 350+")},
         "plans": {"overall": {"desk plan": {"first": {"avg_return_pct": 1.4}}, "hold to expiry": {"first": {"avg_return_pct": -10.6}}}}}


def _pos(strike=25950, kind="CE", expiry="2026-12-15", avg=339.0, ltp=237.3, qty=65):
    return {"symbol": "NIFTY", "segment": "DERIVATIVE", "kind": kind, "strike": strike, "expiry": expiry, "qty": qty, "avg": avg, "ltp": ltp,
            "name": f"NIFTY {expiry} {strike} {kind}", "security_id": "1"}


def _at(s):
    return datetime.fromisoformat(s).replace(tzinfo=IST)


def test_sessions_and_the_session_before_expiry_skip_weekends_and_holidays():
    assert XP.sessions_left(date(2026, 12, 9), date(2026, 12, 15), set()) == 5
    assert XP.sessions_left(date(2026, 12, 9), date(2026, 12, 15), {"2026-12-11"}) == 4
    assert XP.session_before(date(2026, 12, 15), set()) == date(2026, 12, 14)
    assert XP.session_before(date(2026, 12, 15), {"2026-12-14"}) == date(2026, 12, 11)


def test_plan_price_is_the_buy_price_only_while_the_option_is_near_it():
    now = _at("2026-12-09T10:00")
    fresh = XP.make_plan(_pos(avg=240, ltp=250), now, 25935, MODEL, set())
    assert fresh["ref"] == 240 and fresh["basis"] == "your buy price" and fresh["stop"] == 144.0 and fresh["target"] is None
    old = XP.make_plan(_pos(avg=339, ltp=237.3), now, 25935, MODEL, set())
    assert old["ref"] == 237.3 and "first saw" in old["basis"] and old["stop"] == round(237.3 * 0.6, 2)
    assert old["time_stop"]["date"] == "2026-12-14" and old["state"]["left"] == 5 and old["state"]["money"] == "ATM"
    names = [x["name"] for x in old["ladder"]]
    assert names[0] == "stop" and "your buy price" in names


def test_plan_is_kept_until_the_position_changes():
    p1 = XP.make_plan(_pos(ltp=237.3), _at("2026-12-09T10:00"), 25935, MODEL, set())
    p2 = XP.make_plan(_pos(ltp=300.0), _at("2026-12-10T10:00"), 26000, MODEL, set(), prev=p1)
    assert p2["ref"] == p1["ref"] and p2["made"] == p1["made"] and p2["ltp"] == 300.0
    p3 = XP.make_plan(_pos(ltp=300.0, avg=320.0, qty=130), _at("2026-12-10T10:00"), 26000, MODEL, set(), prev=p1)
    assert p3["ref"] == 320.0 and p3["made"] != p1["made"]


def test_first_seen_on_expiry_day_uses_the_expiry_day_plan():
    pl = XP.make_plan(_pos(expiry="2026-12-15", avg=100, ltp=100), _at("2026-12-15T10:00"), 25935, MODEL, set())
    assert pl["mode"] == "expiry_day" and pl["stop"] == 70.0 and pl["target"] == 130.0 and pl["time_stop"]["date"] == "2026-12-15"


def test_odds_interpolate_and_refuse_untested_ranges():
    r = _row()
    assert XP.p_touch(r, 0) == 100.0 and XP.p_touch(r, 0.5) == 55.0 and XP.p_touch(r, 0.4) == 62.5 and XP.p_touch(r, 3.5) is None
    assert XP.p_touch_down(r, 0.4) == 80.0
    assert XP.p_before(r, 0.5, 0.4) == round(55 * 0.7, 1)
    assert XP.p_before(r, 0.5, 0.05) is None and XP.p_before(r, 0.5, 0.9) is None
    row, note = XP.odds_row(MODEL, {"left": 6, "time": "morning", "money": "ATM"})
    assert row and "5-session" in note


def test_alerts_plan_once_then_stop_time_stop_and_quiet_hours():
    holi = set()
    book, pushes = XP.step(_at("2026-12-09T10:00"), {"ok": True, "open": [_pos()]}, 25935, MODEL, {}, holi)
    assert [t for t, *_ in pushes] == ["Exit plan: 15 Dec 25950 CE"] and "no order placed" in pushes[0][1]
    book, pushes = XP.step(_at("2026-12-09T10:01"), {"ok": True, "open": [_pos()]}, 25935, MODEL, book, holi)
    assert pushes == []
    book, pushes = XP.step(_at("2026-12-09T11:00"), {"ok": True, "open": [_pos(ltp=140.0)]}, 25800, MODEL, book, holi)
    assert len(pushes) == 1 and pushes[0][0].startswith("Stop hit") and pushes[0][2] == 5
    book, pushes = XP.step(_at("2026-12-14T15:06"), {"ok": True, "open": [_pos(ltp=200.0)]}, 25900, MODEL, book, holi)
    assert any(t.startswith("Time stop") for t, *_ in pushes)
    # in the money at the time stop: kept, no alert
    b2, _ = XP.step(_at("2026-12-09T10:00"), {"ok": True, "open": [_pos()]}, 25935, MODEL, {}, holi)
    b2, pushes = XP.step(_at("2026-12-14T15:06"), {"ok": True, "open": [_pos(ltp=300.0)]}, 26100, MODEL, b2, holi)
    assert not any(t.startswith("Time stop") for t, *_ in pushes)
    # after hours and weekends: nothing pushed, plan still written
    b3, pushes = XP.step(_at("2026-12-09T19:00"), {"ok": True, "open": [_pos()]}, 25935, MODEL, {}, holi)
    assert pushes == [] and len(b3["positions"]) == 1
    _, pushes = XP.step(_at("2026-12-12T11:00"), {"ok": True, "open": [_pos()]}, 25935, MODEL, {}, holi)
    assert pushes == []


def test_expired_and_non_option_rows_are_ignored():
    rows = [_pos(expiry="2026-12-08"), {"symbol": "RELIANCE", "kind": "EQ", "qty": 5, "ltp": 10}, _pos(qty=-65), _pos(strike=26000)]
    book, _ = XP.step(_at("2026-12-09T10:00"), {"ok": True, "open": rows}, 25935, MODEL, {}, set())
    assert [p["strike"] for p in book["positions"]] == [26000.0]
    book, pushes = XP.step(_at("2026-12-09T10:00"), {"ok": True, "open": rows}, None, MODEL, {}, set())
    assert pushes == [] and book == {}


def test_published_model_has_the_odds_the_live_plan_reads():
    m = XP.load_model(ROOT / "docs/models/exit_model.json")
    assert m.get("entries", 0) > 10000 and "desk plan" in (m.get("plans") or {}).get("overall", {})
    row = m["odds"].get("5|morning|ATM")
    assert row and row["up_before_down_pct"]["50"]["40"] <= row["touch_up_pct"]["50"]


def _path(cl, ss, mm):
    cl = np.array(cl, float)
    return cl, cl, cl, np.array(ss), np.array(mm)


def test_study_plan_stops_time_stops_and_expiry_day_rule():
    desk = RX.PLANS["desk plan"]
    hi, lo, cl, ss, mm = _path([100, 90, 55, 50], [0, 0, 1, 1], [600, 700, 600, 700])
    px, settled = RX.plan_exit(100, hi, lo, cl, ss, mm, 2, 0.0, False, desk)          # stop at 60 traded at 55: fills at 55 less slippage
    assert not settled and abs(px - (55 - 0.165)) < 1e-6
    hi, lo, cl, ss, mm = _path([100, 95, 92, 20], [0, 1, 1, 2], [600, 600, 915, 900])
    px, settled = RX.plan_exit(100, hi, lo, cl, ss, mm, 2, 0.0, True, desk)           # out of the money at 15:15 the session before expiry
    assert not settled and abs(px - (92 - 0.276)) < 1e-6
    px, settled = RX.plan_exit(100, hi, lo, cl, ss, mm, 2, 0.0, False, desk)          # in the money then: kept, so the expiry-day fall hits the stop
    assert not settled and abs(px - 19.9) < 1e-6
    hi, lo, cl, ss, mm = _path([100, 131, 90], [0, 0, 0], [600, 610, 620])
    px, settled = RX.plan_exit(100, hi, lo, cl, ss, mm, 0, 50.0, False, desk)         # bought on expiry day: +30% target
    assert not settled and px == 130.0


MKT_DOWN = {"nifty": {"last": 25800.0, "prev": 25935.0, "open": 25950.0}, "vix": {"last": 14.0, "prev": 14.6},
            "call": {"direction": "DOWN", "headline": "Lower into the close", "measured": "right 55 in 100 in tests"},
            "caution": {"level": "WATCH", "side": "DOWN"}, "lean": None, "setups": [],
            "events": [{"title": "US Fed decision", "at": "2026-12-10T00:30"}]}
EV = {"fed_next_session": {"days": 39, "vix_fell_pct": 69.2, "avg_abs_move_pct": 0.7, "up_pct": 51.3}, "normal_day": {"vix_fell_pct": 52.0}}


def test_advice_sells_only_on_tested_rules_and_cautions_on_market_signs():
    now = _at("2026-12-09T13:00")
    pl = XP.make_plan(_pos(avg=300, ltp=300), now, 25935, MODEL, set())
    a = XP.advise(pl, MKT_DOWN, now, EV)
    assert a["action"] == "HOLD, CAUTION" and a["against"] >= 3 and a["for"] == 0
    assert any("69%" in r for r in a["risks"])                                   # Fed: VIX fell after 69% of them
    calm = XP.advise(pl, {}, now, EV)
    assert calm["action"] == "HOLD" and calm["conditions"] == []
    pl_low = dict(pl, ltp=pl["stop"] - 1)
    assert XP.advise(pl_low, {}, now)["action"] == "SELL"
    assert XP.advise(dict(pl, stopped=True), {}, now)["action"] == "SELL"     # the stop traded earlier: still out, even after a bounce
    puts = XP.make_plan(_pos(kind="PE", strike=25900, avg=300, ltp=300), now, 25935, MODEL, set())
    assert XP.advise(puts, MKT_DOWN, now, EV)["for"] >= 3                       # the same signs help a put


def test_green_red_alerts_have_a_band_a_gap_and_a_daily_cap():
    b = {"ok": True, "open": [_pos(avg=300, ltp=300)]}
    book, _ = XP.step(_at("2026-12-09T10:00"), b, 25935, MODEL, {}, set())
    assert book["positions"][0]["flip"]["told"] == "red"                         # at cost: charges make it red, and the plan alert says so
    seq = [("10:01", 302, False), ("10:02", 305, True), ("10:05", 290, False), ("10:13", 290, True), ("10:14", 301, False)]
    for hm, px, expect in seq:
        b = {"ok": True, "open": [_pos(avg=300, ltp=px)]}
        book, pushes = XP.step(_at(f"2026-12-09T{hm}"), b, 25935, MODEL, book, set())
        flips = [t for t, *_ in pushes if t.startswith("Turned")]
        assert bool(flips) == expect, (hm, px, pushes)
    fl = book["positions"][0]["flip"]
    assert fl["n"] == 2 and fl["told"] == "red"


def test_position_checks_fire_once_in_their_window():
    b = {"ok": True, "open": [_pos()]}
    book, pushes = XP.step(_at("2026-12-09T09:31"), b, 25935, MODEL, {}, set())
    assert sum(t.startswith("Position check 09:30") for t, *_ in pushes) == 1
    book, pushes = XP.step(_at("2026-12-09T09:40"), b, 25935, MODEL, book, set())
    assert not any(t.startswith("Position check") for t, *_ in pushes)
    book, pushes = XP.step(_at("2026-12-09T14:00"), b, 25935, MODEL, book, set())   # 13:00 window passed: no late check
    assert not any(t.startswith("Position check") for t, *_ in pushes)


def test_a_position_missing_from_one_snapshot_keeps_its_plan():
    b = {"ok": True, "open": [_pos(ltp=237.3)]}
    book, pushes = XP.step(_at("2026-12-08T15:20"), b, 25935, MODEL, {}, set())
    assert any(t.startswith("Exit plan") for t, *_ in pushes)
    made = book["positions"][0]["made"]
    book, pushes = XP.step(_at("2026-12-09T08:00"), {"ok": True, "open": []}, 25935, MODEL, book, set())
    assert book["positions"][0]["open"] is False and pushes == []
    book, pushes = XP.step(_at("2026-12-09T09:15"), {"ok": True, "open": [_pos(ltp=220.85)]}, 25935, MODEL, book, set())
    p = book["positions"][0]
    assert p["made"] == made and p["ref"] == 237.3 and p["open"] is True
    assert not any(t.startswith("Exit plan") for t, *_ in pushes)               # the 8 Dec plan alert is not sent again
