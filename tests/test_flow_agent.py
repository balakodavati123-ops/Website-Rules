"""Your breadth-and-flow rule (backend/flow_agent.py), the one trade in rule mode, and the live scoring of every signal on real prices."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import flow_agent as FA     # noqa: E402
import trade_call as TC     # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
T = datetime(2026, 12, 11, 13, 15, tzinfo=IST)


def n50(up_share=0.8, top_up=9, m15=0.0):
    """50 stocks: the 10 heaviest (weight 6 each) with top_up rising, 40 others (weight 1 each) rising in proportion up_share."""
    st = [{"sym": f"T{i}", "w": 6.0, "chg": 1.0 if i < top_up else -1.0, "pts": 1.0} for i in range(10)]
    st += [{"sym": f"S{i}", "w": 1.0, "chg": 0.5 if i < round(40 * up_share) else -0.5, "pts": 0.1} for i in range(40)]
    return {"day": "2026-12-11", "stocks": st, "volume": {"move15_pct": m15}}


def chain(put_add=5e6, call_add=1e6, call_vol=2e8, put_vol=1e8, spot=25866.0, expiry="2026-12-15"):
    rows = []
    for k in range(25600, 26151, 50):
        rows.append({"k": float(k), "ce": {"ltp": 150.0, "cp": 100.0, "bid": 149.5, "ask": 150.5, "doi": call_add / 12, "vol": call_vol / 12},
                     "pe": {"ltp": 80.0, "cp": 120.0, "bid": 79.5, "ask": 80.5, "doi": put_add / 12, "vol": put_vol / 12}})
    return {"day": "2026-12-11", "spot": spot, "atm": 25850.0, "lot": 65, "expiry": expiry, "rows": rows}


def test_calls_when_most_of_the_weight_and_the_flow_are_bullish():
    r = FA.read(n50(), chain())
    assert r["fire"] and r["direction"] == "UP" and r["strength"] == "strong"
    assert r["breadth"]["top10_up"] == 9 and r["breadth"]["w_up"] > 80
    assert r["flow"]["writers"] > 0.6 and r["flow"]["volume"] > 0.3
    assert r["why"].startswith("BUY CALLS")


def test_puts_are_the_mirror():
    r = FA.read(n50(up_share=0.1, top_up=2, m15=-0.2), chain(put_add=1e6, call_add=6e6, call_vol=1e8, put_vol=2.5e8))
    assert r["fire"] and r["direction"] == "DOWN" and r["why"].startswith("BUY PUTS")


def test_no_trade_says_exactly_what_is_missing():
    r = FA.read(n50(up_share=0.5, top_up=5), chain())                     # stocks split
    assert not r["fire"] and any("10 heaviest" in m for m in r["missing"])
    r = FA.read(n50(), chain(put_add=1e6, call_add=5e6, call_vol=1e8, put_vol=1.2e8))      # stocks up, money bearish
    assert not r["fire"] and any("option flow" in m for m in r["missing"])
    r = FA.read(n50(m15=-0.3), chain())                                  # the future falling right now
    assert not r["fire"] and any("right now" in m for m in r["missing"])
    assert FA.read(None, chain())["missing"] == ["data"]


def test_the_flow_score_does_not_just_repeat_the_price_move():
    """On an up day every call price is up and every put price down; the textbook build-up labels would all read bullish.
    The score uses who adds open interest and where the volume is, so a bearish flow on an up day still shows as bearish."""
    f = FA.flow(chain(put_add=1e6, call_add=8e6, call_vol=1e8, put_vol=1.5e8))
    assert f["score"] < 0 and f["buildup"]["CE long build-up"] > 0      # labels say bullish, the score does not


def test_the_one_trade_follows_the_rule_only():
    cs = {"p_up": 0.5, "direction": "SIDEWAYS", "strength": "none", "right_in_100": 50, "proven": 1, "voters": []}
    br = {"ok": True, "buying_power": 40000.0, "open": []}
    r = FA.read(n50(), chain())
    p = TC.plan(cs, chain(), br, {}, T, "live", rule=r)
    assert p["action"] == "BUY" and p["steps"][-1]["name"].endswith("CE 12-15") and p["steps"][-1]["why"].startswith("BUY CALLS")
    assert p["gates"][0]["label"].startswith("Your rule") and p["gates"][0]["ok"] is True
    # the agents' consensus alone no longer buys
    p = TC.plan({**cs, "p_up": 0.6, "direction": "UP", "strength": "edge", "right_in_100": 60}, chain(), br, {}, T, "live",
                rule=FA.read(n50(up_share=0.5, top_up=5), chain()))
    assert p["action"] == "WAIT" and p["gates"][0]["ok"] is False and "No trade" in p["why"][0]
    # a put held against a fired rule: sell it, its money buys the better side
    held = {"ok": True, "buying_power": 40000.0, "open": [{"symbol": "NIFTY", "kind": "PE", "strike": 25700, "expiry": "2026-12-15", "qty": 65, "ltp": 60.0, "security_id": "9"}]}
    p = TC.plan(cs, chain(), held, {}, T, "live", rule=r)
    assert p["action"] == "SWITCH" and p["steps"][0]["do"] == "SELL" and "your rule" in p["steps"][0]["why"]


def test_every_signal_is_scored_on_real_prices():
    st = {}
    r = FA.read(n50(), chain())
    TC.flow_track(st, T, r, chain(), "live")
    assert st["flow_open"]["entry"] == 150.5 and st["flow_open"]["kind"] == "CE"            # bought at the ask
    c2 = chain()
    for row in c2["rows"]:
        row["ce"].update(bid=170.0, ltp=170.5)
    c2["spot"] = 25900.0
    TC.flow_track(st, T.replace(hour=14), r, c2, "live")                                    # still the same signal: hold
    assert st["flow_open"]["last_bid"] == 170.0 and not st.get("flow_trades")
    TC.flow_track(st, T.replace(hour=15, minute=26), r, c2, "live")                          # out at 15:25
    t = st["flow_trades"][0]
    assert t["exit"] == 170.0 and t["right"] and 0 < t["pnl_rs"] < (170.0 - 150.5) * 65       # charges taken off
    s = TC.flow_summary(st)
    assert s["trades"] == 1 and s["won"] == 1 and s["right_pct"] == 100.0
    # no new entry on expiry day or outside 09:45-14:45
    st2 = {}
    TC.flow_track(st2, T, r, chain(expiry="2026-12-11"), "live")
    TC.flow_track(st2, T.replace(hour=9, minute=30), r, chain(), "live")
    assert not st2.get("flow_open")


def test_the_rule_alerts_once_when_it_fires():
    cur = {"at": T.isoformat(), "plan": {"action": "HOLD", "steps": [], "gates": [{"id": "money", "label": "Money for 1 lot", "ok": False, "now": "Rs 6,977 of Rs 12,000"}],
                                          "candidate": {"strike": 25850.0, "kind": "CE", "px": 180.0}},
           "view": {"right_in_100": 50}, "flow": FA.read(n50(), chain()), "state": {}}
    a = TC.alert({"plan": {"action": "HOLD"}, "flow": {"direction": "NONE"}}, cur)
    assert a[0] == "Your rule: BUY CALLS" and "25,850 CE" in a[1] and "money for 1 lot" in a[1]
    assert TC.alert(cur, {**cur}) is None                                                    # same direction again: quiet
    later = {**cur, "at": (T + timedelta(minutes=5)).isoformat()}
    assert TC.alert({"plan": {"action": "HOLD"}, "flow": {"direction": "NONE"}}, later) is None    # flicker within 30 minutes: quiet
