"""The quantum desk (backend/quantum.py), its circuit check (backend/qcircuit.py) and the walk-forward test's calendar."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "quant"))
import qcircuit as QC  # noqa: E402
import quantum as Q  # noqa: E402


@pytest.fixture(scope="module")
def B():
    return Q.load_bank()


def chain_from(spot, mins, iv=0.13, half=0.6):
    """A small chain priced by the module's own Black-Scholes, bid and ask `half` either side of the model price."""
    rows = []
    for k in np.arange(round(spot / 50) * 50 - 300, round(spot / 50) * 50 + 301, 50):
        row = {"k": float(k)}
        for kind in ("CE", "PE"):
            px = float(Q.bs(spot, k, mins, iv, kind))
            row[kind.lower()] = {"bid": round(max(px - half, 0.05), 2), "ask": round(px + half, 2), "key": f"NSE_FO|{kind}{int(k)}"}
        rows.append(row)
    return rows


def test_the_bank_is_whole_and_sorted(B):
    n = len(B["days"])
    assert n > 1000 and B["r"].shape == (n, Q.DAY_MIN)
    assert list(B["days"]) == sorted(B["days"]) and len(set(B["days"])) == n
    assert np.abs(B["r"]).max() < 0.06                      # no one-minute move of 6%: the int16 scaling did not wrap
    assert (B["vix_prev"] > 5).all() and (B["vix_open"] > 5).all()


def test_live_features_match_the_bank(B):
    """Today's features built from closes must be the bank's own features for that day (same formulas, live and in tests)."""
    i, m = 600, 44
    r = B["r"][i].astype(float)
    prev, op = 20000.0, 20000.0 * math.exp(B["gap"][i])
    closes = op * np.exp(np.cumsum(r[: m + 1]))
    f0, mm = Q.live_features(B["vix_prev"][i], B["vix_open"][i], prev, op, list(closes))
    assert mm == m
    assert np.allclose(f0, Q.bank_features(B, m)[i], atol=1e-6)


def test_weights_only_use_earlier_days(B):
    d = str(B["days"][700])
    f0 = Q.bank_features(B, 44)[700]
    idx, w = Q.weights(B, f0, 44, before=d)
    assert len(idx) == Q.KEEP and abs(w.sum() - 1) < 1e-9 and (w > 0).all()
    assert all(str(B["days"][j]) < d for j in idx)
    assert w[0] == w.max()                                   # the closest day weighs most


def test_black_scholes_and_implied_volatility():
    S, K, mins = 26000.0, 26000.0, 375 * 3
    c, p = float(Q.bs(S, K, mins, 0.14, "CE")), float(Q.bs(S, K, mins, 0.14, "PE"))
    assert abs(c - p) < 1e-6                                 # at the money, no carry: call = put
    assert abs(Q.implied(c, S, K, mins, "CE") - 0.14) < 1e-4
    assert Q.implied(0.0, S, K, mins, "CE") == 0.0
    assert float(Q.bs(S, 25900, 0, 0.14, "CE")) == 100.0     # at expiry: what it is worth


def test_targets_stops_and_holds_on_a_known_path():
    """One path: the option goes 100 -> 140 over 40 minutes, then back to 100. +30% is reached at minute 30."""
    v = np.concatenate([np.linspace(100, 140, 41), np.linspace(139, 100, 40)])[None, :]
    w = np.ones(1)
    res = {(r["target"], r["stop"], r["hold"]): r for r in Q.evaluate(v, w, np.full(1, 100.0), np.zeros(1, int), 80, 65, 1, 0.0)}
    t30 = res[(0.3, None, None)]
    assert t30["p_target"] == 1.0 and t30["avg_hold"] == 30
    assert abs(t30["ev"] - (30 * 65 - Q.charges(6500, 130 * 65))) < 1e-6
    assert res[(None, None, 15)]["avg_hold"] == 15
    assert res[(None, None, None)]["ev"] < 0                 # held to the end: back to 100, so only the charges
    one = Q.play(v, np.full(1, 100.0), np.zeros(1, int), 80, 65, 1, 0.0, 0.3, None, None)
    assert abs(one[0] - t30["ev"]) < 1e-6                    # play() and evaluate() agree


def test_a_pullback_entry_that_never_comes_is_no_trade():
    v = np.linspace(100, 90, 50)[None, :]
    res = Q.evaluate(v, np.ones(1), np.full(1, 0.0), np.full(1, -1), 49, 65, 1, 0.0)
    assert all(r["ev"] == 0 for r in res)


def test_candidates_read_the_chain():
    rows = chain_from(26010, 375 * 2)
    C = Q.candidates(rows, 26010, 375 * 2)
    names = [c["name"] for c in C]
    assert "26000 straddle" in names and "26000 CE" in names and "25900 PE" in names and "26100 CE" in names
    ce = next(c for c in C if c["name"] == "26000 CE")["legs"][0]
    assert abs(ce["iv"] - 0.13) < 0.01                       # implied back from the mid
    assert Q.candidates([], 26000, 100) == []


def test_the_whole_plan_on_a_past_day(B):
    i = 900
    d, m = str(B["days"][i]), 60
    f0 = Q.bank_features(B, m)[i]
    spot, mte = 26000.0, Q.mins_to(d, d, m) + 375 * 2
    held = [{"name": "26000 CE", "strike": 26000.0, "kind": "CE", "bid": 150.0, "ask": 151.0, "paid": 120.0}]
    R = Q.plan(B, f0, m, spot, float(B["vix_open"][i]), Q.candidates(chain_from(spot, mte), spot, mte), mte, 65, before=d, held=held,
               circuit=lambda pnl, w: {"n": len(pnl), "w": float(w.sum())})
    assert R["ok"] and R["days_used"] == Q.KEEP
    evs = [p["ev"] for p in R["plans"]]
    assert evs == sorted(evs, reverse=True)
    assert any(p["side"] == 0 for p in R["plans"])
    lo, mid, hi = R["close"]
    assert lo < mid < hi
    assert R["cone"][0][0] == m + 5 and all(r[1] <= r[2] <= r[3] <= r[4] <= r[5] for r in R["cone"])
    assert R["circuit"]["n"] > 0
    assert R["held"] and R["held"][0]["name"] == "26000 CE"
    for p in R["plans"]:
        assert 0 <= p["p_profit"] <= 1 and p["worst5"] <= p["ev"] + 1e-6 or p["p_trade"] < 1


def test_minutes_to_expiry():
    assert Q.mins_to("2026-12-14", "2026-12-14", 0) == 374            # Monday, after 09:15: the rest of the day
    assert Q.mins_to("2026-12-11", "2026-12-15", 374) == 375 * 2      # Friday close to Tuesday close: Monday and Tuesday


def test_snapshot_fills_gaps_and_stops_late(B):
    bars = [["09:15", 0, 0, 0, 26000.0, 0], ["09:16", 0, 0, 0, 26010.0, 0], ["09:18", 0, 0, 0, 26020.0, 0]]
    assert Q.closes_by_minute(bars) == [26000.0, 26010.0, 26010.0, 26020.0]
    ch = {"expiry": "2026-12-15", "lot": 65, "rows": chain_from(26000, 375 * 2)}
    early = Q.snapshot(B, "2026-12-14", bars, 26020, 14, 14, 25990, 26000, ch)
    assert not early["ok"] and "5 minutes" in early["why"]
    bars = [[f"{(555 + m) // 60:02d}:{(555 + m) % 60:02d}", 0, 0, 0, 26000.0 + m % 7, 0] for m in range(60)]
    S = Q.snapshot(B, "2026-12-14", bars, 26003, 14, 14.2, 25990, 26000, ch, held=[{"name": "26000 PE", "strike": 26000.0, "kind": "PE", "bid": 90, "ask": 91, "expiry": "2026-12-15"}])
    assert S["ok"] and S["at"] == "10:15" and S["verdict"] in ("BUY", "WAIT") and S["plans"][0]["words"].startswith("BUY ")
    assert S["held"][0]["words"].split()[0] in ("HOLD", "SELL")
    late = [[f"{(555 + m) // 60:02d}:{(555 + m) % 60:02d}", 0, 0, 0, 26000.0, 0] for m in range(358)]
    assert not Q.snapshot(B, "2026-12-15", late, 26000, 14, 14, 25990, 26000, ch)["ok"]                   # 15:12 on its expiry day: out by 15:15
    L = Q.snapshot(B, "2026-12-14", late, 26000, 14, 14, 25990, 26000, ch)                               # 15:12 the day before: it trades to 15:45
    assert L["ok"] and L["exit_by"] == "15:40" and all(p["ticket"]["exit_by"] <= "15:40" for p in L["plans"])
    later = [[f"{(555 + m) // 60:02d}:{(555 + m) % 60:02d}", 0, 0, 0, 26000.0, 0] for m in range(376)]
    assert not Q.snapshot(B, "2026-12-14", later, 26000, 14, 14, 25990, 26000, ch)["ok"]                  # 15:35: too late for a new plan


def test_the_plan_in_words():
    p = {"name": "26000 CE", "side": 1, "dip": 20, "target": 0.5, "stop": 0.25, "hold": 30}
    assert Q.words(p, 45) == "BUY 26000 CE on a 20-point dip within the hour · exit +50% / -25% / by 10:30"
    assert Q.words({**p, "dip": 0, "target": None, "hold": None}, 45) == "BUY 26000 CE now · exit -25% / by 15:15"


def test_the_circuit_bands_keep_the_chance_of_profit():
    rng = np.random.default_rng(5)
    pnl, w = rng.normal(-100, 900, 400), rng.random(400)
    p, edges = QC.bands(pnl, w)
    assert len(p) == 2 ** QC.QUBITS and abs(p.sum() - 1) < 1e-9 and edges[2 ** (QC.QUBITS - 1)] == 0
    assert abs(p[2 ** (QC.QUBITS - 1):].sum() - (w * (pnl > 0)).sum() / w.sum()) < 1e-9


def test_the_circuit_agrees_with_the_count():
    pytest.importorskip("qiskit_algorithms")
    rng = np.random.default_rng(9)
    pnl, w = rng.normal(50, 700, 300), rng.random(300)
    r = QC.p_profit(pnl, w)
    assert r["low"] - 0.01 <= r["exact"] <= r["high"] + 0.01 and abs(r["p"] - r["exact"]) < 0.02


def test_the_backtest_calendar():
    import run_quantum_backtest as RB
    assert str(RB.expiry_of("2025-08-26")) == "2025-08-28"           # Thursday expiries to August 2025
    assert str(RB.expiry_of("2025-09-02")) == "2025-09-09"           # on a Tuesday expiry day: next week's
    assert str(RB.expiry_of("2026-12-14")) == "2026-12-15"
    assert RB.iv_mult(1) == 0.85 and RB.iv_mult(6) == 0.92 and RB.iv_mult(9) == 1.0


def test_the_paper_desk_one_trade_a_day_on_its_own_plan():
    snap = {"ok": True, "verdict": "BUY", "check": 5.0, "plans": [{"name": "26000 PE", "side": -1, "legs": [{"key": "K"}], "target": 0.3, "stop": 0.15, "hold": 30,
                                                                     "dip": 20, "ev": 50.0, "p_profit": 0.4, "words": "BUY 26000 PE on a 20-point rise"}]}
    px = {"K": (100.0, 101.0)}
    q = lambda keys: {k: px[k] for k in keys}  # noqa: E731
    b = {}
    Q.paper_step(b, "2026-12-14", 10, snap, 26000, q, 65)
    assert b["ticket"] is None                                          # not before 09:30
    Q.paper_step(b, "2026-12-14", 20, snap, 26000, q, 65)
    assert b["ticket"]["status"] == "WAITING" and b["ticket"]["trigger"] == 26020
    Q.paper_step(b, "2026-12-14", 22, snap, 26025, q, 65)
    assert b["ticket"]["status"] == "OPEN" and b["ticket"]["entry"] == 101.0   # bought at the ask
    px["K"] = (132.0, 133.0)
    Q.paper_step(b, "2026-12-14", 30, snap, 26040, q, 65)
    t = b["ticket"]
    assert t["status"] == "CLOSED" and t["why"] == "target" and t["exit"] == 132.0
    assert abs(t["pnl_rs"] - (31 * 65 - Q.charges(101 * 65, 132 * 65))) < 0.1
    Q.paper_step(b, "2026-12-14", 40, snap, 26040, q, 65)
    assert len(b["record"]) == 1                                         # one a day
    Q.paper_step(b, "2026-12-15", 40, {**snap, "verdict": "WAIT"}, 26040, q, 65)
    assert b["ticket"] is None and Q.paper_summary(b)["trades"] == 1


def test_the_paper_desk_gives_up_on_a_pullback_that_never_comes_and_leaves_by_1515():
    snap = {"ok": True, "verdict": "BUY", "check": 5.0, "plans": [{"name": "26000 CE", "side": 1, "legs": [{"key": "K"}], "target": None, "stop": None, "hold": None,
                                                                     "dip": 40, "ev": 50.0, "p_profit": 0.4}]}
    q = lambda keys: {"K": (50.0, 51.0)}  # noqa: E731
    b = {}
    Q.paper_step(b, "2026-12-14", 100, snap, 26000, q, 65)
    Q.paper_step(b, "2026-12-14", 161, snap, 26000, q, 65)
    assert b["record"][-1]["status"] == "MISSED" and b["record"][-1]["pnl_rs"] == 0
    b2 = {}
    Q.paper_step(b2, "2026-12-14", 280, {**snap, "plans": [{**snap["plans"][0], "dip": 0}]}, 26000, q, 65)
    Q.paper_step(b2, "2026-12-14", 281, snap, 26000, q, 65)
    assert b2["ticket"]["status"] == "OPEN"
    Q.paper_step(b2, "2026-12-14", Q.EXIT_M, snap, 26000, q, 65)
    assert b2["ticket"]["status"] == "CLOSED" and b2["ticket"]["why"] == "15:15"


def test_the_odds_of_the_coach_prices(B):
    """For a held option: the chance its bid reaches the coach's upper price before its lower price by 15:15 (and the reverse)."""
    i, m = 900, 120
    d = str(B["days"][i])
    f0 = Q.bank_features(B, m)[i]
    spot, mte = 26000.0, 375 * 2
    held = [{"name": "26000 CE", "strike": 26000.0, "kind": "CE", "bid": 150.0, "ask": 151.0, "levels": {"up": 180.0, "down": 120.0}},
            {"name": "26000 PE", "strike": 26000.0, "kind": "PE", "bid": 150.0, "ask": 151.0, "levels": {"up": 1e6, "down": 1.0}}]
    R = Q.plan(B, f0, m, spot, float(B["vix_open"][i]), [], mte, 65, before=d, held=held)
    o = R["held"][0]["odds"]
    assert 0 < o["up"] < 1 and 0 < o["down"] < 1 and o["up"] + o["down"] <= 1.0001 and o["up_px"] == 180.0
    far = R["held"][1]["odds"]
    assert far["up"] == 0 and far["down"] == 0                       # neither price is reachable today


def test_every_plan_carries_its_whole_trade_in_prices(B):
    ch = {"expiry": "2026-12-22", "lot": 65, "rows": chain_from(26000, 375 * 5)}
    bars = [[f"{(555 + m) // 60:02d}:{(555 + m) % 60:02d}", 0, 0, 0, 26000.0 + m % 5, 0] for m in range(60)]
    S = Q.snapshot(B, "2026-12-16", bars, 26002, 14, 14.1, 25990, 26000, ch)
    assert S["ok"] and S["exit_by"] == "15:40"
    for p in S["plans"]:
        t = p["ticket"]
        assert t["entry"]["pay"] > 0 and t["lot_cost"] == round(t["entry"]["pay"] * 65) and "10:15" <= t["exit_by"] <= "15:40"
        if p.get("target"):
            assert t["target"]["px"] == round(t["entry"]["pay"] * (1 + p["target"]), 2)
        if p.get("stop"):
            assert t["stop"]["px"] == round(t["entry"]["pay"] * (1 - p["stop"]), 2)
        if len(p["legs"]) == 1 and p.get("target") and t["target"]["nifty"]:          # a call's target is above NIFTY now, a put's below
            assert (t["target"]["nifty"] > 26002) == (p["side"] > 0)
        if p.get("dip"):
            assert t["entry"]["how"] == "dip" and abs(t["entry"]["nifty"] - 26002) == p["dip"]


def test_paths_after_1529_hold_still_and_exit_later_than_1515():
    B = Q.load_bank()
    idx = np.arange(5)
    P = Q.paths(B, idx, 300, 26000.0, 14.0, upto=Q.LATE_M)
    assert P.shape[1] == Q.LATE_M - 300 and np.allclose(P[:, Q.BANK_END - 300 - 1:], P[:, [Q.BANK_END - 300 - 1]])
    assert Q.exit_at("2026-12-16", "2026-12-22") == Q.LATE_M and Q.exit_at("2026-12-22", "2026-12-22") == Q.EXIT_M
