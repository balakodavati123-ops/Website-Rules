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


def test_streak_cap_sizes_each_trade_from_1000_sequences():
    m = DEC.streak_mc(0.35)
    assert 8 <= m["streak_p95"] <= 16 and abs(m["risk_per_trade_pct"] - 10 / m["streak_p95"]) < 0.01
    s = DEC.size(100000, 120.0, 95.0, 65, m["risk_per_trade_pct"])        # 25 x 65 = 1,625 a lot > ~0.8% of 1 lakh
    assert s["lots"] == 0 and "would allow 1 lot" in s["why_lots"]
    assert DEC.size(500000, 120.0, 95.0, 65, 1.0)["lots"] == 2


def test_premarket_flags_extreme_gap():
    p = DEC.premarket(26000, -200, 14.0)
    assert p["directional_bias"] == "BEARISH" and p["extreme_gap"] and p["first_10min_range"][0] < 25800 < p["first_10min_range"][1]
    assert DEC.premarket(26000, 10, 14.0)["directional_bias"] == "NEUTRAL"


def _ctx(**kw):
    base = {"iv": 12.0, "call": {"direction": "UP", "hit": 56, "headline": "NIFTY up"}, "caution": {}, "tone": {}, "implied": 0, "prev": 25800.0,
            "quote": {"total_buy_quantity": 700, "total_sell_quantity": 300}, "capital": 500000.0, "lot": 65}
    base.update(kw)
    return base


def test_layered_setup_uses_epm_levels_then_breakeven_then_exit():
    st, bars = {}, _bars(330)
    S = bars[-1][4]
    new = DEC.step(T(14, 0), _ctx(S=S, hi=S, lo=25700, bars=bars, chain=_chain(S), prev=S - 10), st)
    p = next(x for x in new if x["type"] in ("setup", "breakout"))
    u = p["underlying"]
    sig = u["expected_move_pts"]
    assert abs(u["expected_move_target"] - (S + sig)) < 0.2 and abs(u["stop_loss"] - (S - 0.5 * sig)) < 0.2
    assert p["directional_bias"] == "BULLISH" and "hedged" in p["live_structure"]["type"] and len(p["projected_path"]) >= 2
    pz = DEC.step(T(14, 5), _ctx(S=S + 0.6 * sig, hi=S + 0.6 * sig, lo=25700, bars=bars, chain=_chain(S), prev=S - 10), st)
    assert [x["type"] for x in pz] == ["profit_zone"] and st["positions"][0]["stop"] == st["positions"][0]["entry"]
    DEC.step(T(14, 10), _ctx(S=S - 1, hi=S + 0.6 * sig, lo=25700, bars=bars, chain=_chain(S), prev=S - 10), st)
    pos = st["positions"][0]
    assert pos["status"] == "closed" and pos["why"] == "stop" and abs(pos["r"]) < 0.1 and st["calib"]["setups"] == 1


def test_breakout_beyond_the_envelope_projects_a_path():
    st, bars = {}, _bars(330)
    S = bars[-1][4]
    new = DEC.step(T(13, 0), _ctx(S=S, hi=S, lo=25000, bars=bars, chain=_chain(S), prev=S - 400, call={}, quote=None), st)
    b = [x for x in new if x["type"] == "breakout"]
    assert len(b) == 1 and b[0]["entry_window"][0] == "13:00" and b[0]["projected_path"][-1][1] > S


def test_losing_streak_cap_halts_new_setups():
    st, bars = {"calib": {"mc_days": 0, "mc_inside_10_90": 0, "pm_days": 0, "pm_dir_right": 0, "pm_in_range": 0, "setups": 0, "r_total": 0.0, "wins": 0, "streak": 30}}, _bars(330)
    S = bars[-1][4]
    new = DEC.step(T(14, 0), _ctx(S=S, hi=S, lo=25000, bars=bars, chain=_chain(S), prev=S - 400), st)
    assert st["risk"]["halted"] and not [x for x in new if x["type"] in ("setup", "breakout")]
