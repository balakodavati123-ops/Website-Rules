"""Quantum calls: every Buy Call / Buy Put the quantum desk finds (positive on similar days and on the days it was not picked from,
on your rule's side), pushed with its stop and exit, then one SELL alert. Its own paper money: no INDmoney needed."""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import qcall as QC  # noqa: E402

REC = {"period": ["2023-01-02", "2026-12-11"], "buy_signal": {"n": 12, "avg_rs": -488.4, "win_pct": 0.0}}


def plan(name, side, ev, chk, ask, stop=0.35, target=None, hold=None, dip=0):
    k = name.split()
    return {"name": name, "side": side, "legs": [{"strike": float(k[0]), "kind": k[1], "ask": ask, "bid": ask - 0.1, "key": "K" + name.replace(" ", "")}],
            "ev": ev, "ev_check": chk, "p_profit": 0.195, "stop": stop, "target": target, "hold": hold, "dip": dip, "words": "w"}


OUT = {"ok": True, "spot": 26048.05, "expiry": "2026-12-15", "days_used": 400, "close": [25700, 25850, 26010],
       "plans": [plan("26050 CE", 1, 600, -50, 80.0), plan("26050 PE", -1, 512.5, 268.9, 70.0), plan("26000 PE", -1, 414, 257, 50.0),
                 plan("25950 PE", -1, 900, 300, 30.0, dip=20)]}


def at(hm):
    return datetime(2026, 12, 15, int(hm[:2]), int(hm[3:]))


def test_the_best_call_or_put_that_held_up_on_your_rules_side():
    assert QC.pick(OUT, -1)["name"] == "26050 PE"                  # the CE fails the check; the dip plan is not a buy-now
    assert QC.pick(OUT, 1) is None                                  # no call that held up
    assert QC.pick(OUT, 0)["name"] == "26050 PE"


def test_one_clear_buy_alert_then_a_sell_alert_at_the_stop():
    st, p = QC.step({}, at("09:20"), OUT, -1, "DOWN", lambda k: {}, 65, REC)
    assert len(p) == 1 and p[0][0] == "BUY PUT · NIFTY 26050 PE @ ₹70.00 (quantum)" and p[0][2] == 5
    assert "Stop ₹45.50 · Exit by 15:15" in p[0][1] and "your rule: DOWN ✓" in p[0][1]
    assert "Tested 2023-2026: its BUY days -₹488 a day, 0% won (12 days)" in p[0][1]
    st, p = QC.step(st, at("09:21"), OUT, -1, "DOWN", lambda k: {"K26050PE": (60.0, 60.5)}, 65, REC)
    assert not p and st["active"]["now"] == 60.0                    # holding: no new call while one is open
    st, p = QC.step(st, at("09:40"), OUT, -1, "DOWN", lambda k: {"K26050PE": (45.0, 45.5)}, 65, REC)
    assert p[0][0] == "SELL 26050 PE @ ₹45.00 · STOP (quantum)" and st["active"] is None and st["calls"][0]["rs"] == round(-25 * 65 - 60, 2)
    st, p = QC.step(st, at("09:50"), OUT, -1, "DOWN", lambda k: {}, 65, REC)
    assert not p                                                    # 15 minutes after the last exit
    st, p = QC.step(st, at("09:56"), OUT, -1, "DOWN", lambda k: {}, 65, REC)
    assert p and p[0][0].startswith("BUY PUT")


def test_target_time_restore_and_hours():
    o = {**OUT, "plans": [plan("26050 PE", -1, 500, 200, 70.0, stop=None, target=0.5, hold=30)]}
    st, p = QC.step({}, at("10:00"), o, -1, "DOWN", lambda k: {}, 65, REC)
    assert "Target ₹105.00 · No stop · Exit by 10:30" in p[0][1]
    st2 = QC.restore(QC.public(st, REC), "2026-12-15")
    st2, p = QC.step(st2, at("10:10"), o, -1, "DOWN", lambda k: {"K26050PE": (106.0, 106.5)}, 65, REC)
    assert p[0][0].endswith("· TARGET (quantum)")
    st, _ = QC.step({}, at("10:00"), o, -1, "DOWN", lambda k: {}, 65, REC)
    st, p = QC.step(st, at("10:30"), o, -1, "DOWN", lambda k: {"K26050PE": (71.0, 71.5)}, 65, REC)
    assert p[0][0].endswith("· TIME (quantum)")
    assert QC.step({}, at("14:31"), OUT, -1, "DOWN", lambda k: {}, 65, REC)[1] == []
    assert QC.step({}, at("09:19"), OUT, -1, "DOWN", lambda k: {}, 65, REC)[1] == []


def test_no_buy_call_while_the_desk_is_locked_by_its_real_price_record():
    import quantum as Q
    real = {"period": ["2023-01-02", "2026-07-02"], "prices": "real", "buy_signal": {"n": 38, "avg_rs": -178.4, "win_pct": 23.7}}
    why = Q.lock_why(real)
    assert why == "on real option prices 2023-2026 its BUY lost: 38 trades, average -₹178 a lot, 24% won"
    assert Q.lock_why({"buy_signal": {"n": 38, "avg_rs": 50.0, "win_pct": 40.0}}) is None          # made money on real prices: calls go out
    assert Q.lock_why({"buy_signal": {"n": 10, "avg_rs": 50.0, "win_pct": 40.0}})                    # too few trades to trust
    assert Q.lock_why({}) == "not tested on real option prices yet"
    locked = {**OUT, "locked": why}
    assert QC.pick(locked, -1) is None
    st, p = QC.step({}, at("09:20"), locked, -1, "DOWN", lambda k: {}, 65, real)
    assert not p and not st["calls"]
