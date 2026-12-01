import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import notify as N  # noqa: E402

T = {"desk": "FNO", "underlying": "NIFTY", "lot": 65, "qty": 2, "expiry": "2026-12-08", "stop_u": 30.0, "book_name": "EMA9/VWAP", "reason": "cross",
     "legs": [{"side": "B", "strike": 25800.0, "kind": "PE", "entry": 120.0, "last": 132.0}], "pnl_rs": 1450.0, "why": "target", "opened": "10:18:06", "closed": "10:41:00"}


def test_buy_alert_reads_like_an_order():
    ti, bo = N.option_buy(T)
    assert ti == "BUY NIFTY 25,800 PE @ 120"
    assert "2 lots of 65" in bo and "Rs 15,600" in bo and "Stop 90" in bo and "2026-12-08" in bo


def test_sell_alert_has_move_and_result():
    ti, bo = N.option_sell(T)
    assert ti == "SELL NIFTY 25,800 PE @ 132 (+10.0%)"
    assert "Profit Rs +1,450" in bo and "10:18 to 10:41" in bo


def test_alerts_off_without_topic(monkeypatch):
    monkeypatch.delenv("NTFY_TOPIC", raising=False)
    assert N.enabled() is False and N.push("t", "b") is False
