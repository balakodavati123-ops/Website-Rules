"""The day exit (backend/day_exit.py) for options bought today, the swing desk (backend/swing_desk.py), and that every desk says the same SELL."""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import day_exit as DX       # noqa: E402
import exit_plan as XP      # noqa: E402
import quantum as QM        # noqa: E402
import swing_desk as SW     # noqa: E402
import trade_call as TC     # noqa: E402
import trend_call as T      # noqa: E402

IST = TC.IST
KEY = "NIFTY|2026-12-29|25000|PE"


def at(hm, d=24):
    return datetime(2026, 12, d, int(hm[:2]), int(hm[3:]), tzinfo=IST)


def leg(px, kind="PE", avg=100.0, qty=65, key=None):
    return {"key": key or KEY.replace("PE", kind), "name": f"25000 {kind}", "kind": kind, "qty": qty, "avg": avg, "px": px}


def run(path, turn=60.0, kind="PE", st=None, skip=None):
    """path: [(hm, option price, NIFTY)]"""
    st, out = st or {}, []
    for hm, px, spot in path:
        st, p = DX.step(st, at(hm), [leg(px, kind)] if px else [], spot, turn, skip)
        out += p
    return st, out


def test_stop_lock_and_level():
    assert DX.level(100, 114) == (70.0, "STOP") and DX.level(100, 130) == (115.0, "LOCK")
    assert DX.verdict(100, 70, 100, 1, None, None, None) == "STOP" and DX.verdict(100, 70.5, 100, 1, None, None, None) is None
    assert DX.verdict(100, 115, 130, 1, None, None, None) == "LOCK"
    assert DX.verdict(100, 100, 100, 1, 24940, 25000, 60) == "TURN" and DX.verdict(100, 100, 100, -1, 24940, 25000, 60) is None
    assert DX.verdict(100, 100, 100, -1, 25060, 25000, 60) == "TURN"
    assert DX.verdict(100, 100, 100, 1, 25000, 25000, 60, "15:12") == "TIME" and DX.verdict(100, 100, 100, 1, 25000, 25000, 60, "15:11") is None
    assert DX.turn_points(0.6, 25000.0) == 60.0 and DX.turn_points(None, 25000.0) is None


def test_a_reversal_sells_the_put_once_then_reminds_and_stays_a_sell():
    st, p = run([("10:00", 100, 25000), ("10:20", 112, 24950), ("10:40", 101, 25011)])
    assert len(p) == 1 and p[0][0] == "SELL 25000 PE @ ₹101.00 · NIFTY has turned against it" and "61 points from 24,950" in p[0][1] and p[0][2] == 5
    st, p = run([("10:41", 104, 24990), ("10:49", 104, 24990)], st=st)                      # it bounces back: still a SELL, no new message yet
    assert not p and st["pos"][KEY]["sell"]["why"] == "TURN"
    st, p = run([("10:50", 104, 24990), ("11:00", 104, 24990), ("11:10", 104, 24990), ("11:20", 104, 24990)], st=st)
    assert [x[0][:10] for x in p] == ["STILL SELL"] * 2                                      # three messages in all, then quiet
    st, p = run([("11:30", None, 24990)], st=st)
    assert not p and not st["pos"][KEY]["open"] and st["sold"][0]["to"] == "11:30"
    json.dumps(st)


def test_the_gain_is_locked_and_the_phone_hears_the_new_stop():
    st, p = run([("10:00", 100, 25000), ("10:20", 120, 24950), ("10:30", 126, 24940), ("10:40", 141, 24900), ("10:50", 120, 24930)])
    assert [x[0].split(" · ")[0] for x in p] == ["MOVE STOP to ₹110.00", "MOVE STOP to ₹120.50", "SELL 25000 PE @ ₹120.00"] and "half of that gain is gone" in p[2][1]


def test_time_stop_and_no_alerts_when_the_market_is_shut():
    st, p = run([("15:00", 100, 25000), ("15:12", 101, 25000)])
    assert len(p) == 1 and "out by 15:15, not overnight" in p[0][0]
    assert run([("09:10", 60, 25000), ("15:31", 60, 25000)])[1] == []


def test_carried_pairs_and_other_desks_calls_are_left_alone():
    st, _ = run([("10:00", 100, 25000)])
    st, p = DX.step(st, at("09:20", 28), [leg(60)], 25000, 60)
    assert not p and st["carried"] == [KEY] and st["pos"] == {}                             # held from an earlier day: its own plan
    assert run([("10:00", 100, 25000), ("10:01", 60, 25000)], skip={KEY})[1] == []
    st, p = run([("10:00", 100, 25000), ("10:30", None, 25000), ("11:00", 95, 25100)])       # sold and bought again: a new trade, levels start again
    assert not p and st["pos"][KEY]["from"] == "11:00" and st["pos"][KEY]["best_spot"] == 25100


def test_an_option_bought_again_the_next_morning_is_not_a_carried_one():
    st, _ = run([("15:00", 100, 25000)])                                                    # sold after the last pass of the day: still open in the state
    st, p = DX.step(st, at("09:55", 28), [{**leg(100), "today": True}], 25000, 60)
    assert st["pos"][KEY]["open"] and st["carried"] == []
    st, p = DX.step(st, at("10:20", 28), [{**leg(95), "today": True}], 25061, 60)
    assert p and p[0][0].startswith("SELL 25000 PE")
    st, p = DX.step({}, at("10:20", 28), [{**leg(50), "today": False}], 25061, 60)
    assert not p and st["pos"] == {}                                                        # your orders say it is from an earlier day


def test_every_desk_says_the_same_sell():
    pos = {"symbol": "NIFTY", "kind": "PE", "strike": 25000, "expiry": "2026-12-29", "qty": 65, "avg": 100.0, "ltp": 101.0, "name": "NIFTY 2026-12-29 25000 PE", "security_id": "1"}
    br = {"ok": True, "open": [pos], "buying_power": 20000.0}
    st, _ = run([("10:00", 100, 25000), ("10:20", 112, 24950)])
    book, p = XP.step(at("10:21"), br, 24950.0, {}, {}, set(), None, None, None, st)
    x = book["positions"][0]
    assert x["stop"] == 70.0 and x["advice"]["action"] == "HOLD" and "NIFTY rises to 25,010" in x["advice"]["why"] and "Plan for today: sell at Rs 70" in p[0][1].replace("₹", "Rs ").replace("70.00", "70")
    st, _ = run([("10:40", 101, 25011)], st=st)
    ov = DX.overlay(book, st, "2026-12-24")                                                 # before the exit plan's next pass
    assert ov["positions"][0]["advice"]["action"] == "SELL" and book["positions"][0]["advice"]["action"] == "HOLD"
    book, p = XP.step(at("10:41"), br, 25011.0, {}, book, set(), None, None, None, st)
    assert book["positions"][0]["advice"]["action"] == "SELL" and not [t for t in p if t[0].startswith(("Stop hit", "SELL"))]      # one voice: the day exit sent it
    plan = TC.plan({"p_up": 0.5, "direction": "NONE", "strength": "none", "right_in_100": 50, "proven": 0}, {}, br, ov, at("10:41"), "live")
    assert plan["steps"][0]["do"] == "SELL" and "come back 61 points" in plan["steps"][0]["why"]
    book, p = XP.step(at("09:20", 28), br, 25011.0, {}, book, set(), None, None, None, DX.step(st, at("09:20", 28), [], None, 60)[0])   # carried anyway
    assert book["positions"][0]["advice"]["action"] == "SELL" and "carrying it does not undo that" in book["positions"][0]["advice"]["why"]
    assert any(t[0].startswith("Still SELL at the open") and "The day exit said SELL" in t[1] for t in p)


def test_a_position_the_exit_plan_has_not_seen_yet_is_in_the_overlay():
    st, _ = run([("10:00", 100, 25000), ("10:01", 60, 25000)])
    o = DX.overlay({}, st, "2026-12-24")["positions"]
    assert o[0]["key"] == KEY and o[0]["advice"]["action"] == "SELL" and DX.overlay({}, st, "2026-12-28")["positions"] == []


# ------------------------------------------------------------------------------------------------------------------------ the swing desk
def test_swings_turn_only_after_the_full_move_back():
    c = [25000, 25030, 25050, 25000, 24989, 24950, 24930, 24980, 24991, 25020]
    assert SW.swings(c, 60) == [(4, -1, 25050, 2), (8, 1, 24930, 6)]
    assert SW.swings([25000, 25010, 24990], 60) == []


def _day(path, turn=60.0):
    st = SW.restore({}, "2026-12-24")
    for m in range(5, len(path)):
        bars = [(x, x, x, x) for x in path[:m + 1]]
        s = path[m]
        L = {(k, t): {"key": f"{k}{t}", "bid": round(max(2, 100 + (1 if t == "CE" else -1) * (s - k) * 0.5) - 0.2, 2), "ask": round(max(2, 100 + (1 if t == "CE" else -1) * (s - k) * 0.5) + 0.2, 2)}
             for k in range(24500, 25550, 50) for t in ("CE", "PE")}
        q = lambda ks: {x: next(((o["bid"], o["ask"]) for o in L.values() if o["key"] == x), (None, None)) for x in ks}       # noqa: E731,B023
        st = SW.step(st, at("09:16") + timedelta(minutes=m), bars, turn, L, "2026-12-29", q, 65, QM.charges)
    return st


def test_a_turn_opens_a_paper_trade_and_the_next_turn_closes_it():
    down, up = [25000 - 4 * i for i in range(40)], [24844 + 4 * i for i in range(1, 60)]
    st = _day([25000] * 20 + down + up)
    n, t = st["now"], st["trades"]
    assert n["side"] == 1 and n["from"] == 24844 and n["flip"] == n["best"] - 60 and n["turns"] == 2
    assert t[0]["side"] == "PUT" and t[0]["why"] in ("LOCK", "TURN") and t[0]["rs"] > 0 and st["active"]["side"] == "CALL"
    pub = SW.public(st, {"swing": {"n": 1}}, None)
    assert pub["today_rs"] == t[0]["rs"] and pub["live"]["n"] == 1 and pub["yours"] == []
    nxt = SW.restore(json.loads(json.dumps(st)), "2026-12-28")
    assert nxt["trades"] == [] and nxt["record"] == [{"day": "2026-12-24", "side": "PUT", "rs": t[0]["rs"]}] and SW.restore(st, "2026-12-24") is st


def test_nothing_is_bought_on_an_old_turn_after_a_restart():
    path = [25000] * 20 + [25000 - 4 * i for i in range(40)]
    st = SW.restore({}, "2026-12-24")
    st = SW.step(st, at("10:20"), [(x,) * 4 for x in path], 60.0, {(24850, "PE"): {"key": "a", "bid": 100, "ask": 101}}, "2026-12-29", lambda ks: {}, 65, QM.charges)
    assert st["now"]["side"] == -1 and st["active"] is None and st["acted"] > 0


def test_the_published_record_says_what_the_words_say():
    m = json.loads((ROOT / "docs/models/day_exit.json").read_text())
    assert m["neutral"]["n"] > 50000 and m["hold"]["avg_rs"] < m["neutral"]["avg_rs"] < 0                 # better than holding, still no profit without an edge
    assert m["neutral"]["worst5_rs"] > 0.6 * m["hold"]["worst5_rs"] and m["neutral"]["gave_back_pct"] < 2 < 30 < m["hold"]["gave_back_pct"]
    assert m["swing"]["avg_rs"] < 0 and m["swing"]["since_jul_2025"]["avg_rs"] < 0                        # why the swing desk never sends a BUY
    assert date.fromisoformat(m["to"]) >= date(2026, 12, 1) and T.day_vol([25000 + 50 * (i % 2) for i in range(21)]) == pytest.approx(0.35, abs=0.01)
