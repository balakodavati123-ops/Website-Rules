"""The position coach (backend/leg_coach.py): a straddle or strangle run as one trade, clear phone alerts, one voice with the exit plan."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import exit_plan as EXT  # noqa: E402
import leg_coach as LC  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
RULE = {"win": 0.3, "trail": 0.1, "loser": "cost", "stop": None}
CE, PE = "NIFTY|2026-12-15|25900|CE", "NIFTY|2026-12-15|25900|PE"


def row(kind, qty, avg, strike=25900, realized=0.0, sid=None):
    return {"symbol": "NIFTY", "kind": kind, "strike": strike, "expiry": "2026-12-15", "qty": qty, "avg": avg, "ltp": avg, "realized": realized,
            "security_id": sid or (1 if kind == "CE" else 2)}


def pair():
    return LC._new_pair({"key": CE, "name": "25900 CE", "avg": 100.0, "qty": 65, "expiry": "2026-12-15"},
                        {"key": PE, "name": "25900 PE", "avg": 100.0, "qty": 65, "expiry": "2026-12-15"})


def test_a_call_and_a_put_on_one_expiry_are_one_trade():
    op, shut = LC.legs_from({"positions": [row("CE", 65, 105.55), row("PE", 65, 99.15), row("CE", 130, 50.0, strike=26100)]})
    P = LC.match_pairs({}, op, shut)
    assert len(P) == 1 and P[0]["ce"] == CE and P[0]["pe"] == PE and P[0]["entry"] == {CE: 105.55, PE: 99.15}
    op, shut = LC.legs_from({"positions": [row("CE", 65, 105.55), row("PE", 130, 99.15)]})
    assert LC.match_pairs({}, op, shut) == []                       # different sizes: two singles


def test_a_leg_whose_partner_you_sold_today_is_rebuilt_as_the_second_half():
    op, shut = LC.legs_from({"positions": [row("CE", 65, 105.55), row("PE", 0, 156.0, realized=3695.25)]})
    P = LC.match_pairs({}, op, shut)
    assert P and P[0]["win"] == PE and P[0]["sold"][PE]["rs"] == 3695.25
    acts = LC.plan_pair(P[0], {CE: 80.0}, RULE, "13:00", {CE}, {PE: 3695.25})
    floor = 105.55 - 3695.25 / 65
    assert acts[CE]["action"] == "HOLD" and acts[CE]["level_up"] == 105.55 and abs(acts[CE]["level_down"] - floor) < 0.01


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
    sells = [p for p in pushes if p[0].startswith("SELL NIFTY 25900 PE")]
    assert sells and sells[0][2] == 5 and "NOW" in sells[0][0] and "market: with this leg" in sells[0][1] and "Alert only" in sells[0][1]
    book, pushes = LC.step(_now("10:13"), broker, q(80, 126), book, RULE, eye)
    assert not [p for p in pushes if p[0].startswith("SELL NIFTY 25900 PE")]   # reminders every 5 minutes, not every pass
    book, pushes = LC.step(_now("10:16"), broker, q(80, 126), book, RULE, eye)
    assert [p for p in pushes if p[0].startswith("SELL NIFTY 25900 PE")]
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
    _, loud = EXT.step(now, broker, 25900.0, {}, {}, set())
    _, hush = EXT.step(now, broker, 25900.0, {}, {}, set(), quiet={CE})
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
    E = LC.eye(ob, q, ch, 25900.0, "2026-12-15")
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
