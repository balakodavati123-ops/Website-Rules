"""The quantum desk's pre-open plan: a call or put to buy at 09:20 with target, stop and exit, worked out before 09:15, then confirmed or
called off at 09:20."""
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import preopen_q as PO   # noqa: E402
import qcall as QC       # noqa: E402
import quantum as Q      # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")


@pytest.fixture(scope="module")
def B():
    return Q.load_bank()


def test_plan_before_the_open_has_every_price_and_only_uses_past_days(B):
    R = PO.plan(B, "2025-06-10", 25100.0, 25196.0, 15.0, 0.002, "2025-06-12", 75, before="2025-06-10")
    assert R["ok"] and R["exit_by"] == "15:40" and R["entry_at"] == "09:20" and R["days_used"] == Q.KEEP
    assert all(d < "2025-06-10" for d in R["nearest"])
    lo, hi = R["band_920"]
    assert lo < 25196 < hi and R["close"][0] < R["close"][1] < R["close"][2]
    top = next(p for p in R["plans"] if p["name"] == R["top"])
    assert top["side"] in (1, -1)                                        # a call or a put: the straddle desk has its own straddle
    for p in R["plans"]:
        t = p["ticket"]
        assert t["entry"]["at"] == "09:20" and t["entry"]["pay"] > 0 and "09:20" < t["exit_by"] <= "15:40"
        if p.get("target"):
            assert t["target"]["px"] == round(p["pay"] * (1 + p["target"]), 2)
    assert R["verdict"] == ("BUY" if top["ev"] > 0 and top["ev_check"] > 0 else "WAIT")
    title, body = PO.words(R, "NSE pre-open auction")
    assert ("PRE-OPEN PLAN · BUY" in title) == (R["verdict"] == "BUY") and "NSE pre-open auction" in body


def test_on_expiry_day_it_never_buys_todays_options_and_exits_by_1515_if_it_did(B):
    assert Q.exit_at("2025-06-12", "2025-06-12") == Q.EXIT_M
    R = PO.plan(B, "2025-06-12", 25100.0, 25100.0, 15.0, 0.0, "2025-06-12", 75, before="2025-06-12")
    assert R["exit_by"] == "15:15" and all(p["ticket"]["exit_by"] <= "15:15" for p in R["plans"])


def test_confirm_at_920_inside_the_range_and_with_your_rule_only():
    R = {"ok": True, "verdict": "BUY", "best": "25200 PE", "band_920": [25130, 25230],
         "plans": [{"name": "25200 PE", "side": -1, "legs": [{"strike": 25200.0, "kind": "PE"}]}]}
    assert PO.confirm(R, 25180.0, 0)[1] == "confirmed"
    assert PO.confirm(R, 25180.0, -1)[1] == "confirmed"
    assert "your rule says UP" in PO.confirm(R, 25180.0, 1)[1]
    p, why = PO.confirm(R, 25300.0, 0)
    assert p is None and "outside the 25,130–25,230" in why
    assert PO.confirm({**R, "verdict": "WAIT", "best": None}, 25180.0, 0)[0] is None


def test_a_confirmed_plan_becomes_the_first_quantum_call_at_the_live_price():
    p = {"name": "25200 PE", "side": -1, "legs": [{"strike": 25200.0, "kind": "PE", "expiry": "2025-06-12"}], "target": 0.5, "stop": 0.25, "hold": None,
         "ev": 370.0, "ev_check": 160.0, "p_profit": 0.25}
    R = {"exit_by": "15:40", "band_920": [25130, 25230], "days_used": 400, "expiry": "2025-06-12"}
    st, pushes = QC.open_preopen({}, datetime(2025, 6, 10, 9, 20, tzinfo=IST), p, R, "NSE_FO|1", (149.0, 150.0), 75, "", "Tested 2023-2026: x")
    c = st["active"]
    assert c["entry"] == 150.0 and c["target"] == 225.0 and c["stop"] == 112.5 and c["until"] == "15:40" and c["source"] == "pre-open plan"
    assert "BUY PUT · NIFTY 25200 PE @ ₹150.00" in pushes[0][0] and "confirmed" in pushes[0][0]
    st2, out = QC.step(st, datetime(2025, 6, 10, 15, 40, tzinfo=IST), None, 0, "", lambda keys: {"NSE_FO|1": (140.0, 141.0)}, 75, None)
    assert st2["active"] is None and out and out[0][0].startswith("SELL 25200 PE @ ₹140.00 · TIME")


def test_prev_moves_are_yesterdays_close_to_close(B):
    pm = PO.prev_moves(B)
    i = 100
    assert pm[i] == pytest.approx(B["gap"][i - 1] + B["r"][i - 1].sum(), rel=1e-6)


def test_a_pre_open_buy_is_locked_to_a_map_until_its_kind_made_money_in_the_test():
    R = {"ok": True, "verdict": "BUY", "best": "25200 PE", "top": "25200 PE", "band_920": [25130, 25230], "close": [25000.0, 25150.0, 25300.0],
         "open_est": 25180.0, "prev_close": 25100.0, "gap_pts": 80.0, "days_used": 400,
         "plans": [{"name": "25200 PE", "side": -1, "ev": 120.0, "ev_check": 40.0}]}
    lost = {"auction": {"buy_signal": {"n": 50, "avg_rs": -200.0, "win_pct": 25.0}}}
    won = {"auction": {"buy_signal": {"n": 50, "avg_rs": 90.0, "win_pct": 45.0}}}
    G = PO.gate(R, lost, "auction")
    assert G["verdict"] == "WAIT" and G["best"] is None and G["locked"] == "25200 PE" and "lost" in G["lock_why"]
    assert PO.confirm(G, 25180.0, 0)[0] is None                         # nothing to confirm at 09:20
    title, body = PO.words(G, "NSE pre-open auction")
    assert title.startswith("PRE-OPEN MAP") and "25,130–25,230" in body and "not a trade" in body
    assert PO.gate(R, won, "auction") is R                                # a tested edge keeps the BUY
    assert PO.gate(R, {}, "auction")["lock_why"] == "not tested yet"
    assert PO.gate({**R, "verdict": "WAIT", "best": None}, lost, "auction")["verdict"] == "WAIT"
