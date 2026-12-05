import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import event_agent as EA  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def _qs(bank, nbfc):
    q = {s: [100.0, bank, 0, 0, 0] for s in EA.BANKS}
    q.update({s: [100.0, nbfc, 0, 0, 0] for s in EA.NBFC})
    return q


def test_rbi_hike_signals_only_once_prices_confirm():
    st, news = {}, [{"time": "04 Dec 10:01", "headline": "RBI hikes repo rate by 50 bps to 6%, more than expected", "category": "RBI-POLICY"}]
    t = lambda m: datetime(2026, 12, 4, 10, m, tzinfo=IST)
    assert EA.step(t(2), news, _qs(0.1, 0.1), st) == [] and st["watch"]["rbi_hike"]["status"] == "watching"
    assert EA.step(t(5), news, _qs(0.2, 0.1), st) == []                          # 0.1% gap: not yet
    sig = EA.step(t(9), news, _qs(0.7, 0.05), st)                                # banks +0.6% vs NBFCs since the headline
    assert len(sig) == 1 and sig[0]["pid"] == "rbi_hike" and "HDFCBANK" in sig[0]["strongest"]
    assert EA.step(t(12), news, _qs(0.9, 0.0), st) == []                         # one signal per event
    ti, bo = EA.text(sig[0])
    assert "RBI rate hike" in ti and "calls on the big banks" in bo


def test_unconfirmed_event_expires_and_foreign_central_banks_are_ignored():
    st = {}
    news = [{"time": "04 Dec 10:01", "headline": "RBI raises repo rate by 25 bps", "category": "RBI-POLICY"},
            {"time": "04 Dec 10:02", "headline": "Reserve Bank of Australia raises rates", "category": None}]
    EA.step(datetime(2026, 12, 4, 10, 2, tzinfo=IST), news, _qs(0, 0), st)
    assert list(st["watch"]) == ["rbi_hike"]
    EA.step(datetime(2026, 12, 4, 10, 30, tzinfo=IST), news, _qs(0, 0.1), st)
    assert st["watch"]["rbi_hike"]["status"] == "not confirmed" and st["signals"] == []
