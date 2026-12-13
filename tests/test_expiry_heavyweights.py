"""The expiry heavyweights study (quant/run_expiry_heavyweights.py): reading one stock, the ten together, the buyers/sellers signal and
the strike picks, on hand-made minutes (no network)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "quant"))
import run_expiry_heavyweights as H      # noqa: E402


def minutes(close_at_high: bool, px=100.0, n=375):
    """Every minute ranges 99.5..100.5 and closes at its high (buyers) or its low (sellers)."""
    c = px + 0.5 if close_at_high else px - 0.5
    return [(px, px + 0.5, px - 0.5, c, 1000.0)] * n


def test_stock_day_fills_gaps_and_keeps_minutes():
    cd = [["2026-12-15T09:17:00+05:30", 1, 2, 0.5, 1.5, 10, 0], ["2026-12-15T09:15:00+05:30", 1, 1.2, 0.9, 1.1, 5, 0]]
    d = H.stock_day(cd)["2026-12-15"]
    assert d[0] == (1.0, 1.2, 0.9, 1.1, 5.0) and d[1] == (1.1, 1.1, 1.1, 1.1, 0.0) and d[2][3] == 1.5


def test_read_stock_buyers_and_sellers():
    r = H.read_stock(minutes(True), prev_close=99.0, m=200)
    assert r["up"] and r["above_vwap"] and r["press"] == 1.0       # closes at 100.5, VWAP of typical prices is 100.17
    r = H.read_stock(minutes(False), prev_close=101.0, m=200)
    assert r["down"] and r["below_vwap"] and r["press"] == -1.0
    assert H.read_stock([None] * 375, 100.0, 10) is None and H.read_stock(minutes(True), 0, 10) is None


def test_read_stock_vwap_uses_only_minutes_so_far():
    a = [(100, 100.5, 99.5, 100, 1000.0)] * 100 + [(110, 110.5, 109.5, 110, 1000.0)] * 275
    assert H.read_stock(a, 99.0, 150)["above_vwap"] and not H.read_stock(a, 99.0, 50)["above_vwap"]


def test_heavy_read_needs_eight_and_weights():
    up = {"up": True, "down": False, "above_vwap": True, "below_vwap": False, "press": 0.5}
    dn = {"up": False, "down": True, "above_vwap": False, "below_vwap": True, "press": -0.5}
    assert H.heavy_read([(1, up)] * 7 + [(1, None)] * 3) is None
    h = H.heavy_read([(11.09, dn)] + [(1, up)] * 9)
    assert round(h["up_w"], 3) == round(9 / 20.09, 3) and round(h["press"], 3) == round((9 * 0.5 - 11.09 * 0.5) / 20.09, 3)


def test_signal_levels_and_the_nifty_check():
    h = {"up_w": 0.65, "down_w": 0.35, "vwap_w": 0.65, "below_w": 0.35, "press": 0.03}
    assert H.signal(h, 0.0, "BUYERS") == 1 and H.signal(h, 0.0, "STRONG") == 0
    assert H.signal(h, -0.06, "BUYERS") == 0                                   # NIFTY falling in the last 15 minutes blocks it
    s = {"up_w": 0.2, "down_w": 0.8, "vwap_w": 0.2, "below_w": 0.8, "press": -0.1}
    assert H.signal(s, 0.0, "STRONG") == -1 and H.signal(s, 0.1, "STRONG") == 0 and H.signal(None, 0.0) == 0


def test_pick_strike_nearest_the_money_under_the_cap():
    by = {("CE", 26050.0): ([25.0] * 375,), ("CE", 26100.0): ([9.0] * 375,), ("CE", 26150.0): ([4.0] * 375,), ("CE", 26300.0): ([0.2] * 375,),
          ("PE", 25900.0): ([8.0] * 375,), ("PE", 25950.0): ([12.0] * 375,)}
    assert H.pick_strike(by, "CE", 26000.0, 200, 10.0) == 26100.0
    assert H.pick_strike(by, "CE", 26000.0, 200, 5.0) == 26150.0               # Rs 0.20 is below the Rs 0.30 floor
    assert H.pick_strike(by, "PE", 26000.0, 200, 10.0) == 25900.0
    assert H.pick_strike(by, "CE", 26100.0, 200, 10.0) == 26150.0              # at least one strike out of the money


def test_the_published_result_carries_its_caveats():
    import json
    R = json.loads(H.OUT.read_text())
    assert R["expiry_days"] >= 100 and "not in any reachable archive" in R["order_books"]
    assert {"first_1230_1300", "first"} <= {g["when"] for g in R["grid"]} and "control_no_signal" in R
    cell = next(g for g in R["grid"] if (g["level"], g["when"], g["pick"], g["target"]) == ("STRONG", "first_1230_1300", "under_10", "2x"))
    assert cell["trades"] >= 15 and "first_half" in cell and "net_without_best3_rs" in cell
