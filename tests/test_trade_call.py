import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import trade_call as TC    # noqa: E402

IST = TC.IST
LIVE = datetime(2026, 12, 10, 11, 0, tzinfo=IST)


def chain(expiry="2026-12-15", atm=25700):
    def side(px):
        return {"key": f"NSE_FO|{px}", "ltp": px, "ask": px + 0.5, "bid": px - 0.5,
                "epm": {"today": {"target": px * 1.3, "stop": px * 0.7, "gain_rs": 1, "loss_rs": 1},
                        "session": {"target": px * 1.6, "stop": px * 0.4, "gain_rs": 1, "loss_rs": 1}}}
    return {"expiry": expiry, "atm": atm, "spot": 25710, "lot": 65, "rows": [{"k": atm, "ce": side(150.0), "pe": side(140.0)}]}


def broker(bp=40000.0, held=()):
    return {"ok": True, "buying_power": bp, "open": [{"symbol": "NIFTY", "kind": k, "strike": s, "expiry": "2026-12-15", "qty": 65, "avg": 100, "ltp": ltp,
                                                      "security_id": sid} for k, s, ltp, sid in held]}


def cs(direction, p):
    return {**TC.consensus([TC.voter("x", direction, p * 100 if direction == "UP" else (1 - p) * 100, 400)]), "direction": direction}


# ------------------------------------------------------------------ votes count only by what they have proven
def test_voter_weights_follow_the_measured_record():
    assert TC.voter("new", "UP", 70, 5)["weight"] == 0                      # too few tested days
    assert TC.voter("coin", "DOWN", 49, 300)["weight"] == 0                 # no better than a coin
    assert TC.voter("flat", "SIDEWAYS", 60, 300)["weight"] == 0             # no direction
    v = TC.voter("good", "bearish", 56, 400)
    assert v["direction"] == "DOWN" and v["weight"] == 20.0 and v["p_up"] == 0.44
    assert TC.voter("capped", "UP", 56, 4000)["weight"] == round(500 ** 0.5, 1)


def test_consensus_edge_lean_and_none():
    assert TC.consensus([TC.voter("a", "UP", 58, 400)])["strength"] == "edge"
    assert TC.consensus([TC.voter("a", "UP", 53.5, 400)])["strength"] == "lean"
    c = TC.consensus([TC.voter("a", "UP", 58, 400), TC.voter("b", "DOWN", 58, 400)])
    assert c["direction"] == "SIDEWAYS" and c["strength"] == "none" and c["proven"] == 2
    assert TC.consensus([TC.voter("a", "UP", None, None)])["p_up"] == 0.5


# ------------------------------------------------------------------ one plan for the account
def test_edge_in_the_window_buys_the_atm_option_sized_by_buying_power():
    p = TC.plan(cs("UP", 0.58), chain(), broker(bp=25000), {}, LIVE, "live")
    assert p["action"] == "BUY"
    buy = p["steps"][-1]
    assert buy["do"] == "BUY" and "25,700 CE" in buy["name"] and buy["lots"] == 2          # 0.9 x 25000 / (150.5 x 65) = 2.3 -> 2
    assert p["if_you_trade"] is None and p["capital"]["available"] == 25000


def test_held_option_against_an_edge_is_switched():
    p = TC.plan(cs("DOWN", 0.40), chain(), broker(bp=5000, held=[("CE", 25800, 120.0, "1")]), {}, LIVE, "live")
    assert p["action"] == "SWITCH"
    assert [s["do"] for s in p["steps"]] == ["SELL", "BUY"]
    assert p["capital"]["freed_by_sells"] == 7800 and "PE" in p["steps"][1]["name"]


def test_exit_plan_sell_wins_and_a_lean_only_holds():
    ex = {"positions": [{"security_id": "1", "key": "NIFTY|2026-12-15|25800|CE", "open": False, "stop": 130, "ltp": 120, "advice": {"action": "SELL", "why": "stop traded"}}]}
    p = TC.plan(cs("UP", 0.535), chain(), broker(held=[("CE", 25800, 120.0, "1")]), ex, LIVE, "live")
    assert p["action"] == "EXIT" and "stop traded" in p["steps"][0]["why"]
    p = TC.plan(cs("DOWN", 0.465), chain(), broker(held=[("CE", 25800, 120.0, "1")]), {}, LIVE, "live")
    assert p["action"] == "HOLD" and "lean" in p["steps"][0]["why"]


def test_no_buys_outside_the_window_on_expiry_day_or_without_money():
    early = datetime(2026, 12, 10, 9, 30, tzinfo=IST)
    assert TC.plan(cs("UP", 0.58), chain(), broker(), {}, early, "live")["action"] == "WAIT"
    assert TC.plan(cs("UP", 0.58), chain(), broker(), {}, LIVE, "closed")["action"] == "WAIT"
    p = TC.plan(cs("UP", 0.58), chain(expiry="2026-12-10"), broker(), {}, LIVE, "live")
    assert p["action"] == "WAIT" and any("expire today" in w for w in p["why"])
    p = TC.plan(cs("UP", 0.58), chain(), broker(bp=3000), {}, LIVE, "live")
    assert p["action"] == "WAIT" and p["if_you_trade"]["lots"] == 0
    p = TC.plan(cs("UP", 0.58), chain(), broker(held=[("CE", 25700, 150.0, "9")]), {}, LIVE, "live")
    assert p["action"] == "HOLD" and any("already hold" in w for w in p["why"])


def test_no_edge_still_names_the_one_trade_if_you_trade_anyway():
    p = TC.plan(cs("SIDEWAYS", 0.51) | {"p_up": 0.51, "strength": "none"}, chain(), broker(), {}, LIVE, "live")
    assert p["action"] == "WAIT" and p["if_you_trade"]["kind"] == "CE" and "lean is up" in p["why"][0]



def test_gates_say_exactly_which_checks_block_a_buy():
    g = {x["id"]: x for x in TC.plan(cs("UP", 0.58), chain(), broker(), {}, LIVE, "live")["gates"]}
    assert all(x["ok"] for x in g.values()) and set(g) == {"edge", "time", "expiry", "money", "side", "rebuy"}
    p = TC.plan(cs("UP", 0.535), chain(), broker(bp=3000, held=[("CE", 25700, 150.0, "9")]), {}, LIVE, "live")
    blocked = {x["id"] for x in p["gates"] if x["ok"] is False}
    assert blocked == {"edge", "money", "side"} and p["action"] == "HOLD"
    money = next(x for x in p["gates"] if x["id"] == "money")
    assert money["needed_rs"] > 3000 and "Rs 3,000" in money["now"]
    g = {x["id"]: x for x in TC.plan(cs("UP", 0.58), chain(), {"ok": False}, {}, LIVE, "live")["gates"]}
    assert g["money"]["ok"] is None and "not connected" in g["money"]["now"]

# ------------------------------------------------------------------ the path is drawn from real-looking days, not a line
def hist(n=120, drift=0.002, seed=1):
    rng = np.random.default_rng(seed)
    steps = rng.normal(drift, 0.05, (n, 75))
    S = np.cumsum(steps, axis=1)
    O = S[:, 0] - steps[:, 0]
    return {"days": [f"2025-{1 + i // 28:02d}-{1 + i % 28:02d}" for i in range(n)], "S": S, "O": O}


def test_analog_from_the_open_and_live():
    H = hist()
    a = TC.analog(H, TC.OPEN_MIN, 25000, 25050, None, 0.5)
    assert a["from"] == "open" and a["k"] == 40 and len(a["cloud"]) == 40 and len(a["glow"]) == len(a["t"]) == 76
    assert a["p10"] <= a["p50"] <= a["p90"] and a["glow"][0] == 25050 and abs(a["glow"][-1] - a["p50"]) < 0.2
    d2 = np.diff(np.array(a["glow"]), 2)
    assert np.abs(d2).max() > 0.5                                              # bends: not a straight line
    today = {555 + i: 25000 * (1 + 0.0001 * i) for i in range(106)}           # 09:15-11:00
    b = TC.analog(H, 660, 25000, today[660], today, 0.5)
    assert b["from"] == "live" and b["t"][0] == 660 and b["t"][-1] == 929 and b["glow"][0] == round(today[660], 1)


def test_analog_tilts_with_the_view():
    H = hist()
    up = TC.analog(H, TC.OPEN_MIN, 25000, 25000, None, 0.6)
    dn = TC.analog(H, TC.OPEN_MIN, 25000, 25000, None, 0.4)
    assert up["p50"] > dn["p50"] and up["drift_pts"] > 0 > dn["drift_pts"]


# ------------------------------------------------------------------ scored every day
def test_remember_and_score():
    st = {}
    pre = datetime(2026, 12, 10, 8, 50, tzinfo=IST)
    TC.remember(st, pre, {"open": {"pts": -60.0}, "session": "closed"}, {"day": "2026-12-10", "direction": "UP", "open": {"pts": 25.0}})
    at = datetime(2026, 12, 10, 9, 46, tzinfo=IST)
    TC.remember(st, at, {"session": "live", "view": {"direction": "DOWN"}, "close": {"from_px": 25600, "p50": 25550, "p10": 25400, "p90": 25700}},
                {"day": "2026-12-10", "direction": "UP"})
    row = TC.score(st, "2026-12-10", 25700, 25640, 25500)
    assert row["open_right"] is True and row["inside"] is True and row["dir_right"] is True and row["ai_right"] is False
    assert TC.score(st, "2026-12-10", 25700, 25640, 25500) is None              # once a day
    s = TC.record_summary(st)
    assert s["open"] == {"right": 1, "of": 1, "pct": 100.0} and s["ai"]["right"] == 0
    assert row["ai_open_right"] is False and s["ai_open"] == {"right": 0, "of": 1, "pct": 0.0}


def test_alert_only_when_the_plan_turns_into_an_action():
    cur = {"plan": {"action": "BUY", "headline": "Buy now", "steps": [{"do": "BUY", "name": "NIFTY 25,700 CE", "lots": 1, "px": 150}],
                    "candidate": {"target": 240, "stop": 60}}, "view": {"right_in_100": 58}}
    assert TC.alert({"plan": {"action": "WAIT"}}, cur)[0] == "Desk TV: Buy now"
    assert TC.alert({"plan": {"action": "BUY"}}, cur) is None
    assert TC.alert(None, {**cur, "plan": {**cur["plan"], "action": "HOLD"}}) is None


# ------------------------------------------------------------------ everything together
def test_build_closed_predicts_the_open_and_close():
    now = datetime(2026, 12, 10, 20, 0, tzinfo=IST)
    macro = {"session": "closed", "day": "2026-12-10", "nifty": {"last": 25000, "prev": 25100},
             "pre_open": {"direction": "DOWN", "pct": -0.4, "hit": 61, "tested_days": 75, "open_to_close_hit": 47, "inputs": [{"name": "S&P 500", "chg_pct": -1.1}]}}
    out = TC.build(now, macro, {}, {}, {}, {"day": "2026-12-11", "direction": "UP", "why": "x"}, chain(), broker(), {}, None, hist(), {})
    assert out["session"] == "closed" and out["open"]["px"] == 24900.0 and out["open"]["pts"] == -100.0
    assert out["close"] and out["path"]["from"] == "open" and out["path"]["glow"][0] == 24900.0
    names = [v["name"] for v in out["voters"]]
    assert any(n.startswith("AI strategist") for n in names) and any(n.startswith("Similar past days") for n in names)
    assert out["plan"]["action"] == "WAIT" and out["ai"]["direction"] == "UP"


def test_chart_keeps_the_newer_session_after_midnight():
    import charts_feed as CF
    d9 = [[int(datetime(2026, 12, 9, 15, 29, tzinfo=IST).timestamp()), 1, 1, 1, 25963.0, 0]]
    d10 = [[int(datetime(2026, 12, 10, 9, 15, tzinfo=IST).timestamp()), 1, 1, 1, 25800.0, 0], [int(datetime(2026, 12, 10, 15, 29, tzinfo=IST).timestamp()), 1, 1, 1, 25719.0, 0]]
    assert CF.keep_newer(d9, d9 + d10) == d10          # the fallback stepped back a day: keep 10 Dec
    assert CF.keep_newer(d10, d9) == d10               # a newer session replaces the old one
    assert CF.keep_newer([], d10) == d10 and CF.keep_newer(d10, None) == d10


def test_strategist_call_is_checked_before_it_is_published(tmp_path, monkeypatch):
    import json
    import ai_brief as AB
    now = datetime(2026, 12, 10, 20, 0, tzinfo=IST)
    s = AB._clean_strategist({"day": "2026-12-11", "direction": "UP", "prob_up": 0.41, "open": {"pts": "-120", "why": "US fell"},
                              "close": {"p50": 25600, "low": "x", "high": 25800}, "path": [{"t": "15:30", "px": 25600}, {"t": "09:15", "px": 25600}, {"t": "18:00", "px": 1}],
                              "why": "w", "watch": ["25,500"]}, now)
    assert s["direction"] == "DOWN" and s["prob_up"] == 0.41 and s["open"]["pts"] == -120.0                 # direction follows its probability
    assert s["close"] == {"p50": 25600.0, "high": 25800.0} and [w["t"] for w in s["path"]] == ["09:15", "15:30"]
    assert AB._clean_strategist({"direction": "maybe"}, now) is None
    assert AB._clean_strategist({"direction": "SIDEWAYS", "day": "2020-01-01"}, now)["day"] == "2026-12-11"   # Friday evening -> Monday works too
    assert AB._next_session(datetime(2026, 12, 11, 16, 0, tzinfo=IST)) == "2026-12-14"
    monkeypatch.setattr(AB, "OUT", tmp_path)
    monkeypatch.setattr(AB, "FACTS", tmp_path / "facts.json")
    f = tmp_path / "out.json"
    f.write_text(json.dumps({"strategist": {"direction": "UP", "prob_up": 0.6, "day": "2026-12-11"}}))
    assert AB.publish(str(f), now, push=False) == ["strategist.json"]
    assert json.loads((tmp_path / "strategist.json").read_text())["day"] == "2026-12-11"


# ------------------------------------------------------------------ 21 Dec 2026: "switch 25,700 PE to 25,700 PE, cheaper" never again
def _stop_ex(at="2026-12-10T10:50+05:30", kind="PE", k=25700):
    return {"positions": [{"security_id": "7", "key": f"NIFTY|2026-12-15|{k}|{kind}", "kind": kind, "stop": 150, "ltp": 120, "stop_at": at,
                           "advice": {"action": "SELL", "why": "the plan's stop has traded"}}]}


def test_a_stopped_option_is_sold_not_switched_into_itself():
    p = TC.plan(cs("DOWN", 0.40), chain(), broker(held=[("PE", 25700, 120.0, "7")]), _stop_ex(), LIVE, "live")
    assert p["action"] == "EXIT"
    assert [s["do"] for s in p["steps"]] == ["SELL"]
    rb = next(g for g in p["gates"] if g["id"] == "rebuy")
    assert rb["ok"] is False and "same option back" in rb["now"]
    assert p["if_you_trade"] is None


def test_no_new_put_while_a_put_stop_is_selling_or_just_sold():
    p = TC.plan(cs("DOWN", 0.40), chain(atm=25650), broker(held=[("PE", 25700, 120.0, "7")]), _stop_ex(), LIVE, "live")
    assert p["action"] == "EXIT" and not any(s["do"] == "BUY" for s in p["steps"])
    p = TC.plan(cs("DOWN", 0.40), chain(), broker(), _stop_ex(at="2026-12-10T10:45+05:30"), LIVE, "live")       # sold 15 min ago
    assert p["action"] == "WAIT" and any("no new one for 30 minutes" in w for w in p["why"])
    p = TC.plan(cs("DOWN", 0.40), chain(), broker(), _stop_ex(at="2026-12-10T10:20+05:30"), LIVE, "live")       # 40 min ago: free again
    assert p["action"] == "BUY"
    p = TC.plan(cs("UP", 0.60), chain(), broker(), _stop_ex(at="2026-12-10T10:50+05:30"), LIVE, "live")         # the other side is not blocked
    assert p["action"] == "BUY" and "CE" in p["steps"][-1]["name"]


def test_holding_the_same_option_is_never_bought_again():
    p = TC.plan(cs("DOWN", 0.40), chain(), broker(held=[("PE", 25700, 140.0, "7")]), {}, LIVE, "live")
    assert p["action"] == "HOLD" and not any(s["do"] == "BUY" for s in p["steps"])


def test_a_sell_against_the_2_hour_call_stays_and_a_straddle_is_left_alone():
    now = datetime(2026, 12, 24, 12, 30, tzinfo=TC.IST)
    br = {"ok": True, "buying_power": 0.0, "open": [{"symbol": "NIFTY", "kind": "CE", "strike": 25400, "expiry": "2026-12-29", "qty": 65, "avg": 133.0, "ltp": 110.0, "security_id": "1"}]}
    cs = {"p_up": 0.5, "direction": "NONE", "strength": "none", "right_in_100": 50, "proven": 0}
    gone = {"side": 0, "against": 1, "against_until": "13:48", "at": "11:48", "until": None, "buy": False, "fired": True}     # the desk sold its own put, the two hours go on
    do = lambda **k: TC.plan(cs, {}, br, {}, now, "live", **k)["steps"][0]                                                    # noqa: E731
    s = do(trend=gone)
    assert s["do"] == "SELL" and s["on_trend"] and "down since 11:48, to 13:48" in s["why"]
    assert do(trend={**gone, "against": 0})["do"] == "HOLD" and do(trend={**gone, "against": -1})["do"] == "HOLD"
    assert do(trend={**gone, "against": 0}, said={s["name"]})["do"] == "SELL"                                                 # told once: a SELL until it is sold
    K = "NIFTY|2026-12-29|25400|CE"
    assert do(trend=gone, straddle={K: {"action": "HOLD", "why": "let it run"}})["do"] == "HOLD"
    s = do(trend=gone, straddle={K: {"action": "SELL", "why": "the top is in"}})                                               # the card repeats the coach: never HOLD against its SELL
    assert s["do"] == "SELL" and s["on_coach"] and "the top is in" in s["why"]
