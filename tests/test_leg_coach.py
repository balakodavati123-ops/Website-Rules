"""The position coach (backend/leg_coach.py): a straddle or strangle run as one trade, clear phone alerts, one voice with the exit plan."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import exit_plan as EXT  # noqa: E402
import leg_coach as LC  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
RULE = {"win": 0.3, "trail": 0.1, "loser": "cost", "stop": None}
CE, PE = "NIFTY|2026-12-15|26000|CE", "NIFTY|2026-12-15|26000|PE"


@pytest.fixture(autouse=True)
def the_pair_rule(monkeypatch):
    """The pair rule is off for your positions since 28 Dec 2026 (tests/test_one_word.py); these tests keep it working for when it is turned on."""
    monkeypatch.setattr(LC, "PAIRS", True)


def row(kind, qty, avg, strike=26000, realized=0.0, sid=None):
    return {"symbol": "NIFTY", "kind": kind, "strike": strike, "expiry": "2026-12-15", "qty": qty, "avg": avg, "ltp": avg, "realized": realized,
            "security_id": sid or (1 if kind == "CE" else 2)}


def pair():
    return LC._new_pair({"key": CE, "name": "26000 CE", "avg": 100.0, "qty": 65, "expiry": "2026-12-15"},
                        {"key": PE, "name": "26000 PE", "avg": 100.0, "qty": 65, "expiry": "2026-12-15"})


def test_a_call_and_a_put_on_one_expiry_are_one_trade():
    op, shut = LC.legs_from({"positions": [row("CE", 65, 104.0), row("PE", 65, 98.0), row("CE", 130, 50.0, strike=26100)]})
    P = LC.match_pairs({}, op, shut)
    assert len(P) == 1 and P[0]["ce"] == CE and P[0]["pe"] == PE and P[0]["entry"] == {CE: 104.0, PE: 98.0}
    op, shut = LC.legs_from({"positions": [row("CE", 65, 104.0), row("PE", 130, 98.0)]})
    assert LC.match_pairs({}, op, shut) == []                       # different sizes: two singles


def test_a_leg_whose_partner_you_sold_today_is_rebuilt_as_the_second_half():
    op, shut = LC.legs_from({"positions": [row("CE", 65, 104.0), row("PE", 0, 150.0, realized=3250.0)]})
    P = LC.match_pairs({}, op, shut)
    assert P and P[0]["win"] == PE and P[0]["sold"][PE]["rs"] == 3250.0
    acts = LC.plan_pair(P[0], {CE: 80.0}, RULE, "13:00", {CE}, {PE: 3250.0})
    floor = 104.0 - 3250.0 / 65
    assert acts[CE]["action"] == "HOLD" and acts[CE]["level_up"] == 104.0 and abs(acts[CE]["level_down"] - floor) < 0.01


def test_winner_trail_then_the_other_leg_at_cost():
    p = pair()
    a = LC.plan_pair(p, {CE: 90.0, PE: 110.0}, RULE, "11:00")
    assert a[CE]["action"] == a[PE]["action"] == "HOLD" and p["win"] is None and a[PE]["level_up"] == 130.0
    LC.plan_pair(p, {CE: 80.0, PE: 131.0}, RULE, "11:10")
    assert p["win"] == PE                                           # up 31%: the winner
    a = LC.plan_pair(p, {CE: 75.0, PE: 150.0}, RULE, "11:20")
    assert a[PE]["action"] == "HOLD" and a[PE]["level_down"] == 135.0 and a[CE]["action"] == "HOLD"
    a = LC.plan_pair(p, {CE: 76.0, PE: 134.0}, RULE, "11:30")
    assert a[PE]["action"] == "SELL" and a[PE]["urgent"] and p["sold"][PE]["rs"] == 34.0 * 65
    a = LC.plan_pair(p, {CE: 80.0}, RULE, "11:31", {CE})            # you sold the put: the call's plan
    assert a[CE]["action"] == "HOLD" and a[CE]["level_up"] == 100.0 and a[CE]["level_down"] == 66.0
    a = LC.plan_pair(p, {CE: 100.5}, RULE, "12:00", {CE})
    assert a[CE]["action"] == "SELL" and "back to its buy price" in a[CE]["why"]


def test_the_other_leg_is_cut_where_the_pair_is_back_to_zero():
    p = pair()
    LC.plan_pair(p, {CE: 70.0, PE: 140.0}, RULE, "11:00")
    LC.plan_pair(p, {CE: 70.0, PE: 125.0}, RULE, "11:05")           # 10% off 140: sold at 125, locks 25 a unit
    a = LC.plan_pair(p, {CE: 74.0}, RULE, "11:06", {CE})
    assert a[CE]["action"] == "SELL" and "back to zero" in a[CE]["why"]   # 74 is below 100 - 25 = 75


def order(sid, side, hm, qty=65):
    return {"security_id": str(sid), "side": side, "time": hm + ":00", "filled": qty, "status": "SUCCESS", "name": "NIFTY"}


def test_your_orders_decide_what_was_carried_not_the_desks_memory():
    """24 Dec 2026: a call sold after 15:31 and bought again the next morning was taken for a carried one, so no desk ran it."""
    old = {"day": "2026-12-23", "legs": [{"key": CE}, {"key": PE}], "pairs": []}
    now = datetime(2026, 12, 24, 10, 30, tzinfo=IST)
    br = {"orders_ok": True, "positions": [row("CE", 65, 133.0), row("PE", 0, 147.0, realized=2000.0)], "orders": [order(1, "BUY", "09:54"), order(2, "BUY", "09:53"), order(2, "SELL", "10:23")]}
    q = {CE: (110.0, 111.0, 110.0)}
    b, _ = LC.step(now, br, q, dict(old), {**RULE, "loser": "hold"}, {"lines": [], "tilt": 0})
    assert CE not in b["carried"] and b["pairs"][0]["win"] == PE and b["legs"][0]["pair"]
    b, _ = LC.step(now, {**br, "orders": []}, q, {"day": "2026-12-24", "legs": [], "pairs": []}, RULE, {"lines": [], "tilt": 0})
    assert b["carried"] == [CE] and not b["pairs"]                 # no buy today: it is from an earlier day, even when the desk forgot
    b, _ = LC.step(now, {**br, "orders": [], "orders_ok": False}, q, dict(old), RULE, {"lines": [], "tilt": 0})
    assert CE in b["carried"]                                       # no order list: what was held yesterday


def test_the_partner_is_the_leg_held_at_the_same_time():
    pos = [row("CE", 65, 133.0), row("PE", 0, 147.0, realized=2000.0), row("PE", 0, 173.0, strike=26100, realized=2100.0, sid=3), row("PE", 0, 136.0, strike=25950, realized=100.0, sid=4)]
    od = [order(1, "BUY", "09:54"), order(2, "BUY", "09:53"), order(2, "SELL", "10:23"), order(3, "BUY", "09:17"), order(3, "SELL", "09:48"), order(4, "BUY", "10:36"), order(4, "SELL", "11:03")]
    op, shut = LC.legs_from({"orders_ok": True, "positions": pos, "orders": od})
    assert [p["pe"] for p in LC.match_pairs({}, op, shut)] == [PE]


def test_a_leg_left_alone_says_the_same_sell_as_the_one_trade():
    now, q, why = datetime(2026, 12, 24, 12, 30, tzinfo=IST), {CE: (110.0, 111.0, 110.0), PE: (100.0, 101.0, 100.0)}, {CE: "it bets against the 2-hour call"}
    od = [order(1, "BUY", "09:54"), order(2, "BUY", "09:53")]
    half = {"orders_ok": True, "positions": [row("CE", 65, 133.0), row("PE", 0, 147.0, realized=2000.0)], "orders": od + [order(2, "SELL", "10:23")]}
    b, p = LC.step(now, half, q, {}, {**RULE, "loser": "hold"}, {"lines": [], "tilt": 0}, None, {}, why)
    assert b["legs"][0]["action"] == "SELL" and b["legs"][0]["why"] == why[CE] and not p                      # the phone has heard it from the trade desk
    b, _ = LC.step(now, {"orders_ok": True, "positions": [row("CE", 65, 133.0)], "orders": od[:1]}, q, {}, RULE, {"lines": [], "tilt": 0}, None, {CE: {"action": "HOLD", "why": "x"}}, why)
    assert b["legs"][0]["action"] == "SELL"
    b, _ = LC.step(now, {"orders_ok": True, "positions": [row("CE", 65, 133.0), row("PE", 65, 116.0)], "orders": od}, q, {}, RULE, {"lines": [], "tilt": 0}, None, {}, why)
    assert [l["action"] for l in b["legs"]] == ["HOLD", "HOLD"]     # a straddle with both legs open keeps its own rule


def test_a_call_sold_and_bought_again_is_a_new_trade():
    """28 Dec 2026: the coach sold a call bought again at 187 because the first one, bought at 157.50, had been a winner."""
    rule, up = {**RULE, "loser": "hold"}, {"lines": [], "tilt": 0}
    at = lambda h, m: datetime(2026, 12, 28, h, m, tzinfo=IST)                                                    # noqa: E731
    od = [order(1, "BUY", "10:36"), order(2, "BUY", "10:21")]
    b, _ = LC.step(at(10, 37), {"orders_ok": True, "positions": [row("CE", 65, 150.0), row("PE", 65, 45.0)], "orders": od}, {CE: (200.0, 201.0, 200.0), PE: (40.0, 41.0, 40.0)}, {}, rule, up)
    assert b["pairs"][0]["win"] == CE and set(LC.both_open(b, "2026-12-28")) == {CE, PE}
    od = od + [order(1, "SELL", "10:54"), order(1, "BUY", "11:00")]
    two = {"orders_ok": True, "positions": [row("CE", 65, 190.0, realized=1600.0), row("PE", 65, 45.0)], "orders": od}
    b, p = LC.step(at(11, 1), two, {CE: (175.0, 176.0, 175.0), PE: (32.0, 33.0, 32.0)}, b, rule, up)
    assert b["pairs"][0]["win"] is None and b["pairs"][0]["entry"][CE] == 190.0 and b["pairs"][0]["peak"][CE] == 175.0
    assert [l["action"] for l in b["legs"]] == ["HOLD", "HOLD"] and not [x for x in p if x[0].startswith("SELL")]
    json.dumps(b)


def test_adding_to_one_leg_ends_the_pair():
    """The pair rule was tested on equal sizes: with 2 puts against 1 call each leg follows its own plan, and the one trade's SELL counts."""
    rule, up, now = {**RULE, "loser": "hold"}, {"lines": [], "tilt": 0}, datetime(2026, 12, 28, 10, 50, tzinfo=IST)
    q, od = {CE: (170.0, 171.0, 170.0), PE: (35.0, 36.0, 35.0)}, [order(1, "BUY", "10:36"), order(2, "BUY", "10:21")]
    b, _ = LC.step(now, {"orders_ok": True, "positions": [row("CE", 65, 157.0), row("PE", 65, 45.0)], "orders": od}, q, {}, rule, up)
    od = od + [order(2, "BUY", "10:48")]
    b, _ = LC.step(now, {"orders_ok": True, "positions": [row("CE", 65, 157.0), row("PE", 130, 40.0)], "orders": od}, q, b, rule, up, None, {}, {PE: "against your rule"})
    assert not b["pairs"] and {l["name"]: l["action"] for l in b["legs"]} == {"26000 CE": "HOLD", "26000 PE": "SELL"} and not LC.both_open(b, "2026-12-28")
    od = od + [order(1, "SELL", "10:54")]                             # the call is sold in profit: 65 is not the partner of 130, and nothing divides by zero
    b, _ = LC.step(now, {"orders_ok": True, "positions": [row("CE", 0, 180.0, realized=1500.0), row("PE", 130, 40.0)], "orders": od}, q, b, rule, up)
    assert not b["pairs"]
    b, _ = LC.step(now, {"orders_ok": True, "positions": [row("CE", 0, 180.0, realized=1500.0), row("PE", 65, 45.0)], "orders": [o for o in od if o["time"] != "10:48:00"]}, q, {}, rule, up)
    assert b["pairs"][0]["win"] == CE and b["pairs"][0]["qty"] == 65 and b["legs"][0]["action"] == "HOLD"


def test_two_round_trips_of_65_are_not_the_partner_of_130():
    """65 sold twice is two trades of 65, not one of 130; a pair already made that way is dropped."""
    now, q = datetime(2026, 12, 28, 11, 20, tzinfo=IST), {PE: (30.0, 31.0, 30.0)}
    od = [order(2, "BUY", "10:21"), order(1, "BUY", "10:36"), order(2, "BUY", "10:48"), order(1, "SELL", "10:54"), order(1, "BUY", "11:00"), order(1, "SELL", "11:12")]
    br = {"orders_ok": True, "positions": [row("CE", 0, 170.0, realized=400.0), row("PE", 130, 40.0)], "orders": od}
    assert LC.legs_from(br)[1][0]["sold_qty"] == [65, 65]
    ce, pe = LC.legs_from(br)[1][0], LC.legs_from(br)[0][0]
    bad = {**LC._new_pair(ce, pe, "2026-12-28"), "qty": 130, "win": CE, "sold": {CE: {"rs": 400.0, "at": None, "by": "you"}}}
    for book in ({}, {"day": "2026-12-28", "legs": [], "pairs": [bad]}):
        b, _ = LC.step(now, br, q, book, {**RULE, "loser": "hold"}, {"lines": [], "tilt": 0})
        assert not b["pairs"] and [l["name"] for l in b["legs"]] == ["26000 PE"]
    od = [order(1, "BUY", "10:36", 130), order(2, "BUY", "10:37", 130), order(1, "SELL", "10:54"), order(1, "SELL", "10:55")]        # sold in two pieces: still one trade
    assert LC.legs_from({**br, "orders": od})[1][0]["sold_qty"] == [65, 130]


def test_out_by_1515_and_the_pair_stop():
    p = pair()
    a = LC.plan_pair(p, {CE: 95.0, PE: 98.0}, RULE, "15:15")
    assert a[CE]["action"] == a[PE]["action"] == "SELL"
    p = pair()
    a = LC.plan_pair(p, {CE: 60.0, PE: 70.0}, {**RULE, "stop": 0.3}, "11:00")
    assert a[CE]["action"] == a[PE]["action"] == "SELL" and "down 30%" in a[CE]["why"]


def test_a_sell_you_have_not_done_keeps_being_said():
    p = pair()
    LC.plan_pair(p, {CE: 70.0, PE: 140.0}, RULE, "11:00")
    a = LC.plan_pair(p, {CE: 70.0, PE: 125.0}, RULE, "11:05")
    assert a[PE]["action"] == "SELL"
    a = LC.plan_pair(p, {CE: 70.0, PE: 128.0}, RULE, "11:06", {CE, PE})
    assert a[PE]["action"] == "SELL" and "still held" in a[PE]["why"]


def _now(hm):
    return datetime(2026, 12, 15, int(hm[:2]), int(hm[3:]), tzinfo=IST)


def test_the_phone_hears_changes_sells_and_reminders_not_noise():
    broker = {"ok": True, "positions": [row("CE", 65, 100.0), row("PE", 65, 100.0)]}
    eye = {"tilt": -1, "lines": ["Heaviest stocks: sellers in control"]}
    q = lambda c, p: {CE: (c, c + 0.5, c), PE: (p, p + 0.5, p)}    # noqa: E731
    book, pushes = LC.step(_now("10:00"), broker, q(95, 104), {}, RULE, eye)
    assert len(pushes) == 2 and all(t.startswith("HOLD NIFTY") for t, *_ in pushes)
    book, pushes = LC.step(_now("10:01"), broker, q(94, 105), book, RULE, eye)
    assert pushes == []                                             # nothing changed
    book, pushes = LC.step(_now("10:10"), broker, q(80, 140), book, RULE, eye)
    book, pushes = LC.step(_now("10:11"), broker, q(80, 125), book, RULE, eye)
    sells = [p for p in pushes if p[0].startswith("SELL NIFTY 26000 PE")]
    assert sells and sells[0][2] == 5 and "NOW" in sells[0][0] and "market: with this leg" in sells[0][1] and "Alert only" in sells[0][1]
    book, pushes = LC.step(_now("10:13"), broker, q(80, 126), book, RULE, eye)
    assert not [p for p in pushes if p[0].startswith("SELL NIFTY 26000 PE")]   # reminders every 5 minutes, not every pass
    book, pushes = LC.step(_now("10:16"), broker, q(80, 126), book, RULE, eye)
    assert [p for p in pushes if p[0].startswith("SELL NIFTY 26000 PE")]
    assert {l["key"]: l["action"] for l in book["legs"]}[PE] == "SELL"


def test_single_options_keep_the_tested_exit_plan():
    broker = {"ok": True, "positions": [row("CE", 65, 100.0, strike=26100)]}
    k = "NIFTY|2026-12-15|26100|CE"
    book, pushes = LC.step(_now("10:00"), broker, {k: (90, 91, 90)}, {}, RULE, {"tilt": 0, "lines": []},
                           singles_advice={k: {"action": "SELL", "why": "the plan's stop traded"}})
    assert book["legs"][0]["action"] == "SELL" and book["legs"][0]["pair"] is None and pushes == []   # its alerts come from the exit plan


def test_the_exit_plan_goes_quiet_on_legs_the_coach_runs():
    broker = {"ok": True, "open": [row("CE", 65, 100.0) | {"ltp": 50.0}]}
    now = _now("11:00")
    _, loud = EXT.step(now, broker, 26000.0, {}, {}, set())
    _, hush = EXT.step(now, broker, 26000.0, {}, {}, set(), quiet={CE})
    assert loud and not hush


def test_too_many_orders_get_one_pause_alert_an_hour():
    orders = [{"time": f"14:{m:02d}:00", "name": "NIFTY 15 DEC 25850 PE", "status": "SUCCESS"} for m in range(0, 30, 3)]
    sent = {}
    a = LC.churn({"orders": orders}, _now("14:29"), sent)
    assert a and a[0].startswith("PAUSE: 10 option orders")
    assert LC.churn({"orders": orders}, _now("14:40"), sent) is None


def test_the_gods_eye_view():
    ob = {"day": "2026-12-15", "now": {"side": -1, "book": -0.4}, "floor": {"strategist": {"rule": "BUY PUTS", "call": "BUY PUTS · sellers in control"}}}
    q = {"ok": True, "day": "2026-12-15", "close": [25700.0, 25820.0, 25950.0]}
    ch = {"day": "2026-12-15", "epm": {"moves": {"today": 160.0}}}
    E = LC.eye(ob, q, ch, 26000.0, "2026-12-15")
    assert E["tilt"] == -1 and any("sellers in control" in x for x in E["lines"]) and any("Quantum" in x for x in E["lines"]) and any("±160" in x for x in E["lines"])
    assert LC.eye({}, {}, {}, None, "2026-12-15")["tilt"] == 0


def test_the_rule_file_and_defaults(tmp_path):
    assert LC.load_rule(tmp_path / "missing.json")["win"] == LC.DEFAULT["win"]
    f = tmp_path / "r.json"
    f.write_text('{"live": {"win": 0.75, "trail": 0.3, "loser": "zero", "stop": 0.3}, "text": "t"}')
    r = LC.load_rule(f)
    assert (r["win"], r["trail"], r["loser"], r["stop"], r["text"]) == (0.75, 0.3, "zero", 0.3, "t")
    assert "expiry_day" not in r
    f.write_text('{"live": {"win": 0.75}, "expiry_day": {"win": 1.0, "loser": "both"}}')
    r = LC.load_rule(f)
    assert r["win"] == 0.75 and r["expiry_day"]["win"] == 1.0 and r["expiry_day"]["loser"] == "both" and r["expiry_day"]["trail"] == LC.DEFAULT["trail"]


def test_a_pair_stays_with_the_coach_until_both_legs_are_gone():
    broker = {"ok": True, "positions": [row("CE", 65, 100.0), row("PE", 65, 100.0)]}
    q = {CE: (90, 90.5, 90), PE: (95, 95.5, 95)}
    book, pushes = LC.step(_now("15:16"), broker, q, {}, RULE, {"tilt": 0, "lines": []}, singles_advice={CE: {"action": "HOLD"}, PE: {"action": "HOLD"}})
    assert {l["action"] for l in book["legs"]} == {"SELL"}
    book, _ = LC.step(_now("15:22"), broker, q, book, RULE, {"tilt": 0, "lines": []}, singles_advice={CE: {"action": "HOLD"}, PE: {"action": "HOLD"}})
    assert {l["action"] for l in book["legs"]} == {"SELL"} and all(l["pair"] for l in book["legs"])   # not handed back to the single plan
    book, _ = LC.step(_now("15:25"), {"ok": True, "positions": []}, {}, book, RULE, {"tilt": 0, "lines": []})
    assert book["pairs"][0]["status"] == "DONE" if book["pairs"] else True
