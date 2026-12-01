import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import smart_money as SM  # noqa: E402


def _day(net_long, net_short):
    return {"FII": {"Future Index Long": net_long, "Future Index Short": net_short}, "Client": {"Future Index Long": 1, "Future Index Short": 1}}


def test_history_fetches_days_newer_than_the_stored_ones():
    have = {f"2026-11-{d:02d}": _day(10, 20) for d in (12, 13, 16, 17, 18, 19)}
    asked = []

    def fake(d):
        asked.append(d)
        return _day(5, 20) if d >= date(2026, 11, 20) else None

    out = SM.history(date(2026, 11, 24), have, sessions=6, fetch=fake)
    assert "2026-11-24" in out and "2026-11-20" in out          # new days were fetched even though six were already stored
    assert len(out) == 6 and min(out) > "2026-11-12"
    assert date(2026, 11, 19) not in asked                      # stops at the newest stored day


def test_flow_leans_puts_after_big_fii_short_addition():
    parts = {"2026-11-27": _day(30000, 100000), "2026-11-30": _day(20000, 105000)}   # net -70,000 -> -85,000: 15,000 more short
    f = SM.flow(parts)
    assert f["chg"] == -15000 and f["lean"] == "PUTS" and f["long_pct"] == 16.0
    assert "puts" in f["text"]


def test_flow_no_lean_on_small_change():
    parts = {"2026-11-27": _day(30000, 100000), "2026-11-30": _day(31000, 100000)}
    assert SM.flow(parts)["lean"] == "NONE"
