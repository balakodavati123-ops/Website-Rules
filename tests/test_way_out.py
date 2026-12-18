"""The way out (backend/way_out.py): positions held at a loss, followed to their exit. Made-up positions and prices."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import way_out as WO  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
EXP = "2026-03-10"                                     # a Tuesday expiry; the final call is Monday 9 March


def t(d, hm, s=0):
    h, m = map(int, hm.split(":"))
    return datetime(2026, 3, d, h, m, s, tzinfo=IST)


def legs_at(now, spot, avg=(150.0, 120.0), qty=100, iv=0.12):
    out = []
    for k, a in zip((22600.0, 22550.0), avg):
        T = WO.vmin(now, datetime(2026, 3, 10, 15, 30, tzinfo=IST)) / WO.YEAR_MIN
        px = float(WO.price("PE", spot, k, T, iv))
        out.append({"key": f"NIFTY|{EXP}|{k:.0f}|PE", "name": f"{k:.0f} PE", "qty": qty, "avg": a, "bid": round(px, 2), "ask": round(px + 0.1, 2),
                    "ltp": round(px, 2)})
    return out


def run(st, now, spot, **kw):
    return WO.step(st, now, legs_at(now, spot, **kw), spot)


def test_trading_clock_counts_sessions_and_one_gap_a_night():
    assert WO.vmin(t(6, "15:00"), t(9, "09:30")) == 30 + WO.GAP_MIN + 15          # Friday to Monday: the weekend is one gap
    assert WO.vmin(t(9, "09:15"), t(9, "15:30")) == 375
    assert WO.vmin(t(9, "10:00"), t(9, "09:00")) == 0


def test_implied_volatility_round_trip():
    T = 600 / WO.YEAR_MIN
    px = float(WO.price("PE", 22700, 22600, T, 0.13))
    assert abs(WO.implied("PE", px, 22700, 22600, T) - 0.13) < 1e-3
    assert WO.implied("PE", 0.01, 22700, 22600, T) is None


def test_the_watch_starts_only_deep_under_cost():
    now = t(6, "10:00")
    st, p = run({}, now, 22700, avg=(60.0, 45.0))           # bought near today's prices: not deep
    assert not st["on"] and p == []
    st, p = run(st, now + timedelta(seconds=15), 22700)     # same legs, bought far higher: a new watch, on
    assert st["on"] and st["pnl"] <= -WO.DEEP_RS
    assert p and p[0][0].startswith("TODAY'S EXIT LEVELS")


def test_levels_are_below_spot_for_puts_and_price_the_target():
    now = t(6, "10:00")
    st, _ = run({}, now, 22750)
    lv = st["levels"]["rows"]
    assert lv[0]["at"] == "now" and lv[-1]["at"] == "Mon 15:15"
    no_loss_now = lv[0]["nifty"][-1]
    assert no_loss_now < 22750
    legs = WO._legs(legs_at(now, 22750), 22750, now, set())
    v = float(WO._value(legs, no_loss_now, now, set()))
    assert abs(v - (st["cost"] + st["charges"])) < 50
    assert lv[-1]["nifty"][-1] < no_loss_now                       # time decay: Monday needs NIFTY lower
    o = st["odds"]
    assert 0 <= o["touch"][-1] <= o["touch"][0] <= 100                # no loss is the hardest step


def test_ladder_fires_once_per_step_and_rearms():
    now, st = t(6, "10:00"), {}
    st, _ = run(st, now, 22800)                                       # deep: about -17k
    worst = st["pnl"]
    assert worst < -15000
    spot, got = 22800.0, []
    for i in range(1, 80):                                            # NIFTY falls: the loss shrinks
        spot -= 5
        st, p = run(st, now + timedelta(seconds=15 * i), spot)
        got += [x[0] for x in p if x[0].startswith("SELL NOW: loss")]
        if st["pnl"] > -9000:
            break
    assert len(got) == 2                                              # -15k and -10k, once each
    st, p = run(st, now + timedelta(minutes=30), spot)
    assert not [x for x in p if x[0].startswith("SELL NOW: loss")]   # no repeat at the same level


def test_bounce_fading_is_called():
    now, st = t(6, "10:00"), {}
    spot = 22800.0
    st, _ = run(st, now, spot)
    lo = st["pnl"]
    for i in range(1, 60):                                            # bounce of more than 4k
        spot -= 4
        st, _ = run(st, now + timedelta(seconds=15 * i), spot)
        if st["pnl"] - lo > 6000:
            break
    hi, sent = st["pnl"], []
    for j in range(1, 60):                                            # and give it back
        spot += 4
        st, p = run(st, now + timedelta(seconds=15 * (i + j)), spot)
        sent += [x for x in p if "bounce fading" in x[0]]
        if sent:
            break
    assert len(sent) == 1
    assert hi - st["pnl"] >= WO.FADE_GIVE * (hi - lo) - 1


def test_close_plan_then_final_and_last_call():
    st, p = run({}, t(6, "15:20"), 22800)
    assert any(x[0].startswith("CLOSE PLAN") for x in p)            # Friday: the plan for Monday
    st, p = run(st, t(9, "14:30"), 22800)
    titles = [x[0] for x in p]
    assert any(x.startswith("FINAL CALL") for x in titles)
    assert not any(x.startswith("CLOSE PLAN") for x in titles)        # no carry plan on the final day
    st, p = run(st, t(9, "15:10"), 22800)
    assert [x[0] for x in p if x[0].startswith("LAST CALL")]
    st, p = run(st, t(9, "15:12"), 22800)
    assert not [x for x in p if x[0].startswith(("LAST CALL", "FINAL CALL"))]


def test_selling_ends_the_watch():
    st, _ = run({}, t(6, "10:00"), 22800)
    assert st["on"]
    st, p = WO.step(st, t(6, "10:01"), [], None)
    assert not st["on"] and p == []


def test_titles_are_ascii_for_the_phone():
    st, p = run({}, t(6, "15:20"), 22800)
    for title, *_ in p:
        assert title.isascii()
