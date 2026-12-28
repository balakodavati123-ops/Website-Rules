import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
import jump as J  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
MODEL = J.load_model(ROOT / "docs/models/jump.json")
at = lambda m: datetime(2026, 12, 28, 9, 15, 30, tzinfo=IST) + timedelta(minutes=m + 1)                                  # noqa: E731
chain = lambda ask, bid: {(25050, "CE"): {"ask": ask, "bid": bid, "key": "C"}, (25050, "PE"): {"ask": 60.0, "bid": 59.0, "key": "P"}}          # noqa: E731
bars = lambda c: [(x, x + 2, x - 2, x) for x in c]                                                                         # noqa: E731
FLAT = [25000.0] * 40
UP = FLAT + [25000.0 + 10 * i for i in range(1, 9)]                        # +80 points in 8 minutes


def run(c, st=None, rule=0, held=(), ask=100.0, bid=99.0, vol=200.0, first=30):
    msgs = []
    for m in range(first, len(c)):
        st, p = J.step(st, at(m), bars(c[:m + 1]), vol, rule, chain(ask, bid), "2026-12-29", lambda k: {}, 65, lambda a, b: 60.0, list(held), MODEL)
        msgs += p
    return st, msgs


def test_a_jump_is_told_once_in_the_minute_it_completes_and_is_never_a_buy():
    st, p = run(UP)
    assert len(p) == 1 and st["list"][0]["m"] == 46 and st["list"][0]["side"] == 1                          # 70 points = 0.35 of 200
    title, body = p[0][:2]
    assert title.startswith("JUMP UP") and "not a BUY" in title and "has not turned" in body and "lost" in body and "25050 CE is ₹100.00" in body
    assert not run(FLAT + [25000.0 + 5 * i for i in range(1, 9)])[1]                                       # 40 points: no jump
    assert not run(UP, vol=None)[1]                                                                        # a normal day's move unknown: silent


def test_it_must_leave_the_range_of_the_half_hour_before_it():
    dip = [25000.0] * 25 + [25000.0 - 10 * i for i in range(1, 9)] + [24920.0] * 6 + [24920.0 + 10 * i for i in range(1, 9)]
    assert J.found(bars(dip), len(dip) - 1, 200.0) == 0 and J.found(bars(UP), 46, 200.0) == 1


def test_it_names_the_option_it_runs_against_and_carries_the_record_of_its_kind():
    legs = [{"name": "25000 PE", "kind": "PE", "qty": 65}, {"name": "25100 CE", "kind": "CE", "qty": 65}]
    body = run(UP, rule=1, held=legs)[1][0][1]
    assert "against your 25000 PE" in body and "25100 CE:" not in body and "Your rule agrees: calls" in body and "not proven" in body
    down = FLAT + [25000.0 - 10 * i for i in range(1, 9)]
    t, body = run(down, rule=1, held=legs)[1][0][:2]
    assert t.startswith("JUMP DOWN") and "against your 25100 CE" in body and "still points the other way" in body


def test_paper_trade_exit_restart_and_live_record():
    st, _ = run(UP)
    st = json.loads(json.dumps(st))                                         # an engine restart
    st, p = run(UP + [25080.0], st, first=len(UP), bid=130.0)
    assert not p and st["list"][0].get("rs") is None                          # up 30%: held, not told again
    st, _ = run(UP + [25080.0] * 2, st, first=len(UP) + 1, bid=112.0)             # half the gain gone: out
    assert st["list"][0]["why"] == "LOCK" and st["list"][0]["rs"] == round(12 * 65 - 60)
    pub = J.public(st, MODEL)
    assert pub["live"] == {"n": 1, "won": 1, "total_rs": 720} and pub["tested"]["rule_silent"]["avg_rs"] < 0
    nxt, _ = J.step(st, at(30) + timedelta(days=1), bars(FLAT[:31]), 200.0, 0, {}, None, lambda k: {}, 65, lambda a, b: 60.0, [], MODEL)
    assert nxt["list"] == [] and nxt["record"][0]["rs"] == 720 and J.public(nxt, MODEL)["live"]["n"] == 1


def test_an_old_jump_is_not_sent_after_a_restart():
    st, p = J.step(None, at(60), bars(UP + [25080.0] * 13), 200.0, 0, chain(100.0, 99.0), "2026-12-29", lambda k: {}, 65, lambda a, b: 60.0, [], MODEL)
    assert not p and not st["list"]


def test_the_tested_record_is_the_published_one():
    t = MODEL["trades"]
    assert t["rule_silent"]["avg_rs"] < 0 < t["rule_agrees"]["avg_rs"] and t["rule_agrees"]["without_best_10_rs"] < 100
    assert all(45 <= v["right_side_pct"] <= 55 for v in MODEL["beforehand"]["by_reading"].values())
