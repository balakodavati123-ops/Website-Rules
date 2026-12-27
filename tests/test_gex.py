"""The gamma exposure study (quant/run_gex.py): the gamma sum, the untouched strike, and the trade, on made-up numbers."""
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "quant"), str(ROOT / "backend")]
G = pytest.importorskip("run_gex")
from scipy.special import ndtr  # noqa: E402


def black(F, K, w, s):
    d1 = np.log(F / K) / w + w / 2
    return s * (F * ndtr(s * d1) - K * ndtr(s * (d1 - w)))


def world(call_oi=1000.0, put_oi=1000.0, big=None):
    """One day: NIFTY flat at 25,000 with its opening range 24,990-25,010, options priced at 1% total volatility, expiry the same day."""
    a = np.tile([25000.0, 25010.0, 24990.0, 25000.0], (375, 1))
    q = {}
    for k in range(24500, 25501, 50):
        for t, s, oi in (("CE", 1, call_oi), ("PE", -1, put_oi)):
            n = oi * (5 if big == (k, t) else 1)
            q[(k, t)] = (np.full(375, black(25000.0, k, 0.01, s), "f4"), np.ones(375, "f4"), np.full(375, n, "f4"), np.float32(n), np.zeros(375, "i2"))
    G.DAYS, G.OPTS = {"2026-12-22": a}, {"2026-12-22": [("2026-12-22", q)]}
    return a, q


def test_the_volatility_comes_back_out_of_the_price():
    K = np.array([24800.0, 25000.0, 25200.0])
    for s in (1, -1):
        assert np.allclose(G.total_vol(black(25000.0, K, 0.012, s), 25000.0, K, np.full(3, s > 0)), 0.012, atol=1e-6)
    assert np.isnan(G.total_vol(np.array([0.0]), 25000.0, np.array([26000.0]), np.array([True])))[0]


def test_gamma_is_weighted_by_open_interest_and_highest_at_the_money():
    world(call_oi=1000, put_oi=2100)
    ks, c, p, _, _ = G.gex_day("2026-12-22")
    assert ks[np.argmax(c[5])] == 25000 and np.allclose(p[5] / c[5], 2.1, rtol=1e-3)
    want = np.exp(-0.005 ** 2 / 2) / np.sqrt(2 * np.pi) / (25000 * 0.01) * 1000 * 25000.0 ** 2 * 0.01 / 1e7       # gamma x OI x NIFTY squared x 1%, in crore
    assert c[5][list(ks).index(25000)] == pytest.approx(want, rel=1e-3)


def test_the_target_is_the_biggest_strike_not_touched_today():
    world(put_oi=2100, big=(24800, "PE"))
    g = G.gex_day("2026-12-22")
    call, put, up, dn = G.reading(g, 30, 25010.0, 24990.0)
    assert put / call > 2 and dn == 24800 and up == 25050
    assert G.reading(g, 30, 25010.0, 24790.0)[3] == 24750                 # 24,800 was traded today: left out
    assert G.reading(g, 3, 25010.0, 24990.0) is None                      # before the first reading


def test_the_trade_ends_at_the_target_the_stop_or_the_clock():
    a, q = world(put_oi=2100)
    d = "2026-12-22"
    a[60:, 2] = 24840.0
    q[(25000, "PE")][0][60:] = 170.0
    t = G.play(d, 30, -1, 24850.0, 25010.0, "range")
    assert t["why"] == "TARGET" and t["held"] == 60 - 31 and t["rs"] > 0
    a[45:, 3] = 25020.0                                                   # a close above the opening range first
    assert G.play(d, 30, -1, 24850.0, 25010.0, "range")["why"] == "STOP"
    t = G.play(d, 30, -1, 24000.0, 25010.0, "none")
    assert t["why"] == "TIME" and t["held"] == G.OUT_BY - 31


def test_the_rank_uses_past_days_only():
    import pandas as pd
    f = G.ranker(pd.Series(range(100), index=[f"d{i:03d}" for i in range(100)]))
    assert np.isnan(f("d030", 5)) and f("d080", 1000) == 1.0 and f("d080", 40) == 0.5
