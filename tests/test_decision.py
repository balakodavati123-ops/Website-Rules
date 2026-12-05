import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import decision as DEC  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
T = lambda h, m: datetime(2026, 12, 7, h, m, tzinfo=IST)


def _bars(n, start=25800.0, step=1.5):
    out, px = [], start
    for i in range(n):
        t = 555 + i
        o, px = px, px + step
        out.append([f"{t // 60:02d}:{t % 60:02d}", o, px + 3, o - 3, px, 1000])
    return out


def _chain(S):
    k = round(S / 50) * 50
    return {"atm": k, "expiry": "2026-12-08", "lot": 65, "rows": [{"k": k, "ce": {"ask": 120.0, "ltp": 119.5}, "pe": {"ask": 110.0, "ltp": 109.5}}]}


def test_monte_carlo_is_a_coherent_distribution():
    m = DEC.monte_carlo(26000, 26050, 25900, 13.0, 300, 20.0, seed=3)
    assert m["paths"] == 1000 and m["p5"] < m["p25"] < m["p50"] < m["p75"] < m["p95"]
    assert abs(m["p_break_up"] + m["p_break_down"] + m["p_inside"] - 1) < 1e-9 and sum(m["hist"]["counts"]) > 950
    assert DEC.monte_carlo(26000, 26050, 25900, 13.0, 300, 150.0, seed=3)["p_break_up"] > m["p_break_up"]


def test_size_respects_the_10pct_cap_and_two_lots():
    s = DEC.size(50000, 120.0, 90.0, 65)                      # 30 x 65 = 1,950 a lot; 10% of 50k = 5,000 -> 2 lots
    assert s["lots"] == 2 and s["risk_pct_capital"] <= 10
    assert DEC.size(15000, 120.0, 90.0, 65)["lots"] == 0       # one lot would risk 13% -> no trade


def test_premarket_flags_extreme_gap():
    p = DEC.premarket(26000, -200, 14.0)
    assert p["directional_bias"] == "BEARISH" and p["extreme_gap"] and p["first_10min_range"][0] < 25800 < p["first_10min_range"][1]
    assert DEC.premarket(26000, 10, 14.0)["directional_bias"] == "NEUTRAL"


def test_layered_setup_then_profit_zone_then_trailing_exit():
    st, ctxb = {}, {"iv": 12.0, "call": {"direction": "UP", "hit": 56, "headline": "NIFTY up"}, "caution": {}, "tone": {}, "implied": 0,
                    "quote": {"total_buy_quantity": 700, "total_sell_quantity": 300}, "capital": 100000.0, "lot": 65}
    bars = _bars(330)
    S = bars[-1][4]
    new = DEC.step(T(14, 0), {**ctxb, "S": S, "hi": S, "lo": 25700, "bars": bars, "chain": _chain(S)}, st)
    setups = [p for p in new if p["type"] == "setup"]
    assert len(setups) == 1 and setups[0]["direction"] == "BULLISH" and setups[0]["instrument"]["lots"] >= 1
    ins = setups[0]["instrument"]
    assert ins["stop"] < ins["entry"] < ins["target"] and setups[0]["underlying"]["stop"] < S
    a = st["positions"][0]["atr"]
    pz = DEC.step(T(14, 5), {**ctxb, "S": S + 1.2 * a, "hi": S + 1.2 * a, "lo": 25700, "bars": bars, "chain": _chain(S)}, st)
    assert [p["type"] for p in pz] == ["profit_zone"]
    DEC.step(T(14, 10), {**ctxb, "S": S + 3 * a, "hi": S + 3 * a, "lo": 25700, "bars": bars, "chain": _chain(S)}, st)
    DEC.step(T(14, 20), {**ctxb, "S": S + 0.5 * a, "hi": S + 3 * a, "lo": 25700, "bars": bars, "chain": _chain(S)}, st)   # gives back past the trail
    p = st["positions"][0]
    assert p["status"] == "closed" and p["why"] == "trailing stop" and p["r"] > 0 and st["calib"]["setups"] == 1
