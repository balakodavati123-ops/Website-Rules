"""Your recovery, watched (backend/loss_guard.py BACK NEAR COST / LOCK IT), a stop that buying more cannot reset (backend/exit_plan.py),
and a call+put pair that ends with its day (backend/leg_coach.py). Every number here is made up."""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import exit_plan as XP          # noqa: E402
import leg_coach as LC          # noqa: E402
import loss_guard as LG         # noqa: E402

IST = ZoneInfo("Asia/Kolkata")


def _at(s):
    return datetime.fromisoformat(s).replace(tzinfo=IST)


# ------------------------------------------------------------------------------------------------ loss_guard: BACK NEAR COST, LOCK IT
def _b(real, unreal, names=("25000 PE",)):
    return {"ok": True, "funds": {"realized_pnl": real, "unrealized_pnl": unreal}, "open": [{"name": n, "qty": 50} for n in names], "orders": []}


def _day(unreal_close=-12000.0):
    """Yesterday's last read after the open, then a fresh day."""
    st, _ = LG.step({}, _at("2026-11-02T15:29"), _b(0, unreal_close))
    return st


def test_back_near_cost_fires_once_after_two_reads_when_the_book_was_deep_under_cost():
    st = _day(-12000.0)
    st, p = LG.step(st, _at("2026-11-03T09:16"), _b(0, -15000.0))
    assert p == [] and st["cost_armed"] and st["book_low"] == -15000.0
    st, p = LG.step(st, _at("2026-11-03T09:30"), _b(0, -800.0))
    assert p == []                                                   # one read is not enough
    st, p = LG.step(st, _at("2026-11-03T09:31"), _b(0, -400.0))
    assert [t for t, *_ in p] == ["BACK NEAR COST: your positions are -₹400 vs what you paid"]
    assert "-₹15,000 at their worst (09:16)" in p[0][1] and "Today +₹11,600" in p[0][1]
    st, p = LG.step(st, _at("2026-11-03T09:32"), _b(0, -300.0))
    assert p == []                                                   # not again while it stays near cost


def test_a_deep_close_yesterday_arms_it_even_when_today_opens_better():
    st = _day(-12000.0)
    st, p = LG.step(st, _at("2026-11-03T09:15"), _b(0, -4000.0))     # a kinder open: never ₹5,000 under today
    assert p == [] and st["cost_armed"]
    st, _ = LG.step(st, _at("2026-11-03T09:36"), _b(0, -100.0))
    st, p = LG.step(st, _at("2026-11-03T09:37"), _b(0, -150.0))
    assert len(p) == 1 and "at their worst (yesterday's close)" in p[0][1]


def test_back_near_cost_needs_the_book_deep_first_and_rearms_after_sinking_again():
    st = _day(-2000.0)
    for m in (16, 17, 18):
        st, p = LG.step(st, _at(f"2026-11-03T09:{m}"), _b(0, -500.0))
        assert p == []                                               # never ₹5,000 under: nothing to recover
    st, _ = LG.step(st, _at("2026-11-03T10:00"), _b(0, -6000.0))
    st, _ = LG.step(st, _at("2026-11-03T10:01"), _b(0, -900.0))
    st, p = LG.step(st, _at("2026-11-03T10:02"), _b(0, -700.0))
    assert len(p) == 1 and st["cost_n"] == 1
    st, _ = LG.step(st, _at("2026-11-03T11:00"), _b(0, -7000.0))   # sank again
    st, _ = LG.step(st, _at("2026-11-03T11:30"), _b(0, -500.0))
    st, p = LG.step(st, _at("2026-11-03T11:31"), _b(0, -200.0))
    assert len(p) == 1 and st["cost_n"] == 2
    st, _ = LG.step(st, _at("2026-11-03T12:00"), _b(0, -8000.0))
    st, _ = LG.step(st, _at("2026-11-03T12:30"), _b(0, -500.0))
    st, p = LG.step(st, _at("2026-11-03T12:31"), _b(0, -200.0))
    assert p == []                                                   # two a day at most


def test_lock_it_fires_when_half_the_best_of_the_day_is_given_back():
    st = _day(-10000.0)
    st, _ = LG.step(st, _at("2026-11-03T09:20"), _b(0, -4000.0))    # today +6,000
    st, _ = LG.step(st, _at("2026-11-03T09:40"), _b(0, -2000.0))    # today +8,000: the best
    assert st["peak"] == 8000.0 and st["peak_at"] == "09:40"
    st, p = LG.step(st, _at("2026-11-03T09:50"), _b(0, -6500.0))    # +3,500: half gone, first read
    assert p == []
    st, p = LG.step(st, _at("2026-11-03T09:51"), _b(0, -6600.0))
    t = [x for x, *_ in p]
    assert t == ["LOCK IT: you were up ₹8,000 today, now +₹3,400"]
    assert "Best today +₹8,000 at 09:40" in p[0][1] and "not a market forecast" in p[0][1]
    st, p = LG.step(st, _at("2026-11-03T09:52"), _b(0, -7000.0))
    st, p2 = LG.step(st, _at("2026-11-03T09:53"), _b(0, -7100.0))
    assert p == [] and p2 == []                                      # once for that best
    st, _ = LG.step(st, _at("2026-11-03T11:00"), _b(0, 1000.0))     # a new best +11,000 (₹2,000+ above the last)
    st, _ = LG.step(st, _at("2026-11-03T11:10"), _b(0, -5000.0))
    st, p = LG.step(st, _at("2026-11-03T11:11"), _b(0, -5000.0))
    assert len(p) == 1 and st["lock_n"] == 2


def test_lock_it_needs_a_best_of_at_least_2000_and_market_hours():
    st = _day(-1000.0)
    st, _ = LG.step(st, _at("2026-11-03T09:20"), _b(0, 500.0))      # best +1,500
    for m in (30, 31, 32):
        st, p = LG.step(st, _at(f"2026-11-03T09:{m}"), _b(0, -900.0))
        assert p == []
    st = _day(-10000.0)
    st, _ = LG.step(st, _at("2026-11-03T08:50"), _b(0, 0.0))        # before the open: no peak, no alert
    assert st["peak"] == 0.0


def test_fast_reads_move_from_the_last_indmoney_read_and_skip_when_positions_change():
    st = _day(-10000.0)
    st, _ = LG.step(st, _at("2026-11-03T09:20"), _b(0, -9000.0))    # today +1,000, positions -9,000
    legs = [{"key": "A", "name": "25000 PE", "qty": 50, "avg": 200.0, "px": 20.0}]          # the live book: -9,000
    st, p = LG.fast(st, _at("2026-11-03T09:20"), legs)
    assert p == [] and st["fast_ref"] == -9000.0
    legs[0]["px"] = 182.0                                            # +8,100 since: positions -900, today +9,100
    st, p = LG.fast(st, _at("2026-11-03T09:21"), legs)
    assert st["fast"]["unreal"] == -900.0 and st["fast"]["pnl"] == 9100.0 and p == []
    st, p = LG.fast(st, _at("2026-11-03T09:21"), legs)
    assert [t for t, *_ in p] == ["BACK NEAR COST: your positions are -₹900 vs what you paid"]
    st, p = LG.fast(st, _at("2026-11-03T09:22"), legs + [{"key": "B", "name": "25100 CE", "qty": 50, "avg": 100.0, "px": 10.0}])
    assert p == [] and st["fast_sig"] == ["A:50", "B:50"]            # a new leg: counted from here, no jump
    st, p = LG.fast(st, _at("2026-11-03T09:22"), [{"key": "A", "name": "x", "qty": 50, "avg": 200.0, "px": None}])
    assert p == []                                                   # an unpriced leg: no read


def test_fast_waits_for_a_read_today():
    st, p = LG.fast(_day(), _at("2026-11-03T09:20"), [{"key": "A", "name": "x", "qty": 50, "avg": 1.0, "px": 2.0}])
    assert p == [] and st.get("fast_ref") is None


def test_recovery_alerts_are_not_buy_alerts():
    assert not LG.is_buy("LOCK IT: you were up ₹8,000 today, now +₹3,400")
    assert not LG.is_buy("BACK NEAR COST: your positions are -₹400 vs what you paid")


# ------------------------------------------------------------------------------------------------ exit_plan: a traded stop stays traded
def _row(n=400):
    ups, downs = ("20", "30", "50", "75", "100", "150", "200", "300"), ("20", "30", "40", "50", "70")
    return {"n": n, "touch_up_pct": dict(zip(ups, (80, 70, 55, 45, 38, 30, 22, 12))), "touch_down_pct": dict(zip(downs, (90, 85, 80, 72, 60))),
            "up_before_down_pct": {u: dict(zip(downs, (20, 30, 40, 50, 60))) for u in ups}, "expires_worthless_pct": 52.0,
            "settles_above_now_pct": 33.0, "hold_avg_pct": -4.0, "hold_median_pct": -100.0, "median_best_pct": 60.0, "halves_before_up50_pct": 54.0}


MODEL = {"odds": {f"{nl}|{tm}|{mb}": _row() for nl in range(1, 8) for tm in ("morning", "afternoon")
                  for mb in ("ITM 150+", "ITM 50-150", "ATM", "OTM 50-150", "OTM 150-250", "OTM 250-350", "OTM 350+")}}


def _pos(avg, ltp, qty, strike=25000, kind="PE", expiry="2026-11-10"):
    return {"symbol": "NIFTY", "segment": "DERIVATIVE", "kind": kind, "strike": strike, "expiry": expiry, "qty": qty, "avg": avg, "ltp": ltp,
            "name": f"NIFTY {expiry} {strike} {kind}", "security_id": "1"}


def test_buying_more_after_the_stop_keeps_the_sell_and_says_so():
    bk, _ = XP.step(_at("2026-11-03T09:20"), {"ok": True, "open": [_pos(200.0, 198.0, 50)]}, 25100, MODEL, {}, set())
    stop = bk["positions"][0]["stop"]
    assert stop == 120.0
    bk, p = XP.step(_at("2026-11-03T09:40"), {"ok": True, "open": [_pos(200.0, 110.0, 50)]}, 25200, MODEL, bk, set())
    assert any(t.startswith("Stop hit") for t, *_ in p) and bk["positions"][0]["stopped"]
    bk, p = XP.step(_at("2026-11-04T10:54"), {"ok": True, "open": [_pos(130.0, 60.0, 100)]}, 25300, MODEL, bk, set())   # bought 50 more at 60
    pl = bk["positions"][0]
    assert pl["stop"] == 120.0 and pl["stopped"] and pl["after_stop"]["qty_was"] == 50
    assert pl["advice"]["action"] == "SELL" and "does not reset it" in pl["advice"]["why"]
    assert [t for t, *_ in p if t.startswith("Still SELL:")] == ["Still SELL: 10 Nov 25000 PE, buying more did not reset its stop"]
    assert not any(t.startswith("Exit plan") for t, *_ in p)          # no fresh plan with a new stop
    bk, p = XP.step(_at("2026-11-04T10:55"), {"ok": True, "open": [_pos(130.0, 61.0, 100)]}, 25300, MODEL, bk, set())
    assert bk["positions"][0]["advice"]["action"] == "SELL" and not any(t.startswith("Still SELL:") for t, *_ in p)


def test_a_stop_from_an_earlier_day_is_repeated_once_at_the_open():
    bk, _ = XP.step(_at("2026-11-03T09:20"), {"ok": True, "open": [_pos(200.0, 198.0, 50)]}, 25100, MODEL, {}, set())
    bk, _ = XP.step(_at("2026-11-03T12:00"), {"ok": True, "open": [_pos(200.0, 110.0, 50)]}, 25200, MODEL, bk, set())
    bk, p = XP.step(_at("2026-11-04T09:15"), {"ok": True, "open": [_pos(200.0, 90.0, 50)]}, 25250, MODEL, bk, set())
    assert [t for t, *_ in p if t.startswith("Still SELL at the open")] == ["Still SELL at the open: 10 Nov 25000 PE"]
    assert "traded on Tue 03 Nov" in next(b for t, b, *_ in p if t.startswith("Still SELL at the open"))
    bk, p = XP.step(_at("2026-11-04T09:16"), {"ok": True, "open": [_pos(200.0, 91.0, 50)]}, 25250, MODEL, bk, set())
    assert not any(t.startswith("Still SELL") for t, *_ in p)
    bk, p = XP.step(_at("2026-11-04T09:20"), {"ok": True, "open": [_pos(200.0, 91.0, 50)]}, 25250, MODEL, bk, set(), quiet={"x"})
    assert bk["positions"][0]["advice"]["action"] == "SELL"


def test_a_plan_redone_before_this_fix_still_sells_when_an_earlier_stop_traded():
    """The 18 Dec case: the plan was already redone at the new buy price, but the sent log holds the old stop."""
    bk = {"positions": [], "sent": {"NIFTY|2026-11-10|25000|PE": ["plan:2026-11-03T09:20+05:30", "stop:2026-11-03T09:20+05:30"]}}
    bk, _ = XP.step(_at("2026-11-04T10:55"), {"ok": True, "open": [_pos(130.0, 60.0, 100)]}, 25300, MODEL, bk, set())
    bk["positions"][0]["stopped"] = False                            # as the old code saved it
    bk, _ = XP.step(_at("2026-11-04T11:30"), {"ok": True, "open": [_pos(130.0, 50.0, 100)]}, 25300, MODEL, bk, set())
    pl = bk["positions"][0]
    assert pl["stopped"] and pl["advice"]["action"] == "SELL" and "traded on Tue 03 Nov" in pl["advice"]["why"]


def test_selling_out_and_buying_again_is_a_new_trade():
    bk, _ = XP.step(_at("2026-11-03T09:20"), {"ok": True, "open": [_pos(200.0, 198.0, 50)]}, 25100, MODEL, {}, set())
    bk, _ = XP.step(_at("2026-11-03T09:40"), {"ok": True, "open": [_pos(200.0, 110.0, 50)]}, 25200, MODEL, bk, set())
    bk, _ = XP.step(_at("2026-11-03T09:45"), {"ok": True, "open": []}, 25200, MODEL, bk, set())        # sold
    bk, p = XP.step(_at("2026-11-03T11:00"), {"ok": True, "open": [_pos(105.0, 105.0, 50)]}, 25200, MODEL, bk, set())
    pl = bk["positions"][0]
    assert not pl["stopped"] and pl["stop"] == 63.0 and pl["advice"]["action"] != "SELL"


# ------------------------------------------------------------------------------------------------ leg_coach: a pair ends with its day
def _broker(rows):
    return {"ok": True, "positions": rows}


def _leg(strike, kind, avg, qty=50, realized=0.0, expiry="2026-11-10"):
    return {"symbol": "NIFTY", "kind": kind, "strike": strike, "expiry": expiry, "qty": qty, "avg": avg, "ltp": avg, "realized": realized,
            "security_id": f"{strike}{kind}"}


RULE = {"win": 0.3, "trail": 0.1, "loser": "hold", "stop": None}
CE, PE = "NIFTY|2026-11-10|25000|CE", "NIFTY|2026-11-10|25000|PE"


def test_a_pair_held_overnight_hands_its_leg_to_the_exit_plan_next_day(monkeypatch):
    monkeypatch.setattr(LC, "PAIRS", True)                                 # off for your positions since 28 Dec 2026 (tests/test_one_word.py)
    b = _broker([_leg(25000, "CE", 100.0), _leg(25000, "PE", 100.0)])
    bk, _ = LC.step(_at("2026-11-03T09:30"), b, {CE: (100, 101, 100), PE: (100, 101, 100)}, {}, RULE, {}, None)
    assert len(bk["pairs"]) == 1 and bk["pairs"][0]["day"] == "2026-11-03"
    b = _broker([_leg(25000, "CE", 100.0, qty=0, realized=1500.0), _leg(25000, "PE", 100.0)])   # you sold the call at a profit
    bk, _ = LC.step(_at("2026-11-03T10:30"), b, {PE: (80, 81, 80)}, bk, RULE, {}, None)
    assert next(l for l in bk["legs"] if l["key"] == PE)["action"] == "HOLD"   # the same-day pair rule
    adv = {PE: {"action": "SELL", "why": "the plan's stop Rs 60 has traded (tested rule)"}}
    b = _broker([_leg(25000, "PE", 100.0)])
    bk, p = LC.step(_at("2026-11-04T09:15"), b, {PE: (50, 51, 50)}, bk, RULE, {}, None, adv)
    leg = next(l for l in bk["legs"] if l["key"] == PE)
    assert bk["pairs"] == [] and leg["pair"] is None and leg["action"] == "SELL" and PE in bk["carried"]
    assert not any("HOLD" in t for t, *_ in p)                        # no HOLD from yesterday's pair


def test_legacy_pairs_without_a_day_end_at_once_and_carried_legs_are_not_paired_again(monkeypatch):
    monkeypatch.setattr(LC, "PAIRS", True)                                 # off for your positions since 28 Dec 2026 (tests/test_one_word.py)
    old = LC._new_pair({"key": CE, "name": "25000 CE", "avg": 100.0, "qty": 50, "expiry": "2026-11-10"},
                       {"key": PE, "name": "25000 PE", "avg": 100.0, "qty": 50, "expiry": "2026-11-10"})
    bk = {"day": "2026-11-04", "pairs": [old], "sent": {}, "legs": []}
    b = _broker([_leg(25000, "CE", 100.0), _leg(25000, "PE", 100.0)])
    bk, _ = LC.step(_at("2026-11-04T11:00"), b, {CE: (90, 91, 90), PE: (90, 91, 90)}, bk, RULE, {}, None)
    assert bk["pairs"] == [] and bk["ended"] == ["25000 CE + 25000 PE"] and set(bk["carried"]) == {CE, PE}
    bk, _ = LC.step(_at("2026-11-05T09:20"), b, {CE: (90, 91, 90), PE: (90, 91, 90)}, bk, RULE, {}, None)
    assert bk["pairs"] == []                                         # held from an earlier day: never paired again
    b2 = _broker([_leg(25000, "CE", 100.0), _leg(25000, "PE", 100.0), _leg(25100, "CE", 80.0), _leg(24900, "PE", 80.0)])
    q = {CE: (90, 91, 90), PE: (90, 91, 90), "NIFTY|2026-11-10|25100|CE": (80, 81, 80), "NIFTY|2026-11-10|24900|PE": (80, 81, 80)}
    bk, _ = LC.step(_at("2026-11-05T10:00"), b2, q, bk, RULE, {}, None)
    assert [p["name"] for p in bk["pairs"]] == ["25100 CE + 24900 PE"]   # a pair bought today is still run as one trade


def test_a_new_plan_says_what_the_stop_costs_and_flags_it_against_the_days_limit():
    bk, p = XP.step(_at("2026-11-03T09:20"), {"ok": True, "open": [_pos(200.0, 198.0, 100)]}, 25100, MODEL, {}, set(), {"loss_left": 5000.0})
    body = next(b for t, b, *_ in p if t.startswith("Exit plan"))
    assert "At the stop you lose Rs 8,000 on this position (100 x Rs 200 down to Rs 120)." in body
    assert "more than the Rs 5,000 left of today's loss limit" in body
    bk, p = XP.step(_at("2026-11-03T09:20"), {"ok": True, "open": [_pos(200.0, 198.0, 50, strike=24900)]}, 25100, MODEL, {}, set(), {"loss_left": 5000.0})
    body = next(b for t, b, *_ in p if t.startswith("Exit plan"))
    assert "At the stop you lose Rs 4,000" in body and "loss limit" not in body
