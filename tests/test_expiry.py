"""NSE expiry-day rules (backend/expiry.py): Tuesday weekly expiry since Sep 2025 (Thursday before), holiday shift to the previous trading
day, the monthly as the month's last expiry, and the extra 2% margin on options sold on expiry day."""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import expiry as X        # noqa: E402

DUSSEHRA, GURU_NANAK = date(2026, 10, 20), date(2026, 11, 24)


def test_weekly_expiry_is_tuesday_and_moves_back_for_a_holiday():
    assert X.weekly_expiry(date(2026, 12, 3)) == date(2026, 12, 8)              # Thursday -> next Tuesday
    assert X.weekly_expiry(date(2026, 12, 8)) == date(2026, 12, 8)              # expiry day itself
    assert X.weekly_expiry(date(2026, 10, 14), {DUSSEHRA}) == date(2026, 10, 19)  # NSE's Monday expiry for Dussehra week
    assert X.weekly_expiry(date(2026, 10, 19), {DUSSEHRA}) == date(2026, 10, 19)
    assert X.weekly_expiry(date(2025, 3, 24)) == date(2025, 3, 27)              # Thursday expiries before 1 Sep 2025


def test_monthly_expiry_and_flags():
    assert X.monthly_expiry(2026, 11, {GURU_NANAK}) == date(2026, 11, 23)       # NSE's Monday monthly expiry in Nov 2026
    assert X.monthly_expiry(2026, 12) == date(2026, 12, 29)
    assert X.is_expiry_day(date(2026, 12, 8)) and not X.is_monthly_expiry(date(2026, 12, 8))
    assert X.is_monthly_expiry(date(2026, 12, 29))
    assert not X.is_expiry_day(date(2026, 12, 9))


def test_extra_margin_and_day_card():
    assert X.extra_elm_rs(26000, 1) == 33800                                     # 2% of 26,000 x 65
    card = X.day_card(date(2026, 12, 8), 26000, {"playbook": {"verdict": "x"}})
    assert card["expiry_today"] and card["next_expiry"] == "2026-12-08" and card["playbook"] == {"verdict": "x"}
    assert any("33,800" in r for r in card["rules"])
    assert not X.day_card(date(2026, 12, 9), None, None)["expiry_today"]


def test_day_card_trusts_the_live_chain_expiry():
    c = X.day_card(date(2026, 11, 23), 26000, None, chain_expiry="2026-11-23")      # Guru Nanak Jayanti shift: Monday monthly expiry
    assert c["expiry_today"] and c["monthly"] and any("one trade" in r for r in c["rules"])
    w = X.day_card(date(2026, 12, 22), 26000, None, chain_expiry="2026-12-22")
    assert w["expiry_today"] and not w["monthly"]
    assert not X.day_card(date(2026, 12, 21), 26000, None, chain_expiry="2026-12-22")["expiry_today"]
