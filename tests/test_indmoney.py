"""INDmoney (backend/indmoney.py): the authenticator code, the daily token, funds / positions / orders, and the real-trades ledger."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import indmoney as IM   # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def test_totp_matches_rfc_6238():
    secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"                       # base32 of "12345678901234567890"
    assert IM.totp(secret, 59) == "287082" and IM.totp(secret, 1111111109) == "081804"


def test_token_made_once_a_day_after_7_and_backs_off_on_failure():
    calls = []

    def post(url, h, b):
        calls.append((url, h, b))
        return (200, {"status": "success", "data": {"token": f"tok{len(calls)}"}}) if len(calls) != 3 else (400, {"message": "wrong totp"})
    a = IM.Auth({"INDMONEY_CLIENT_ID": "cid", "INDMONEY_MPIN": "1234", "INDMONEY_TOTP_SECRET": "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"}, post)
    d1 = datetime(2026, 11, 30, 9, 0, tzinfo=IST)
    assert a.ensure(d1) == "tok1" and calls[0][1] == {"x-api-key": "cid"} and len(calls[0][2]["totp"]) == 6 and calls[0][2]["mpin"] == "1234"
    assert a.ensure(d1 + timedelta(hours=5)) == "tok1" and len(calls) == 1                  # reused all day
    assert a.ensure(datetime(2026, 12, 1, 6, 50, tzinfo=IST)) == "tok1" and len(calls) == 1   # still valid before 07:00
    assert a.ensure(datetime(2026, 12, 1, 7, 1, tzinfo=IST)) == "tok2" and len(calls) == 2    # a new day
    a.expired()
    assert a.ensure(datetime(2026, 12, 1, 7, 5, tzinfo=IST)) == "tok2" and "could not generate" in a.status    # failure: keep the old one, back off
    assert a.ensure(datetime(2026, 12, 1, 7, 6, tzinfo=IST)) == "tok2" and len(calls) == 3                     # no retry inside the back-off
    assert IM.Auth({"INDSTOCKS_TOKEN": "pasted"}).ensure(d1) == "pasted"
    assert IM.Auth({}).ensure(d1) is None


class Client:
    def funds(self):
        return {"ok": True, "data": {"sod_balance": 50000, "withdrawal_balance": 30000, "realized_pnl": -500.0, "unrealized_pnl": 1200.0,
                                     "detailed_avl_balance": {"option_buy": 45000.0, "option_sell": 30000.0}}}

    def call(self, m, path):
        return {"ok": True, "data": [{"symbol": "NIFTY", "segment": "DERIVATIVE", "product": "MARGIN", "drv_option_type": "CE", "drv_strike_price": 25700,
                                      "drv_expiry_date": "12/01/2026 15:30", "net_qty": 130, "avg_price": 120.0, "realized_profit": 0, "security_id": "1"},
                                     {"symbol": "NIFTY", "segment": "DERIVATIVE", "drv_option_type": "PE", "drv_strike_price": 25500, "drv_expiry_date": "12/01/2026 15:30",
                                      "net_qty": 0, "avg_price": 90.0, "realized_profit": -650.0}]}

    def order_book(self):
        return {"ok": True, "data": [{"id": "DRV-1", "created_at": "2026-11-30T10:05:00+05:30", "name": "NIFTY 01 DEC 25700 CE", "txn_type": "BUY", "order_type": "MARKET",
                                      "requested_qty": 130, "traded_qty": 130, "traded_price": "120", "status": "SUCCESS", "segment": "DERIVATIVE"},
                                     {"id": "DRV-2", "created_at": "2026-11-30T11:00:00+05:30", "name": "NIFTY 01 DEC 25800 CE", "txn_type": "BUY", "requested_qty": 65,
                                      "traded_qty": 0, "status": "CANCELLED"}]}


def test_snapshot_and_ledger():
    s = IM.snapshot(Client(), datetime(2026, 11, 30, 11, 0, tzinfo=IST), lambda r: 135.0 if r["kind"] == "CE" else None)
    assert s["ok"] and s["buying_power"] == 45000.0 and s["pnl_today"] == 700.0
    assert len(s["open"]) == 1 and s["open"][0]["expiry"] == "2026-12-01" and s["open"][0]["pnl"] == 1950.0          # (135 - 120) x 130
    assert [p["realized"] for p in s["positions"] if not p["qty"]] == [-650.0]
    led = IM.ledger_add([], s, "2026-11-30")
    assert [x["id"] for x in led] == ["DRV-1"] and IM.ledger_add(led, s, "2026-11-30") == led                        # filled orders only, once
