"""The 2-hour call: the two scores, when it fires, the BUY filter, the exit that locks a gain, and what the switch desk does with it."""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import fast_call as FC      # noqa: E402
import quantum as QM        # noqa: E402
import trade_call as TC     # noqa: E402
import trend_call as T      # noqa: E402

DAY, IST = "2026-12-24", TC.IST
MODEL = {"buy": {"n": 192, "avg_rs": 518.0, "win_pct": 67.0, "from": "2022-12-19", "to": "2026-11-06", "unseen": {"n": 86, "avg_rs": 358.0, "win_pct": 63.0}}, "all": {"n": 828, "avg_rs": 189.0, "hit_pct": 58.6},
         "again": {"n": 103, "avg_rs": 139.7, "win_pct": 59.2, "after_a_win": {"n": 92, "avg_rs": 38.8}}}


def at(m):
    """The clock when bar m (0 = 09:15) has just finished."""
    return datetime(2026, 12, 24, 9, 16, tzinfo=IST) + timedelta(minutes=m)


def bars(n, step=0.4, start=25000.0):
    out = []
    for i in range(n):
        c = start + step * (i + 1)
        out.append((c - step, max(c, c - step) + 1, min(c, c - step) - 1, c))
    return out


def chain(spot, lean=1, oi_now=1.0):
    """An Upstox-shaped chain; lean +1: put writers and call buyers in charge."""
    k0, rows = int(round(spot / 50) * 50), []
    for k in range(k0 - 700, k0 + 701, 50):
        ce, pe = max(2.0, 110 - (k - spot) * 0.45), max(2.0, 110 + (k - spot) * 0.45)
        strong, weak = 900_000 * oi_now, 100_000 * oi_now
        def o(px, kind):                                           # noqa: E306
            add = strong if (kind == "PE") == (lean > 0) else weak
            return {"instrument_key": f"K{k}{kind}", "market_data": {"ltp": px, "bid_price": px - 0.2, "ask_price": px + 0.2, "oi": 1_000_000 + add, "prev_oi": 1_000_000,
                                                                      "volume": 3_000_000 if (kind == "CE") == (lean > 0) else 1_000_000}}
        rows.append({"strike_price": float(k), "call_options": o(ce, "CE"), "put_options": o(pe, "PE")})
    return rows


def day(rule=1, expiry="2026-12-29", step=0.4, lean=1, to=150, st=None, price=None):
    """Run the live loop from 09:20 to bar `to`. price(m) -> the option's bid once a call is open."""
    st = st or T.restore({}, DAY, {"skew_days": [[f"2026-11-{i:02d}", -0.06 + 0.001 * (i % 3)] for i in range(1, 29)]})
    pushes = []
    for m in range(5, to + 1):
        b = bars(m + 1, step)
        L = T.legs_of(chain(b[-1][3], lean, 0.5 + m / 300))
        r = T.read(st, m, b, L, 24900.0 if step > 0 else 25100.0, 0.6)
        st, p = T.step(st, at(m), r, L, expiry, rule, lambda ks, m=m: {k: (price(m) if price else 100.0, None) for k in ks}, 65, MODEL, QM.charges)
        pushes += p
    return st, pushes


def test_the_price_score_reads_the_day():
    up, dn = T.price_score(bars(150), 24900.0, 0.6)["score"], T.price_score(bars(150, -0.4), 25100.0, 0.6)["score"]
    assert up > 0.6 and dn == pytest.approx(-up, abs=0.02)
    assert T.price_score(bars(150, 0.0), 25000.0, 0.6)["score"] == pytest.approx(0, abs=0.01)


def test_the_option_score_follows_the_writers_and_the_skew():
    L = T.legs_of(chain(25060.0, 1))
    q = T.option_score(L, 25060.0, None, None, [])
    assert q["flow"] == pytest.approx((0.8 + 0.5) / 2, abs=0.01) and q["score"] == pytest.approx(1.0 / 3.5, abs=0.01)      # flow counts up to 0.5
    assert T.option_score(T.legs_of(chain(25060.0, -1)), 25060.0, None, None, [])["score"] == pytest.approx(-1.0 / 3.5, abs=0.01)
    s = T.skew_of(L, 25060.0)
    assert T.option_score(L, 25060.0, None, s - 0.06, [s] * 20)["skew_change"] == pytest.approx(0.67, abs=0.01)
    assert T.option_score(L, 25060.0, None, None, [s] * 5)["skew_level"] == 0                                              # under 8 days of history: not used


def test_it_fires_only_when_both_scores_agree():
    assert T.side_of(0.7, 0.35) == 1 and T.side_of(-0.7, -0.35) == -1
    assert T.side_of(0.95, 0.10) == 0 and T.side_of(0.6, 0.3) == 0 and T.side_of(0.9, -0.2) == 0


def test_buy_alert_when_your_rule_agrees_and_never_before_1146():
    st, p = day(to=149)
    assert not p and st["now"]["side"] == 1 and st["fired"] is None                                  # it reads +0.5 already, but the morning is never bought
    st, p = day(to=150)
    assert len(p) == 1 and p[0][0].startswith("BUY CALL · NIFTY 25050 CE @ ₹") and p[0][2] == 5
    c = st["active"]
    assert c["at"] == "11:46" and c["until"] == "13:46" and not c["paper"] and c["stop"] == round(c["entry"] * 0.7, 2) and c["target"] == round(c["entry"] * 1.5, 2)
    assert "192 trades, 67% won, +₹518 a lot" in p[0][1] and "since Jul 2025 86 trades" in p[0][1] and "Your rule: UP ✓" in p[0][1]
    json.dumps(st)


@pytest.mark.parametrize("rule,expiry,why", [(0, "2026-12-29", "your rule is not firing with it"), (-1, "2026-12-29", "your rule fires the other way (puts)"), (1, "2026-12-26", "the option has 2 days left")])
def test_the_rest_is_paper_only_and_says_why(rule, expiry, why):
    st, p = day(rule=rule, expiry=expiry)
    assert len(p) == 1 and p[0][0] == "NIFTY likely UP for 2 hours · no BUY (quantum)" and why in p[0][1] and "If you hold puts" in p[0][1]
    assert st["active"]["paper"] and st["active"]["why_paper"].startswith(why[:20])
    v = T.view(st, at(150))
    assert v["side"] == 1 and not v["buy"] and v["entry"] is None
    st, p = day(rule=rule, expiry=expiry, to=290)
    assert len(p) == 1 and T.summary(st)["paper"]["n"] == 1 and T.summary(st)["buy"]["n"] == 0          # followed to the end with no more alerts


def test_once_up_15_percent_half_the_best_gain_is_kept():
    e = day()[0]["active"]["entry"]
    st, p = day(to=200, price=lambda m: e * (1.30 if m == 170 else 1.20 if m < 175 else 1.14))
    assert [x[0].split(" ")[0] for x in p] == ["BUY", "MOVE", "SELL", "PAPER"]
    assert "LOCK" in p[2][0] and st["calls"][0]["why_out"] == "LOCK" and st["calls"][0]["rs"] > 0
    assert T.exit_why(-0.30, 0, 5) == "STOP" and T.exit_why(0.5, 0.5, 5) == "TARGET" and T.exit_why(0.02, 0.14, 119) is None and T.exit_why(0.02, 0.14, 120) == "TIME"
    assert T.exit_why(0.08, 0.15, 5) is None and T.exit_why(0.074, 0.15, 5) == "LOCK"


def test_one_buy_a_day_and_the_next_day_starts_clean():
    st, p = day(to=279)
    assert len(st["calls"]) == 1 and st["calls"][0]["why_out"] == "TIME" and len([x for x in p if x[0].startswith("BUY")]) == 1
    n = T.restore(json.loads(json.dumps(st)), "2026-12-28", MODEL)
    assert n["calls"] == [] and n["fired"] is None and n["record"][-1]["rs"] == st["calls"][0]["rs"] and n["skew_days"][-1][0] == DAY
    assert T.restore(json.loads(json.dumps(st)), DAY, MODEL)["calls"] == st["calls"]                      # an engine restart keeps the day


def test_after_the_first_trade_it_keeps_looking_and_the_next_one_is_on_paper():
    e = day()[0]["active"]["entry"]
    px = lambda m: e * 1.6 if m == 156 else e                          # target hit at 11:52                      # noqa: E731
    st, p = day(to=189, price=px)                                      # the made-up day reads under 0.50 from 11:56 to 12:16
    v = T.view(st, at(189))
    assert st["active"] is None and st["fired"] and v["side"] == 0 and v["against"] == -1 and v["against_until"] == "13:46"      # puts stay on the wrong side for the two hours
    st, p = day(to=190, price=px)                                      # and fires again at the 12:26 look
    a, v = st["active"], T.view(st, at(190))
    assert a["again"] == 2 and a["paper"] and a["at"] == "12:26" and a["stop"] < a["entry"] < a["target"] and a["until"] == "14:26"
    assert p[-1][0].startswith("PAPER · trade 2 today: CALL NIFTY") and p[-1][2] == 3 and "103 in the tests, 59% won, +₹140 a lot" in p[-1][1]
    assert v["side"] == 0 and not v["buy"] and v["entry"] is None      # never the one trade to take
    st, p = day(to=320, price=px)
    s = T.summary(st)
    assert s["buy"]["n"] == 1 and s["again"]["n"] >= 1 and s["paper"]["n"] == 0 and max(int(c["at"].replace(":", "")) for c in st["calls"]) < 1400
    assert len([x for x in p if x[0].startswith("SELL")]) == 1          # paper trades send no SELL
    json.dumps(st)


def test_no_message_for_the_later_trades_when_the_first_call_was_not_a_buy():
    e = day(rule=0)[0]["active"]["entry"]
    st, p = day(rule=0, to=190, price=lambda m: e * 1.6 if m == 156 else e)
    assert len(p) == 1 and st["calls"][1]["again"] == 2 and "not a BUY" in st["calls"][1]["why_paper"]


def test_a_trade_closed_on_a_look_waits_for_the_next_one():
    e = day()[0]["active"]["entry"]
    px = lambda m: e * 1.6 if m == 190 else e                          # noqa: E731
    st, _ = day(to=193, price=px)                                      # closed at 12:26, itself a look that fires
    assert st["active"] is None and len(st["calls"]) == 1
    assert day(to=200, price=px)[0]["active"]["at"] == "12:36"


def test_one_look_every_ten_minutes():
    st, _ = day(to=149)
    r = {**st["now"], "side": 0, "m": 150}
    L = T.legs_of(chain(25060.0))
    st, p = T.step(st, at(150), r, L, "2026-12-29", 1, None, 65, MODEL, QM.charges)
    st, p = T.step(st, at(151), {**r, "side": 1, "m": 151}, L, "2026-12-29", 1, None, 65, MODEL, QM.charges)
    assert not p and st["fired"] is None
    st, p = T.step(st, at(161), {**r, "side": 1, "m": 161}, L, "2026-12-29", 1, None, 65, MODEL, QM.charges)
    assert p and st["fired"]


def test_minutes_fill_gaps_and_missing_data_gives_no_reading():
    b = T.minutes([["09:15", 1, 2, 0.5, 1.5, 9], ["09:17", 1.6, 2, 1, 1.8, 9]])
    assert len(b) == 3 and b[1] == (1.5, 1.5, 1.5, 1.5)
    st = T.restore({}, DAY, {})
    assert T.read(st, 60, bars(61), {}, 25000.0, 0.6) is None and T.read(st, 60, bars(61), T.legs_of(chain(25020)), None, 0.6) is None
    r = T.read(st, 60, bars(61), T.legs_of(chain(25020)), 25000.0, 0.6)
    assert set(r["missing"]) == {"the 09:31 skew", "30 minutes of open interest", "8 days of skew"}


def test_the_published_record_is_the_research_file():
    m = T.load_model(ROOT / "docs/models/trend_call.json")
    full = json.loads((ROOT / "quant/results/trend_call.json").read_text())
    rs = [t["rs"] for t in full["trades"] if t["rule"] == 1 and t["dte"] >= T.MIN_DAYS]
    assert m["buy"]["n"] == len(rs) >= 150 and m["buy"]["avg_rs"] == pytest.approx(sum(rs) / len(rs), abs=0.2)
    assert m["sealed"]["avg_rs"] < m["before_sealed"]["avg_rs"] and len(m["skew_days"]) == T.KEEP_DAYS


# ------------------------------------------------------------------------------------------------------------------ the switch desk
RULE_UP = {"fire": True, "direction": "UP", "lean": "UP", "state": "live", "why": "BUY CALLS: x", "breadth": {"w_up": 70, "top10_up": 8}, "flow": {"score": 0.4}, "missing": []}
RULE_NONE = {"fire": False, "direction": "NONE", "lean": "UP", "state": "live", "why": "no", "breadth": None, "flow": None, "missing": ["x"]}


def tc_chain():
    o = lambda px: {"key": f"K{px}", "ltp": px, "ask": px + 0.5, "bid": px - 0.5, "epm": {"today": {"target": px * 1.3, "stop": px * 0.7}, "session": {}}}       # noqa: E731
    return {"expiry": "2026-12-29", "atm": 25050, "spot": 25060, "lot": 65, "rows": [{"k": 25050.0, "ce": o(150.0), "pe": o(140.0)}]}


def brk(*held):
    return {"ok": True, "buying_power": 40000.0, "open": [{"symbol": "NIFTY", "kind": k, "strike": s, "expiry": "2026-12-29", "qty": 65, "avg": 100, "ltp": 90.0, "security_id": str(i)}
                                                          for i, (k, s) in enumerate(held)]}


def desk(now, rule, trend, *held, **kw):
    return TC.plan({"p_up": 0.6, "direction": "UP", "strength": "edge", "right_in_100": 60, "proven": 1}, tc_chain(), brk(*held), {}, now, "live", rule=rule, trend=trend, **kw)


def test_your_rule_alone_is_a_lean_until_the_two_hour_call_agrees():
    st, _ = day(to=120)
    p = desk(at(60), RULE_UP, T.view(st, at(60)))
    assert p["action"] == "WAIT" and next(g for g in p["gates"] if g["id"] == "trend")["ok"] is False and "no buy yet" in p["why"][0]
    st, _ = day()
    v = T.view(st, at(151))
    p = desk(at(151), RULE_UP, v)
    c = st["active"]
    assert p["action"] == "BUY" and p["candidate"]["strike"] == c["strike"] and p["candidate"]["stop"] == c["stop"] and p["candidate"]["target"] == c["target"]
    p = desk(at(165), RULE_UP, T.view(st, at(165)))
    assert p["action"] == "WAIT" and "too late to chase" in next(g for g in p["gates"] if g["id"] == "trend")["now"]


def test_an_option_against_the_fired_call_is_sold_even_when_your_rule_is_silent():
    st, _ = day(rule=0)
    p = desk(at(151), RULE_NONE, T.view(st, at(151)), ("PE", 25000), ("CE", 25100))
    s = {x["name"][:14]: x for x in p["steps"]}
    assert [x["do"] for x in p["steps"]] == ["SELL", "HOLD"] and s["NIFTY 25,000 P"]["on_trend"] and "₹416 a lot" in s["NIFTY 25,000 P"]["why"]
    cur = {"plan": p, "day": DAY, "at": at(151).isoformat(), "state": {}, "flow": RULE_NONE}
    a = TC.alert(None, cur)
    assert a[0] == "SELL NIFTY 25,000 PE 12-29 · against the 2-hour call" and a[2] == 5
    assert TC.alert(None, cur) is None                                                                 # told once


def test_from_1500_an_option_against_the_day_is_not_carried():
    now, st = at(345), {"side": 0}
    p = desk(now, RULE_NONE, st, ("PE", 25000), ("CE", 25100), spot=25060.0, day_open=24950.0)
    assert [x["do"] for x in p["steps"]] == ["SELL", "HOLD"] and "₹506 a lot" in p["steps"][0]["why"]
    assert [x["do"] for x in desk(at(340), RULE_NONE, st, ("PE", 25000), spot=25060.0, day_open=24950.0)["steps"]] == ["HOLD"]
    assert [x["do"] for x in desk(now, RULE_NONE, st, ("PE", 25000), spot=25060.0, day_open=24950.0, quiet={"NIFTY|2026-12-29|25000|PE"})["steps"]] == ["HOLD"]


def test_the_rule_alert_says_no_buy_yet():
    st, _ = day(to=60)
    cur = {"plan": desk(at(60), RULE_UP, T.view(st, at(60))), "day": DAY, "at": at(60).isoformat(), "state": {}, "flow": {**RULE_UP, "buy_ok": True}, "trend": T.view(st, at(60))}
    a = TC.alert(None, cur)
    assert a[0] == "Your rule leans CALLS · no BUY yet" and "2-hour call" in a[1]


def test_the_fast_call_stays_off_the_phone_while_its_record_is_a_loss():
    p = FC.load_params(ROOT / "docs/models/fast_call.json")
    assert "lost on real option prices" in FC.lock_why(p, False) and FC.lock_why(p, True)
    assert FC.lock_why({"record": {"not expiry day": {"n": 40, "avg_rs": 120.0, "win_pct": 50}}}, False) is None
