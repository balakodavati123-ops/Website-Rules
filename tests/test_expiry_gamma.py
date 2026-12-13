"""The expiry-day cheap-option study (quant/run_expiry_gamma.py): the trade, the fills and charges, and the "predictable day" filters,
on hand-made prices (no network)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "quant"))
import run_expiry_gamma as G          # noqa: E402
from src.backtest.costs import charges  # noqa: E402


def path(base=5.0, spikes=()):
    c, h = [None] * 375, [None] * 375
    for m in range(270, 375):
        c[m] = h[m] = base
    for a, b, px, hi in spikes:
        for m in range(a, b):
            c[m], h[m] = px, hi
    return c, h


def test_first_profit_sells_at_the_first_close_above_breakeven():
    c, h = path(5.0, [(300, 302, 5.5, 5.6), (305, 310, 6.5, 6.8), (310, 375, 1.0, 1.2)])
    t = G.trade(c, h, 285, "first_profit")
    paid, sold = 5.0 + 0.10, 6.5 - 0.10                      # slippage Rs 0.10 each way
    want = (sold - paid) * 65 - charges(paid * 65, sold * 65, orders=2)["total"]
    assert t["exit_m"] == 305 and t["paid"] == 5.1 and t["sold"] == 6.4       # 5.5 (5.4 after slippage) was still below breakeven
    assert abs(t["net"] - want) < 0.01 and t["net"] > 0 and t["hit"]
    # 1 lot of a Rs 5 option needs about +14% before it is in profit after Rs 40 brokerage and the rest
    assert 0.12 < (5.83 - paid) / paid < 0.16


def test_hold_and_unreached_targets_sell_at_1515():
    c, h = path(5.0, [(305, 310, 6.5, 6.8), (310, 375, 1.0, 1.2)])
    for tg in ("hold", "2x", "5x"):
        t = G.trade(c, h, 285, tg)
        assert t["exit_m"] == G.EXIT_M and t["sold"] == 0.9 and t["net"] < -300 and not t["hit"]
        assert t["best_x"] == round(6.4 / 5.1, 2)


def test_target_on_close_and_the_limit_upper_bound():
    c, h = path(4.0, [(320, 321, 7.0, 9.0), (321, 375, 8.5, 8.6)])
    t = G.trade(c, h, 285, "2x")
    assert t["exit_m"] == 321 and t["hit"] and t["sold"] == 8.4   # the 7.0 close (6.9 after slippage) is short of 2 x 4.1 = 8.2
    at = lambda px: (px - 4.1) * 65 - charges(4.1 * 65, px * 65, orders=2)["total"]
    assert abs(t["net_limit"] - at(8.2)) < 0.01                # a resting sell at 8.2 fills inside the 9.0 spike, at 8.2 itself
    c, h = path(4.0, [(320, 321, 7.0, 9.0), (321, 375, 1.0, 1.1)])
    t = G.trade(c, h, 285, "2x")
    assert t["exit_m"] == G.EXIT_M and t["net"] < 0 < t["net_limit"]   # the spike never closed above the target: only the limit caught it


def test_worthless_option_never_goes_below_zero():
    c, h = path(0.05)
    t = G.trade(c, h, 285, "hold")
    assert t["sold"] == 0.0 and t["paid"] == 0.15


def cx(day=0.0, open_=0.0, hour=0.0, hi=100.0, lo=100.0, spot=100.0, hour_range=0.5):
    return {"spot": spot, "open": 100.0, "prev": 100.0, "day_pct": day, "open_pct": open_, "hour_pct": hour, "day_hi": hi, "day_lo": lo,
            "hour_range_pct": hour_range}


def test_filters_decide_with_what_is_known_at_entry():
    assert G.choose("every_expiry", cx()) == "all"
    assert G.choose("rule_proxy", cx(day=0.6, hour=0.2, open_=0.3)) == "call"
    assert G.choose("rule_proxy", cx(day=-0.6, hour=-0.2, open_=-0.3)) == "put"
    assert G.choose("rule_proxy", cx(day=0.6, hour=-0.2)) is None           # the last hour is running against it
    assert G.choose("rule_proxy", cx(day=0.4, hour=0.2)) is None
    assert G.choose("rule_proxy_03", cx(day=0.4, hour=0.2, open_=0.1)) == "call"
    assert G.choose("trend_open", cx(open_=-0.7)) == "put"
    assert G.choose("at_extreme", cx(spot=101.0, hi=101.05, lo=100.0)) == "call"
    assert G.choose("at_extreme", cx(spot=100.5, hi=101.05, lo=100.0)) is None
    assert G.choose("coiled", cx(hour_range=0.2)) == "both" and G.choose("coiled", cx(hour_range=0.3)) is None
    assert G.choose("big_day", cx(open_=0.4, hi=101.2, lo=100.0)) == "call"


def test_cheap_vs_past_uses_only_earlier_days_and_needs_ten():
    past = [0.004] * 9
    assert G.choose("cheap_vs_past", cx(spot=25000.0), straddle=50.0, past_moves=past) is None
    past.append(0.004)                                          # median move 0.4% of 25,000 = 100 points
    assert G.choose("cheap_vs_past", cx(spot=25000.0), straddle=50.0, past_moves=past) == "both"
    assert G.choose("cheap_vs_past", cx(spot=25000.0), straddle=120.0, past_moves=past) is None


def test_minute_arrays_reads_newest_first_and_carries_forward():
    cd = [["2025-11-25T14:02:00+05:30", 3, 3.5, 2.9, 3.2, 10, 0], ["2025-11-25T14:00:00+05:30", 4, 4.1, 3.9, 4.0, 5, 0]]
    c, h, v = G.minute_arrays(cd)
    assert c[284] is None and c[285] == 4.0 and c[286] == 4.0 and c[287] == 3.2 and h[287] == 3.5 and v[286] == 0


def test_stats_reports_the_bootstrap_range_and_without_best_days():
    s = G.stats([100, -50, -50, -50, -50, -50, -50, 1000, -50, -50])
    assert s["net_without_best3_rs"] == -350 and s["avg_rs_90pct_range"][0] <= s["avg_rs"] <= s["avg_rs_90pct_range"][1]
