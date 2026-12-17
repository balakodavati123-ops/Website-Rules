"""The daily loss STOP (backend/loss_guard.py). Made-up numbers only."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import loss_guard as LG  # noqa: E402
import notify as N       # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def at(day, hm):
    return datetime.fromisoformat(f"{day}T{hm}:00").replace(tzinfo=IST)


def bk(real, unreal, orders=(), open_=(("NIFTY 2030-01-07 20000 CE", 75),)):
    return {"ok": True, "funds": {"realized_pnl": real, "unrealized_pnl": unreal, "fno_charges": 0},
            "open": [{"name": n, "qty": q} for n, q in open_], "orders": list(orders)}


def yesterday(unreal):
    """A state carrying yesterday's last market read."""
    st, _ = LG.step({}, at("2030-01-01", "15:29"), bk(0, unreal))
    return st


def test_today_counts_only_todays_move_on_carried_positions():
    st = yesterday(-2000)
    st, ps = LG.step(st, at("2030-01-02", "09:30"), bk(0, -3000))
    assert st["pnl"] == -1000 and st["moved"] == -1000 and ps == []


def test_a_carried_position_sold_today_counts_only_since_yesterdays_close():
    st = yesterday(-1000)
    st, _ = LG.step(st, at("2030-01-02", "10:00"), bk(-1000, 0))   # sold at yesterday's closing price
    assert st["pnl"] == 0


def test_charges_count_against_the_limit():
    st = yesterday(0)
    st, _ = LG.step(st, at("2030-01-02", "10:00"), bk(-100, 0), charges_today=40)
    assert st["pnl"] == -140 and st["charges"] == 40


def test_one_warning_at_70_percent():
    st = yesterday(0)
    st, ps = LG.step(st, at("2030-01-02", "10:00"), bk(0, -3600))
    assert len(ps) == 1 and ps[0][0].startswith("Loss today ₹3,600 of your ₹5,000 limit") and st["warned"] == "10:00"
    st, ps = LG.step(st, at("2030-01-02", "10:01"), bk(0, -3700))
    assert ps == []


def test_stop_needs_two_reads_in_a_row_and_fires_once():
    st = yesterday(0)
    st, ps = LG.step(st, at("2030-01-02", "11:00"), bk(0, -6000))
    assert not st.get("stopped") and not any(p[0].startswith("STOP") for p in ps)
    st, ps = LG.step(st, at("2030-01-02", "11:01"), bk(0, -2000))    # the bad read is gone: no STOP
    assert not st.get("stopped")
    st, _ = LG.step(st, at("2030-01-02", "11:02"), bk(0, -5100))
    st, ps = LG.step(st, at("2030-01-02", "11:03"), bk(0, -5200))
    assert st["stopped"] == "11:03" and len(ps) == 1
    t, b, pr, _ = ps[0]
    assert t.startswith("STOP: down ₹5,200 today") and "Sell everything" in b and "no new trades" in b and pr == 5
    st, ps = LG.step(st, at("2030-01-02", "11:04"), bk(0, -5400))
    assert ps == [] and LG.stopped(st, "2030-01-02")


def test_no_stop_or_warning_outside_market_hours():
    st = yesterday(0)
    st, ps = LG.step(st, at("2030-01-02", "08:50"), bk(0, -9000))
    st, ps2 = LG.step(st, at("2030-01-02", "08:51"), bk(0, -9000))
    assert not st.get("stopped") and not st.get("warned") and ps == ps2 == []


def test_a_buy_filled_after_the_stop_gets_its_own_alert_once():
    st = yesterday(0)
    before = {"id": "a1", "time": "10:15:00", "side": "BUY", "status": "SUCCESS", "filled": 75, "price": 100, "name": "X"}
    st, _ = LG.step(st, at("2030-01-02", "11:00"), bk(0, -5100, [before]))
    st, _ = LG.step(st, at("2030-01-02", "11:01"), bk(0, -5100, [before]))
    after = {"id": "a2", "time": "11:20:05", "side": "BUY", "status": "SUCCESS", "filled": 75, "price": 90, "name": "NIFTY 20000 PE"}
    sell = {"id": "a3", "time": "11:21:00", "side": "SELL", "status": "SUCCESS", "filled": 75, "price": 80, "name": "NIFTY 20000 CE"}
    st, ps = LG.step(st, at("2030-01-02", "11:22"), bk(0, -5300, [before, after, sell]))
    assert [p[0] for p in ps] == ["STOP is on: a new BUY filled (NIFTY 20000 PE)"]
    st, ps = LG.step(st, at("2030-01-02", "11:23"), bk(0, -5300, [before, after, sell]))
    assert ps == []


def test_the_stop_resets_the_next_day():
    st = yesterday(0)
    st, _ = LG.step(st, at("2030-01-02", "11:00"), bk(0, -5100))
    st, _ = LG.step(st, at("2030-01-02", "11:01"), bk(0, -5100))
    assert LG.stopped(st, "2030-01-02")
    st, _ = LG.step(st, at("2030-01-02", "15:29"), bk(0, -5100))
    st, ps = LG.step(st, at("2030-01-03", "09:20"), bk(0, -5200))
    assert not LG.stopped(st, "2030-01-03") and st["pnl"] == -100 and ps == []


def test_no_broker_read_changes_nothing():
    st = yesterday(0)
    st2, ps = LG.step(st, at("2030-01-02", "10:00"), {"ok": False, "reason": "token expired"})
    assert ps == [] and "token expired" in st2["note"]


def test_buy_alerts_are_told_apart_from_exits():
    buys = ["BUY CALL · NIFTY 20000 CE @ ₹120.00 (quantum)", "NIFTY BREAKS ▲ BUY 20000 CE @ ₹99.00", "Your rule: BUY CALLS",
            "Desk TV: Buy now", "Desk TV: Switch to the better side", "BUY NIFTY 20000 PE @ ~80.00"]
    others = ["SELL NIFTY 20000 CE @ ~100.00 NOW", "HOLD NIFTY 20000 PE", "STOP: down ₹5,100 today, your ₹5,000 limit",
              "STOP is on: a new BUY filled (X)", "Price alert: NIFTY 20,000", "Exit plan: SELL 20000 CE", "Loss today ₹3,600 of your ₹5,000 limit"]
    assert all(LG.is_buy(t) for t in buys)
    assert not any(LG.is_buy(t) for t in others)


def test_the_phone_gate_keeps_held_alerts_off_the_network(monkeypatch):
    sent = []
    monkeypatch.setenv("NTFY_TOPIC", "test-topic")
    monkeypatch.setattr(N.urllib.request, "urlopen", lambda *a, **k: sent.append(a) or type("R", (), {"read": lambda self: b""})())
    monkeypatch.setattr(N, "HOLD", lambda title: LG.is_buy(title))
    assert N.push("Your rule: BUY CALLS", "x") is False
    assert N.push("SELL NIFTY 20000 CE", "x") is True
    assert len(sent) == 1


def test_the_saved_state_has_no_balances():
    st = yesterday(0)
    b = bk(-200, -300)
    b["buying_power"], b["funds"]["sod_balance"] = 123456, 654321
    st, _ = LG.step(st, at("2030-01-02", "10:00"), b)
    assert st["pnl"] == -500 and "123456" not in str(st) and "654321" not in str(st) and not ({"funds", "buying_power"} & set(st))


def test_an_evening_read_is_tomorrows_starting_point():
    st, _ = LG.step({}, at("2030-01-01", "18:00"), bk(0, -700))
    st, _ = LG.step(st, at("2030-01-02", "09:20"), bk(0, -900))
    assert st["base"] == -700 and st["pnl"] == -200
