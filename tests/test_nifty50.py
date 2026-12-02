import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import nifty50 as N  # noqa: E402

NOW = datetime(2026, 12, 2, 11, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))


def test_weights_match_the_factsheet_totals():
    assert abs(sum(N.WEIGHT.values()) - 100) < 0.05 and len(N.WEIGHT) == 50
    assert N.WEIGHT["HDFCBANK"] == 11.09 and "HDFCBANK" in N.EXACT and "TCS" not in N.EXACT


def test_contributions_add_up_and_drivers_map_to_stocks():
    qs = {s: [100.0, -1.0, 101.0, 99.0, 1000] for s in N.WEIGHT}
    qs["INDIGO"] = [100.0, -3.0, 103, 97, 1000]
    qs["ONGC"] = [100.0, 2.0, 102, 98, 1000]
    news = [{"time": "02 Dec 10:10", "source": "ET", "headline": "IndiGo shares fall as crude jumps on Hormuz attacks"}]
    o = N.build(NOW, qs, 26000.0, news, [{"key": "brent", "chg_pct": 4.0}], [], None, {})
    s = o["summary"]
    assert s["down"] == 49 and s["up"] == 1 and "sell-off" in s["mood"]
    assert abs(s["pts"] - sum(r["pts"] for r in o["stocks"])) < 0.5 and -300 < s["pts"] < -250
    crude = next(d for d in o["drivers"] if d["driver"] == "crude")
    assert "INDIGO" in crude["hurt"] and "ONGC" in crude["helped"]
    ind = next(r for r in o["stocks"] if r["sym"] == "INDIGO")
    assert ind["news"] and ind["drivers"][0]["effect"] == "hurts"


def test_narrow_move_is_flagged():
    qs = {s: [100.0, -0.3, 101, 99, 1000] for s in N.WEIGHT}
    for s in ("HDFCBANK", "ICICIBANK", "RELIANCE", "BHARTIARTL"):
        qs[s] = [100.0, 2.5, 103, 99, 1000]
    o = N.build(NOW, qs, 26000.0, [], [], [], None, {})
    assert o["summary"]["weighted_chg"] > 0.15 and "narrow" in o["summary"]["narrow"]


def test_volume_read_uses_the_time_of_day_profile():
    prof = {f"{9 + (15 + m) // 60:02d}:{(15 + m) % 60:02d}": 1 / 375 for m in range(375)}
    bars = [[f"{9 + (15 + m) // 60:02d}:{(15 + m) % 60:02d}", 100, 100, 100, 100 + m * 0.02, 1000 if m < 45 else 3000] for m in range(60)]
    v = N.volume_read(bars, prof)
    assert v["level"] == "heavy" and v["rv15"] > 1.3 and v["direction"] == "rising" and v["per_min"]["09:15"] == 1000
