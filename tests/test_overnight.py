"""Overnight watch (backend/overnight.py). Made-up books and a made-up model."""
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import overnight as O  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
TEST = {"days": 300, "from": "2025-10-03", "to": "2026-12-11", "corr": 0.75, "direction_hit": 71.0, "mae_pct": 0.29, "big_hit": 87.4,
        "p10_pct": -0.42, "p90_pct": 0.44}
MODEL = {"inputs": ["es", "n225"], "checks": {
    "18:30": {"intercept": 0.0, "weights": {"es": 0.3, "n225": 0.0}, "test": {**TEST, "corr": 0.03, "direction_hit": 49.0}, "errors": [-0.6, -0.2, 0.0, 0.2, 0.5]},
    "06:45": {"intercept": 0.0, "weights": {"es": 0.3, "n225": 0.1}, "test": TEST, "errors": [-0.5, -0.2, 0.0, 0.2, 0.4]},
    "08:45": {"intercept": 0.01, "weights": {"es": 0.25, "n225": 0.1}, "test": TEST, "errors": [-0.4, -0.15, 0.0, 0.15, 0.4]}}}


def at(day, hm):
    return datetime.fromisoformat(f"{day}T{hm}:00").replace(tzinfo=IST)


def puts(qty=150):
    return [{"name": "20000 PE", "kind": "PE", "strike": 20000.0, "expiry": "2030-01-08", "qty": qty, "avg": 130.0, "close": 100.0, "n_sess": 3}]


def test_the_check_time_follows_the_clock_through_the_night():
    assert [O.check_for(MODEL, h) for h in ("16:00", "19:00", "23:59", "03:00", "07:00", "08:50", "09:10")] == \
        ["18:30", "18:30", "18:30", "18:30", "06:45", "08:45", "08:45"]


def test_the_evening_model_does_not_call_a_side_the_morning_one_does():
    ev = O.estimate(MODEL, {"es": 1.0, "n225": 0.0}, "20:30")
    mo = O.estimate(MODEL, {"es": 1.0, "n225": 2.0}, "08:50")
    assert not ev["edge"] and mo["edge"]
    assert abs(mo["pct"] - 0.46) < 1e-9 and abs(mo["p10"] - 0.04) < 1e-9 and abs(mo["p90"] - 0.9) < 1e-9


def test_missing_world_prices_are_named():
    assert O.estimate(MODEL, {"es": 0.2}, "08:50")["missing"] == ["n225"]


def test_volatility_round_trip():
    p = O.bs(20000, 20100, 5 / 252, 0.14, "CE")
    assert abs(O.implied_vol(p, 20000, 20100, 5 / 252, "CE") - 0.14) < 1e-4


def test_puts_lose_on_a_gap_up_and_gain_on_a_gap_down():
    up, _ = O.book_pnl(puts(), 20000.0, 0.5)
    down, _ = O.book_pnl(puts(), 20000.0, -0.5)
    flat, _ = O.book_pnl(puts(), 20000.0, 0.0)
    assert up < flat < 0 < down                                         # a quiet night still costs a night's time value


def test_a_gap_up_estimate_gives_a_put_book_poor_odds():
    est = O.estimate(MODEL, {"es": 2.0, "n225": 2.0}, "08:50")          # about +0.71%
    v = O.view(puts(), 20000.0, est)
    assert v["likely_rs"] < 0 and v["chance_up"] <= 20 and v["low_rs"] <= v["likely_rs"] <= v["high_rs"]
    assert v["legs"][0]["value_at_open"] < 100 and set(v["if_gap"]) == {"-1.0", "-0.5", "+0.0", "+0.5", "+1.0"}


def test_the_gap_that_uses_up_the_day_limit():
    est = O.estimate(MODEL, {"es": 0.0, "n225": 0.0}, "08:50")
    v = O.view(puts(), 20000.0, est, limit_left=3000)
    assert v["stop_gap"] is not None and v["stop_gap"] > 0
    assert O.book_pnl(puts(), 20000.0, v["stop_gap"])[0] <= -3000


def test_legs_skip_expired_and_other_underlyings_and_name_missing_prices():
    bk = {"open": [{"symbol": "NIFTY", "kind": "PE", "strike": 20000, "expiry": "2030-01-08", "qty": 75, "avg": 120, "security_id": "11"},
                   {"symbol": "NIFTY", "kind": "CE", "strike": 20100, "expiry": "2030-01-03", "qty": 75, "avg": 90, "security_id": "12"},
                   {"symbol": "NIFTY", "kind": "CE", "strike": 20200, "expiry": "2030-01-08", "qty": 75, "avg": 80, "security_id": "13"},
                   {"symbol": "BANKNIFTY", "kind": "CE", "strike": 50000, "expiry": "2030-01-08", "qty": 30, "avg": 80, "security_id": "14"}]}
    legs, skipped = O.legs_from(bk, {"11": 95.0}, date(2030, 1, 4), set())
    assert [g["name"] for g in legs] == ["20000 PE"] and legs[0]["close"] == 95.0 and legs[0]["n_sess"] == 3
    assert skipped == ["20200 CE (no closing price)"]


def test_next_open_skips_weekends_and_holidays():
    assert O.next_open(at("2030-01-04", "16:00"), set()) == date(2030, 1, 7)          # Friday evening -> Monday
    assert O.next_open(at("2030-01-07", "08:00"), set()) == date(2030, 1, 7)
    assert O.next_open(at("2030-01-04", "16:00"), {"2030-01-07"}) == date(2030, 1, 8)
    assert O.sessions_from(date(2030, 1, 4), date(2030, 1, 8), set()) == 3


def test_alert_times():
    est = O.estimate(MODEL, {"es": 0.3, "n225": 0.0}, "08:50")
    od = date(2030, 1, 3)
    st = {}
    assert O.due(st, at("2030-01-02", "20:00"), est, od) is None
    assert O.due(st, at("2030-01-02", "20:30"), est, od) == "evening"
    assert O.due({}, at("2030-01-02", "23:30"), est, od) is None                       # no late-night alert
    st = {"sent": {"evening": "20:30"}}
    assert O.due(st, at("2030-01-03", "03:00"), est, od) is None
    assert O.due(st, at("2030-01-03", "06:45"), est, od) == "morning"
    st["sent"]["morning"], st["last_pct"] = "06:45", est["pct"]
    moved = {**est, "pct": est["pct"] + 0.5}
    assert O.due(st, at("2030-01-03", "07:30"), moved, od) == "change"
    assert O.due(st, at("2030-01-03", "08:45"), est, od) == "final"
    late = {"sent": {}}
    assert O.due(late, at("2030-01-03", "08:50"), est, od) == "final" and late["sent"]["morning"] == "skipped"
    assert O.due({"sent": {}}, at("2030-01-03", "09:06"), est, od) is None


def test_messages():
    est = O.estimate(MODEL, {"es": 2.0, "n225": 2.0}, "08:50")
    v = O.view(puts(), 20000.0, est, limit_left=5000)
    t, b, pr, _ = O.words("final", est, v, puts(), {"pct": 0.65}, date(2030, 1, 3), 5000)
    assert t.startswith("Before the open: NIFTY +0.71% likely · your book −₹") and pr == 4
    assert "Up at the open:" in b and "GIFT Nifty +0.65% since 15:30." in b and "right 71 in 100" in b and "Hurts most: 20000 PE ×150" in b
    ev = O.estimate(MODEL, {"es": 2.0}, "20:30")
    t, b, pr, _ = O.words("evening", ev, O.view(puts(), 20000.0, ev), puts(), None, date(2030, 1, 3), 5000)
    assert "Too early to call the gap" in b and "If NIFTY opens −1%" in b and pr == 3
    au = {**est, "check": "auction", "pct": 0.8, "p10": 0.8, "p90": 0.8, "errors": [0.0]}
    t, b, pr, _ = O.words("auction", au, O.view(puts(), 20000.0, au), puts(), None, date(2030, 1, 3), 5000)
    assert t.startswith("NIFTY opens +0.80% (pre-open auction): your book −₹")


def test_gift_nifty_is_the_nearest_future_with_a_price():
    js = {"data": [{"INSTRUMENTTYPE": "FUTIDX", "SYMBOL": "NIFTY", "EXPIRYDATE": "25-Jan-2030", "LASTPRICE": 20150, "TIMESTMP": "x"},
                   {"INSTRUMENTTYPE": "FUTIDX", "SYMBOL": "NIFTY", "EXPIRYDATE": "28-Dec-2029", "LASTPRICE": 20090, "TIMESTMP": "y", "CLOSE": 20070},
                   {"INSTRUMENTTYPE": "OPTIDX", "SYMBOL": "NIFTY", "EXPIRYDATE": "28-Dec-2029", "LASTPRICE": 5, "TIMESTMP": "z"}]}
    assert O.gift_parse(js) == {"px": 20090.0, "expiry": "2029-12-28", "at": "y", "close": 20070.0}
    assert O.gift_parse({"data": []}) is None


def test_the_real_model_file_has_every_check_time():
    m = O.load_model(Path(__file__).resolve().parents[1] / "docs/models/overnight_gap.json")
    assert set(m["checks"]) == {"18:30", "21:30", "00:30", "06:45", "08:45"}
    assert all(len(c["errors"]) == 40 and c["test"]["days"] > 200 for c in m["checks"].values())
