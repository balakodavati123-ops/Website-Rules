"""Days that turn round (30 Dec 2026: calls in the morning, your rule on puts from 12:15): one SWITCH message, the same word on every screen, and
an option bought against the reading is a SELL from 11:16."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tests")]
import agent_floor as AF    # noqa: E402
import loss_guard as LG     # noqa: E402
import quantum as QM        # noqa: E402
import trade_call as TC     # noqa: E402
import trend_call as T      # noqa: E402
from test_trend_call import at, chain  # noqa: E402

EXP, DAY = "2026-12-31", "2026-12-24"
MODEL = {"switch": json.loads((ROOT / "docs/models/switch.json").read_text()), "against": {"avg_rs": -416.0}}
CALL = {"name": "25100 CE", "kind": "CE", "qty": 65}


def run(rules, held=(), expiry=EXP, stopped=False, bid=None, reads=None, st=None, spot=25000.0):
    """rules: {bar: your rule's side}; reads: {bar: the 2-hour reading's side}. bid(m) -> the price every held trade can be sold at."""
    st, out = st or T.restore({}, DAY, {}), []
    last = max([*rules, *(reads or {}), 0]) + 1
    L = T.legs_of(chain(spot, -1))
    for m in range(28, last + 1):
        s = (reads or {}).get(m, 0)
        r = {"m": m, "hm": "", "spot": spot, "price": 0.7 * s, "options": 0.6 * s, "score": 0.65 * s, "side": s}
        q = lambda ks, m=m: {k: (bid(m) if bid else 100.0, None) for k in ks}                              # noqa: E731
        st, p = T.step(st, at(m), r, L, expiry, rules.get(m, 0), q, 65, MODEL, QM.charges, list(held), stopped)
        out += [(at(m).strftime("%H:%M"), *x) for x in p]
    return st, out


def card(st, m, held=(), rule=None, spot=25000.0):
    broker = {"ok": True, "buying_power": 90000, "open": [{"symbol": "NIFTY", "kind": h["kind"], "strike": float(h["name"].split()[0]), "expiry": EXP, "qty": h["qty"], "ltp": 90.0, "security_id": h["name"]} for h in held]}
    rows = [{"k": r["strike_price"], "ce": {"ask": r["call_options"]["market_data"]["ask_price"], "bid": 1.0}, "pe": {"ask": r["put_options"]["market_data"]["ask_price"], "bid": 1.0}} for r in chain(spot, -1)]
    rule = rule or {"fire": True, "direction": "DOWN", "lean": "DOWN", "state": "live", "why": "BUY PUTS: x", "breadth": {}, "flow": {}}
    cs = {"direction": "SIDEWAYS", "strength": "none", "p_up": 0.5, "right_in_100": 50, "proven": 0, "voters": []}
    return TC.plan(cs, {"expiry": EXP, "lot": 65, "rows": rows, "spot": spot}, broker, {"positions": []}, at(m), "live", rule=rule, trend=T.view(st, at(m), MODEL), spot=spot, day_open=spot + 50)


def test_the_first_turn_of_the_rule_sends_one_switch_with_the_whole_plan():
    st, p = run({30: 1, 31: 1, 90: 0, 180: -1, 181: -1, 200: 1}, [CALL])
    assert [x[0] for x in p] == ["12:16"]
    title, body = p[0][1], p[0][2]
    assert title.startswith("SWITCH to PUTS: SELL 25100 CE, then BUY 25000 PE @ ₹110.20")
    for w in ("said calls at 09:46", "lost ₹1,030", "Target ₹165.30", "Stop ₹77.14", "Exit by 14:16", "23 days", "70% won", "+₹555"):
        assert w in body, w
    assert st["switch"]["buy"] and st["switch"]["call"]["status"] == "OPEN" and T.running(st)["name"] == "25000 PE"


def test_no_switch_without_a_turn_before_0946_or_after_1406():
    assert not run({30: 1, 60: 1, 200: 1})[1]
    assert not run({29: 1, 60: -1, 100: -1})[1]                                    # 09:45 and before does not count as a first signal
    assert not run({30: 1, 291: -1})[1]


@pytest.mark.parametrize("kw,why", [({"expiry": "2026-12-26"}, "2 days left"), ({"stopped": True}, "daily loss STOP is on")])
def test_when_a_buy_is_ruled_out_it_still_says_sell(kw, why):
    st, p = run({30: 1, 180: -1}, [CALL], **kw)
    assert p[0][1] == "SELL 25100 CE · your rule turned to PUTS" and why in p[0][2] and not LG.is_buy(p[0][1])
    assert not st["switch"]["buy"] and st["switch"]["call"]["paper"] and T.running(st) is st["active"]


def test_after_the_stop_a_switch_would_be_held_so_it_is_never_sent_as_one():
    assert LG.is_buy("SWITCH to PUTS: SELL 25100 CE, then BUY 25000 PE @ ₹110.20")


def test_you_already_hold_the_new_side_no_second_one():
    st, p = run({30: 1, 180: -1}, [CALL, {"name": "25200 PE", "kind": "PE", "qty": 65}])
    assert "SELL 25100 CE" in p[0][1] and "you already hold 25200 PE" in p[0][2] and "BUY 1 lot" not in p[0][2]


def test_no_price_waits_up_to_five_minutes_then_says_sell():
    st, L = T.restore({}, DAY, {}), T.legs_of(chain(25000.0, -1))
    q = lambda ks: {}                                                                # noqa: E731
    out = []
    for m in range(30, 200):
        st, p = T.step(st, at(m), {"m": m, "spot": 25000.0, "side": 0, "score": 0, "price": 0, "options": 0}, L if m != 180 and m != 181 else {}, EXP, {30: 1, 180: -1}.get(m, 0), q, 65, MODEL, QM.charges, [CALL])
        out += [(m, x[0]) for x in p]
    assert [m for m, _ in out][:1] == [182] and "then BUY" in out[0][1]
    st, out = T.restore({}, DAY, {}), []
    for m in range(30, 200):
        st, p = T.step(st, at(m), None, {}, EXP, {30: 1, 180: -1}.get(m, 0), q, 65, MODEL, QM.charges, [CALL])
        out += [(m, x[0]) for x in p]
    assert out == [(185, "SELL 25100 CE · your rule turned to PUTS")] and st["switch"]["call"] is None


@pytest.mark.parametrize("path,why", [(lambda m: 60.0, "STOP"), (lambda m: 170.0, "TARGET"), (lambda m: 130.0 if m < 200 else 112.0, "LOCK"), (lambda m: 112.0, "TIME")])
def test_the_switch_leaves_on_the_tested_exit(path, why):
    st, p = run({30: 1, 180: -1, 305: 0}, bid=path)
    sells = [x for x in p if x[1].startswith("SELL 25000 PE")]
    assert len(sells) == 1 and why in sells[0][1] and st["switch"]["call"]["status"] == "CLOSED"
    assert T.summary(st)["switch"]["n"] == 1 and T.summary(st)["buy"]["n"] == T.summary(st)["paper"]["n"] == 0


def test_an_open_buy_on_the_old_side_ends_and_no_two_buys_run_together():
    reads = {160: 1}
    st, p = run({30: 1, 160: 1, 180: -1}, reads=reads)
    assert p[0][1].startswith("BUY CALL") and "SELL 25000 CE" in p[1][1] and "BUY 25000 PE" in p[1][1]
    assert st["active"] is None and st["record"][-1]["why_out"] == "TURN"
    st, p = run({30: 1, 100: -1, 160: -1}, reads={160: -1})                          # the 2-hour call joins the switch: no second put
    assert [x for x in p if "BUY" in x[1] and "no BUY" not in x[1]] == [p[0]] and "already in the switch" in st["fired"]["why_paper"]
    st, p = run({30: 1, 100: -1, 160: 1}, reads={160: 1})                            # it turns back with the 2-hour call: the put goes first
    assert p[1][1].startswith("SELL 25000 PE") and p[2][1].startswith("BUY CALL")


def test_the_card_says_the_same_as_the_phone():
    st, p = run({30: 1, 180: -1}, [CALL])
    c = card(st, 181, [CALL])
    assert c["action"] == "SWITCH" and [(s["do"], s["name"].split()[1]) for s in c["steps"]] == [("SELL", "25,100"), ("BUY", "25,000")]
    assert c["steps"][1]["lots"] == 1 and "your rule turned to puts at 12:16" in c["steps"][0]["why"] and "₹1,030" in c["steps"][0]["why"] and "turned to puts" in c["steps"][1]["why"]
    silent = {"fire": False, "direction": "NONE", "lean": "NONE", "state": "live", "why": "No trade", "missing": ["x"], "breadth": {}, "flow": {}}
    assert card(st, 183, [CALL], silent)["action"] == "SWITCH"                       # your rule silent for a minute: the card does not take the BUY back
    up = {**silent, "fire": True, "direction": "UP", "lean": "UP"}
    assert all(s["do"] != "BUY" for s in card(st, 183, [CALL], up)["steps"])          # your rule on the other side again: no BUY
    late = card(st, 195, [CALL])
    assert late["action"] == "EXIT" and any("too late to chase" in str(g["now"]) for g in late["gates"])


def test_a_call_bought_after_the_turn_gets_its_own_sell_and_the_named_ones_do_not_repeat():
    st, _ = run({30: 1, 180: -1}, [CALL])
    new = {"name": "25050 CE", "kind": "CE", "qty": 65}
    prev, cur = {"plan": {"action": "WAIT"}}, {"day": DAY, "at": at(182).isoformat(), "plan": card(st, 182, [CALL]), "trend": T.view(st, at(182), MODEL), "state": {}, "flow": {"fire": True, "direction": "DOWN", "why": "x"}}
    assert TC.alert(prev, cur) is None                                               # the SWITCH message has said all of it
    cur2 = {**cur, "plan": card(st, 185, [CALL, new])}
    a = TC.alert(cur, cur2)
    assert a[0] == "SELL NIFTY 25,050 CE 12-31 · your rule turned round" and TC.alert(cur2, {**cur2}) is None


def test_from_1116_an_option_against_the_reading_is_a_sell_but_no_buy():
    none = {"fire": False, "direction": "NONE", "lean": "NONE", "state": "live", "why": "No trade", "missing": ["x"], "breadth": {}, "flow": {}}
    st, p = run({}, [CALL], reads={110: -1})
    assert not st.get("early") and card(st, 111, [CALL], none)["steps"][0]["do"] == "HOLD"
    st, p = run({}, [CALL], reads={120: -1})
    c = card(st, 121, [CALL], none)
    assert not p and c["action"] == "EXIT" and "the reading is -0.65 since 11:16" in c["steps"][0]["why"] and "₹452" in c["steps"][0]["why"]
    assert run({120: 1}, reads={120: -1})[0]["early"] is None                         # your rule leads: not while it says the other side


def test_the_agent_floor_does_not_say_buy_while_the_card_waits():
    R, rule = {"side": 1, "verdict": "BUYERS"}, {"fire": True, "direction": "UP"}
    assert AF.strategist(R, [], rule, [], False)["call"].startswith("CALLS side, no BUY yet") and AF.strategist(R, [], rule, [], True)["call"].startswith("BUY CALLS")


def test_the_research_file_is_the_record_on_the_page():
    a, b = json.loads((ROOT / "docs/models/switch.json").read_text()), json.loads((ROOT / "quant/results/switch.json").read_text())
    assert a["new_side"] == b["new_side"] and len(b["trades"]) == a["new_side"]["n"] == a["new_side"]["days"]
    rs = [t["rs"] for t in b["trades"]]
    assert round(sum(rs) / len(rs), 0) == round(a["new_side"]["avg_rs"], 0)


def test_the_state_survives_a_restart_and_a_day_from_the_old_engine():
    st, _ = run({30: 1, 180: -1}, [CALL])
    back = T.restore(json.loads(json.dumps(st)), DAY, {})
    assert T.running(back)["name"] == "25000 PE" and T.view(back, at(182), MODEL)["flip"]
    old = {k: v for k, v in T.restore({}, DAY, {}).items() if k not in ("rule_first", "flip_due", "switch", "early")}
    st, p = run({30: 1, 180: -1}, st=old)
    assert len(p) == 1 and T.public(old, {})["switch"]
    assert T.restore(back, "2026-12-28", {})["switch"] is None
