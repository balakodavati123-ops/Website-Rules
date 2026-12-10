import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import audit_trail as AT    # noqa: E402

NOW = datetime(2026, 12, 11, 1, 30, tzinfo=AT.IST)


def o(i, day, t, name, side, qty, px, sid):
    return {"id": f"DRV-{i}", "day": day, "time": t, "name": name, "side": side, "type": "MARKET", "qty": qty, "filled": qty, "price": f"{px:.2f}",
            "status": "SUCCESS", "segment": "DERIVATIVE", "security_id": sid}


def test_names_in_every_format_parse_to_one_contract():
    assert AT.parse_name("NIFTY 15 DEC 25900 PE", "2026-12-10") == {"expiry": "2026-12-15", "strike": 25900.0, "kind": "PE"}
    assert AT.parse_name("NIFTY 08 Dec ₹26200 Call", "2026-12-08") == {"expiry": "2026-12-08", "strike": 26200.0, "kind": "CE"}
    assert AT.parse_name("NIFTY 6 JAN 26000 CE", "2026-12-30")["expiry"] == "2027-01-06"
    assert AT.parse_name("RELIANCE", "2026-12-10") == {}


def test_fifo_day_pnl_expiry_and_open():
    T = [o(1, "2026-12-07", "10:02:37", "NIFTY 8 DEC 25750 CE", "BUY", 65, 119.65, "A"),
         o(2, "2026-12-07", "10:14:13", "NIFTY 08 Dec ₹25750 Put", "BUY", 65, 115.25, "B"),
         o(3, "2026-12-07", "11:55:01", "NIFTY 8 DEC 25750 CE", "BUY", 65, 105.05, "A"),
         o(4, "2026-12-07", "15:37:20", "NIFTY 8 DEC 25750 CE", "SELL", 130, 172.50, "A"),
         o(5, "2026-12-08", "15:53:09", "NIFTY 8 DEC 26200 CE", "BUY", 65, 30.0, "C"),       # recorded after the close
         o(6, "2026-12-08", "10:50:38", "NIFTY 15 DEC 25950 CE", "BUY", 65, 339.0, "D")]
    out = AT.build(T, {"ok": True, "open": [{"security_id": "D", "expiry": "2026-12-15", "strike": 25950, "kind": "CE", "ltp": 86.35, "qty": 65}]}, {},
                   {"2026-12-08": 25931.2}, NOW)
    d7, d8 = (next(d for d in out["days"] if d["day"] == x) for x in ("2026-12-07", "2026-12-08"))
    sell = d7["orders"][-1]
    assert sell["pnl_rs"] == 7819.5 and sell["against"] == ["65 @ 119.65", "65 @ 105.05"] and "after the 15:30 close" in sell["note"]
    assert d7["closed"] == 1 and d7["won"] == 1 and d7["net_rs"] == round(7819.5 - d7["charges_rs"], 2)
    assert [x["id"] for x in d8["orders"]] == ["DRV-5", "DRV-6"]                          # placement order, not clock order
    st = {s["name"]: s for s in d8["settled"]}
    assert st["NIFTY 25,750 PE · 8 Dec"]["pnl_rs"] == -7491.25 and "worthless" in st["NIFTY 25,750 PE · 8 Dec"]["note"]
    assert st["NIFTY 26,200 CE · 8 Dec"]["pnl_rs"] == -1950.0
    assert out["open"] == [{"name": "NIFTY 25,950 CE · 15 Dec", "sid": "D", "qty": 65, "avg": 339.0, "ltp": 86.35, "open_pnl_rs": -16422.25, "in_broker": True, "expiry": "2026-12-15"}]
    assert out["totals"]["green_days"] == 1 and out["totals"]["red_days"] == 1
    assert {c["sid"]: c["status"] for c in out["contracts"]} == {"A": "CLOSED", "B": "EXPIRED", "C": "EXPIRED", "D": "OPEN"}


def test_in_the_money_settlement_pays_exercise_stt_and_unknown_close_is_flagged():
    T = [o(1, "2026-12-08", "10:00:00", "NIFTY 8 DEC 25800 CE", "BUY", 65, 50.0, "A"), o(2, "2026-12-01", "10:00:00", "NIFTY 2 DEC 25800 PE", "BUY", 65, 40.0, "B")]
    out = AT.build(T, None, None, {"2026-12-08": 25931.2}, NOW)
    s = next(d for d in out["days"] if d["day"] == "2026-12-08")["settled"][0]
    assert s["settle_px"] == 131.2 and s["pnl_rs"] == round((131.2 - 50) * 65, 2) and s["charges_rs"] == round(0.00125 * 131.2 * 65, 2)
    u = next(d for d in out["days"] if d["day"] == "2026-12-02")["settled"][0]
    assert u["pnl_rs"] is None and "not in the database" in u["note"]


def test_a_sale_without_a_recorded_buy_stays_open_short():
    out = AT.build([o(1, "2026-12-10", "10:00:00", "NIFTY 15 DEC 26000 CE", "SELL", 65, 100.0, "A")], None, None, {}, NOW)
    assert out["days"][0]["orders"][0]["pnl_rs"] is None and out["open"][0]["qty"] == -65


def test_charges_match_the_exit_plan_round_trip():
    import exit_plan as XP
    assert abs(AT.order_charges("BUY", 100 * 65) + AT.order_charges("SELL", 120 * 65) - XP.charges(100, 120, 65)) < 0.02
