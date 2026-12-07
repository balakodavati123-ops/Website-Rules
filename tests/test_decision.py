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


def _chain(S, iv=12.0):
    import math
    import epm as E
    k0, rows = round(S / 50) * 50, []
    T = E.years(375 * 1 + 200)
    for k in range(k0 - 500, k0 + 501, 50):
        c, p = E.bs(S, k, T, iv / 100, "CE"), E.bs(S, k, T, iv / 100, "PE")
        rows.append({"k": float(k), "ce": {"ask": round(c + 0.3, 2), "bid": round(max(0.05, c - 0.3), 2), "ltp": round(c, 2), "iv": iv, "oi": 1000},
                     "pe": {"ask": round(p + 0.3, 2), "bid": round(max(0.05, p - 0.3), 2), "ltp": round(p, 2), "iv": iv, "oi": 1000}})
    return {"atm": float(k0), "expiry": "2026-12-08", "lot": 65, "rows": rows}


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


def test_structure_candidates_are_hedged_debits_with_breakevens():
    import structures as STR
    S = 25812.0
    ch = _chain(S)
    cs = STR.candidates(ch, S, 1)
    assert [c["name"] for c in cs][:2] == ["hedged_call", "straddle"] and all({l["kind"] for l in c["legs"] if l["side"] == "B"} == {"CE", "PE"} for c in cs)
    e = STR.evaluate(cs[1], S, 230, 300, 900, [S + d for d in range(-200, 201, 20)])   # a big expected move: the straddle's target clears its cost
    assert e["net_debit"] > 0 and e["stop_exit"] < e["net_debit"] < e["target_exit"] and len(e["breakevens"]) == 2 and e["breakevens"][0] < S < e["breakevens"][1]
    f = STR.size(e, 25000, 0.8)
    assert f["lots"] == 0 and f["min_capital_one_lot_rs"] > 25000


def test_no_signal_when_every_structure_has_negative_expectancy():
    st, bars = {}, _bars(330)
    S = bars[-1][4]
    new = DEC.step(T(14, 0), _ctx(S=S, hi=S, lo=25700, bars=bars, chain=_chain(S), prev=S - 10, capital=25000.0), st)
    assert not [x for x in new if x["type"] in ("setup", "breakout")] and "positive expectancy" in st["last_skip"]["why"]
    assert len(st["last_skip"]["rejected"]) >= 6


def test_signal_schema_when_a_structure_pays(monkeypatch):
    import structures as STR
    monkeypatch.setattr(STR, "REALIZED_TO_IMPLIED", 2.2)            # a world where NIFTY moves far more than options price
    st, bars = {}, _bars(330)
    S = bars[-1][4]
    new = DEC.step(T(13, 0), _ctx(S=S, hi=S, lo=25000, bars=bars, chain=_chain(S), prev=S - 400, call={}, quote=None, capital=400000.0,
                                   validation={"non-directional": {"positive_backtest_expectancy": False}}), st)
    sig = [x for x in new if x["type"] in ("setup", "breakout")]
    assert len(sig) == 1
    p = sig[0]
    for k in ("strategy_structure", "capital_base_rs", "streak_risk_remaining_rs", "recommended_lots", "legs", "total_net_debit_rs", "expected_target_exit",
              "downside_stop_loss", "breakevens_at_expiry", "pnl_milestone", "rejected", "entry_window", "projected_path"):
        assert k in p, k
    assert p["strategy_structure"]["status"] == "PAPER ONLY" and p["pnl_milestone"]["target_rs"] == 50000 and any("naked" in r["structure"] for r in p["rejected"])
    assert p["expected_target_exit"]["structure_value"] > p["net_debit_per_unit"] > p["downside_stop_loss"]["structure_value"]


def test_losing_streak_cap_halts_new_setups():
    st, bars = {"calib": {"mc_days": 0, "mc_inside_10_90": 0, "pm_days": 0, "pm_dir_right": 0, "pm_in_range": 0, "setups": 0, "r_total": 0.0, "wins": 0, "streak": 30}}, _bars(330)
    S = bars[-1][4]
    new = DEC.step(T(14, 0), _ctx(S=S, hi=S, lo=25000, bars=bars, chain=_chain(S), prev=S - 400), st)
    assert st["risk"]["halted"] and not [x for x in new if x["type"] in ("setup", "breakout")]


def test_capital_follows_indmoney_buying_power_without_paper_compounding():
    st = {"calib": {"mc_days": 0, "mc_inside_10_90": 0, "pm_days": 0, "pm_dir_right": 0, "pm_in_range": 0, "setups": 3, "r_total": 1.0, "wins": 2, "pnl_rs": 5000.0}}
    bars = _bars(330)
    S = bars[-1][4]
    DEC.step(T(11, 0), _ctx(S=S, hi=S, lo=25700, bars=bars, chain=_chain(S), capital=31000.0, capital_source="INDmoney buying power"), st)
    assert st["risk"]["equity_rs"] == 31000 and st["risk"]["capital_source"] == "INDmoney buying power"
    DEC.step(T(11, 1), _ctx(S=S, hi=S, lo=25700, bars=bars, chain=_chain(S), capital=25000.0, capital_source="DESK_CAPITAL"), st)
    assert st["risk"]["equity_rs"] == 30000                      # base + paper P&L when not using the real account


def test_expiry_day_afternoon_rejects_far_otm_lottery_buys():
    import structures as STR
    S = 25812.0
    ch = {**_chain(S), "expiry": "2026-12-07"}                       # the chain expires today (T's date)
    sel = STR.select(ch, S, 1, 60, 150, T(13, 0), 400000.0, 1.0, [S + d for d in range(-100, 101, 10)])
    why = {r["structure"]: r["reason"] for r in sel["rejected"]}
    assert "expiry-day rule" in why.get("strangle_200", "") and "expiry-day rule" not in why.get("strangle_100", "")
    assert "expiry-day rule" not in why.get("hedged_call", "")         # the protective leg of a hedged pair is allowed
    sel_am = STR.select(ch, S, 1, 60, 300, T(11, 0), 400000.0, 1.0, [S + d for d in range(-100, 101, 10)])
    assert not any("expiry-day rule" in r["reason"] for r in sel_am["rejected"])


def test_expiry_day_allows_one_trade(monkeypatch):
    import structures as STR
    monkeypatch.setattr(STR, "REALIZED_TO_IMPLIED", 2.2)
    bars = _bars(330)
    S = bars[-1][4]
    kw = dict(S=S, hi=S, lo=25000, bars=bars, prev=S - 400, call={}, quote=None, capital=400000.0)
    earlier = {"id": "x", "type": "setup", "time": "10:00"}
    for expiry, expect in (("2026-12-07", 0), ("2026-12-08", 1)):
        st = {}
        DEC.step(T(12, 59), _ctx(**kw, chain={**_chain(S), "expiry": expiry}), st)
        st["payloads"] = [p for p in st["payloads"] if p["type"] not in ("setup", "breakout")] + [earlier]
        st["positions"] = []
        new = DEC.step(T(13, 0), _ctx(**kw, chain={**_chain(S), "expiry": expiry}), st)
        assert len([x for x in new if x["type"] in ("setup", "breakout")]) == expect, expiry
