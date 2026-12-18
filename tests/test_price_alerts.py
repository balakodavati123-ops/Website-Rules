"""Your price alerts (backend/price_alerts.py): NIFTY and option levels, new day highs and lows, and the CEO ALERT command."""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
import ceo_inbox as CI          # noqa: E402
import price_alerts as PA       # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
D = "2026-12-10"


def at(hm, day=D):
    return datetime.fromisoformat(f"{day}T{hm}:00").replace(tzinfo=IST)


def nq(last, high=None, low=None, prev=26000.0):
    return {"NIFTY": {"last": last, "prev": prev, "high": high or last, "low": low or last}}


def resolver(ltp=120.0):
    def r(strike, kind, expiry=None):
        if strike == 99999:
            return None
        return {"key": f"NSE_FO|{int(strike)}{kind}", "expiry": expiry or "2026-12-15", "ltp": ltp}
    return r


def test_parse_commands():
    assert PA.parse("NIFTY ABOVE 26,200 breakout watch") == {"do": "level", "what": "NIFTY", "op": "above", "level": 26200.0, "repeat": False, "note": "breakout watch"}
    assert PA.parse("nifty below 25800 repeat")["repeat"] is True
    assert PA.parse("NIFTY CROSS 26000")["op"] == "cross"
    o = PA.parse("26000 CE ABOVE 150 2026-12-22")
    assert (o["what"], o["strike"], o["kind"], o["op"], o["level"], o["expiry"]) == ("OPTION", 26000.0, "CE", "above", 150.0, "2026-12-22")
    assert PA.parse("26000PE BELOW 40")["kind"] == "PE"
    assert PA.parse("WATCH 26000 PE") == {"do": "watch", "strike": 26000.0, "kind": "PE", "expiry": None}
    assert PA.parse("CANCEL L3") == {"do": "cancel", "id": "L3"}
    assert PA.parse("DAYHL OPTIONS OFF") == {"do": "dayhl", "what": "options", "on": False}
    assert PA.parse("LIST") == {"do": "list"}
    assert "err" in PA.parse("NIFTY SIDEWAYS 26000") and "err" in PA.parse("hello")


def test_inbox_routes_alert_titles():
    assert CI.parse("CEO ALERT NIFTY ABOVE 26200") == {"kind": "alert", "arg": "NIFTY ABOVE 26200"}
    assert CI.parse("CEO ALERT LIST") == {"kind": "alert", "arg": "LIST"}


def test_above_fires_once_and_is_done():
    st = PA.new_state()
    txt = PA.apply(st, PA.parse("NIFTY ABOVE 26200"), at("10:00"), 26100)
    assert txt.startswith("Set L1") and "once" in txt
    assert PA.step(st, at("10:01"), nq(26150), {}) == []
    out = PA.step(st, at("10:02"), nq(26205), {})
    lv = [o for o in out if "level" in o[0]]
    assert len(lv) == 1 and lv[0][0] == "NIFTY 26,205 - above your 26,200 level" and lv[0][2] == 5 and "nothing was ordered" in lv[0][1]
    assert st["levels"][0]["status"] == "fired"
    assert not [o for o in PA.step(st, at("10:30"), nq(26300), {}) if "level" in o[0]]


def test_level_already_through_arms_after_coming_back():
    st = PA.new_state()
    txt = PA.apply(st, PA.parse("NIFTY ABOVE 26200"), at("10:00"), 26250)
    assert "already above" in txt and st["levels"][0]["armed"] is False
    assert not [o for o in PA.step(st, at("10:01"), nq(26260), {}) if "level" in o[0]]
    PA.step(st, at("10:05"), nq(26190), {})                       # back below: armed
    assert [o for o in PA.step(st, at("10:06"), nq(26201), {}) if "level" in o[0]]


def test_gap_open_through_level_fires_at_first_price():
    st = PA.new_state()
    PA.apply(st, PA.parse("NIFTY BELOW 25900"), at("20:00", "2026-12-09"), 26000)   # set in the evening
    out = PA.step(st, at("09:15"), nq(25850, prev=26000), {})
    assert [o for o in out if "below your 25,900" in o[0]]


def test_repeat_needs_buffer_and_ten_minutes():
    st = PA.new_state()
    PA.apply(st, PA.parse("NIFTY ABOVE 26200 REPEAT"), at("10:00"), 26100)
    lvl = lambda o: [x for x in o if "level" in x[0]]
    assert lvl(PA.step(st, at("10:01"), nq(26210), {}))
    assert not lvl(PA.step(st, at("10:02"), nq(26190), {}))       # back below, but not by the 0.1% buffer (26.2 points)
    assert not lvl(PA.step(st, at("10:03"), nq(26205), {}))
    assert not lvl(PA.step(st, at("10:05"), nq(26150), {}))       # re-armed, but within 10 minutes of the last alert
    assert not lvl(PA.step(st, at("10:08"), nq(26210), {}))
    PA.step(st, at("10:12"), nq(26150), {})
    assert lvl(PA.step(st, at("10:13"), nq(26215), {}))
    assert st["levels"][0]["status"] == "active" and st["levels"][0]["fired_n"] == 2


def test_cross_either_way():
    st = PA.new_state()
    PA.apply(st, PA.parse("NIFTY CROSS 26000"), at("10:00"), 26050)
    out = PA.step(st, at("10:01"), nq(25990), {})
    assert [o for o in out if "down through your 26,000" in o[0]]
    assert st["levels"][0]["status"] == "fired"


def test_far_level_is_refused():
    st = PA.new_state()
    assert "far from NIFTY" in PA.apply(st, PA.parse("NIFTY ABOVE 2620"), at("10:00"), 26100)
    assert st["levels"] == []


def test_option_level_and_watch_and_cancel():
    st = PA.new_state()
    txt = PA.apply(st, PA.parse("26000 CE ABOVE 150"), at("10:00"), 26100, resolver(120))
    assert "Set L1" in txt and "NIFTY 26000 CE 15 Dec" in txt and st["levels"][0]["key"] == "NSE_FO|26000CE"
    q = {**nq(26150), "NSE_FO|26000CE": {"last": 151.5, "prev": 100.0, "high": 152.0, "low": 90.0}}
    out = PA.step(st, at("10:05"), q, {})
    assert [o for o in out if o[0] == "NIFTY 26000 CE 15 Dec 151.5 - above your 150 level"]
    assert "Could not find" in PA.apply(st, PA.parse("WATCH 99999 PE"), at("10:06"), 26100, resolver())
    assert "Watching NIFTY 26000 PE 15 Dec (W2)" in PA.apply(st, PA.parse("WATCH 26000 PE"), at("10:06"), 26100, resolver())
    assert "Already watching" in PA.apply(st, PA.parse("WATCH 26000 PE"), at("10:07"), 26100, resolver())
    assert "Stopped watching" in PA.apply(st, PA.parse("CANCEL W2"), at("10:08"))
    assert st["watch"] == []
    assert "No active alert" in PA.apply(st, PA.parse("CANCEL L9"), at("10:08"))


def test_nifty_day_high_rules():
    st = PA.new_state()
    hl = lambda o: [x for x in o if "new day" in x[0]]
    assert not hl(PA.step(st, at("09:16"), nq(26050, 26080, 26010), {}))
    assert not hl(PA.step(st, at("09:29"), nq(26100, 26120, 26010), {}))     # opening range: nothing before 09:30
    assert not hl(PA.step(st, at("09:30"), nq(26100, 26120, 26010), {}))     # the reference is set: high 26,120
    assert not hl(PA.step(st, at("09:40"), nq(26123, 26123, 26010), {}))     # 3 points above: not a break yet
    o = hl(PA.step(st, at("09:45"), nq(26126, 26126, 26010), {}))
    assert len(o) == 1 and o[0][0] == "NIFTY new day high 26,126" and "Previous high 26,120" in o[0][1] and "1 of 5" in o[0][1]
    assert not hl(PA.step(st, at("09:50"), nq(26150, 26150, 26010), {}))     # within 10 minutes
    assert not hl(PA.step(st, at("09:56"), nq(26140, 26150, 26010), {}))     # 10 minutes on, but not 0.1% (26 points) higher
    o = hl(PA.step(st, at("09:57"), nq(26160, 26170, 26010), {}))            # the exchange high (26,170) counts, not the last price
    assert len(o) == 1 and "new day high 26,170" in o[0][0]
    o = hl(PA.step(st, at("10:30"), nq(25995, 26170, 25995), {}))
    assert len(o) == 1 and o[0][0] == "NIFTY new day low 25,995" and o[0][3] == "chart_with_downwards_trend"
    assert not hl(PA.step(st, at("15:26"), nq(25900, 26170, 25900), {}))     # nothing after 15:25


def test_day_high_cap_and_switch_off():
    st = PA.new_state()
    PA.step(st, at("09:30"), nq(26000, 26000, 25950), {})
    hi, n = 26000.0, 0
    for i in range(8):
        hi += 40
        n += len([x for x in PA.step(st, at(f"{10 + i}:00"), nq(hi, hi, 25950), {}) if "new day high" in x[0]])
    assert n == 5
    st2 = PA.new_state()
    PA.apply(st2, PA.parse("DAYHL NIFTY OFF"), at("09:00"))
    PA.step(st2, at("09:30"), nq(26000, 26000, 25950), {})
    assert not PA.step(st2, at("10:00"), nq(26100, 26100, 25950), {})


def test_restart_mid_day_sends_no_stale_alert():
    st = PA.new_state()
    assert not PA.step(st, at("11:00"), nq(26200, 26250, 25900), {})       # first look at 11:00: the day's range so far is the reference
    assert not PA.step(st, at("11:01"), nq(26240, 26250, 25900), {})
    assert PA.step(st, at("11:02"), nq(26256, 26256, 25900), {})


def test_option_day_high_for_position_and_atm_switch():
    st = PA.new_state()
    names = {"NSE_FO|52816": {"name": "NIFTY 25950 CE 15 Dec", "src": "position"}, "NSE_FO|1": {"name": "NIFTY 26000 PE 15 Dec", "src": "atm"}}
    q = lambda c, pe: {**nq(26100), "NSE_FO|52816": {"last": c, "prev": 100.0, "high": c, "low": 90.0}, "NSE_FO|1": {"last": pe, "prev": 80.0, "high": pe, "low": 60.0}}
    PA.step(st, at("09:30"), q(150.0, 70.0), names)
    o = [x for x in PA.step(st, at("09:40"), q(152.0, 75.0), names) if "new day" in x[0]]
    assert len(o) == 1 and o[0][0] == "NIFTY 25950 CE 15 Dec new day high 152" and "Your INDmoney position" in o[0][1] and o[0][2] == 4
    assert not [x for x in PA.step(st, at("09:55"), q(160.0, 90.0), names) if "new day" in x[0]]       # 160 is under the 8% step (164.2)
    assert [x for x in PA.step(st, at("09:56"), q(165.0, 90.0), names) if "25950 CE" in x[0]]
    PA.apply(st, PA.parse("DAYHL ATM ON"), at("10:00"))
    PA.step(st, at("10:01"), q(165.0, 90.0), names)
    assert [x for x in PA.step(st, at("10:02"), q(165.0, 92.0), names) if "26000 PE" in x[0]]


def test_new_day_clears_fired_and_expired():
    st = PA.new_state()
    PA.apply(st, PA.parse("NIFTY ABOVE 26200"), at("10:00"), 26100)
    PA.apply(st, PA.parse("26000 CE ABOVE 150"), at("10:00"), 26100, resolver(120))
    PA.apply(st, PA.parse("NIFTY BELOW 25000"), at("10:00"), 26100)
    PA.step(st, at("10:05"), nq(26210), {})
    PA.step(st, at("09:20", "2026-12-16"), nq(26100), {})                    # the 15 Dec option has expired
    assert [a["id"] for a in st["levels"]] == ["L3"] and st["log"] == [] and st["track"].get("NIFTY")
    assert "L3: NIFTY at or below 25,000, once" in PA.list_text(st)


def test_position_day_high_carries_the_desks_one_instruction():
    st = PA.new_state()
    names = {"NSE_FO|7": {"name": "NIFTY 25000 PE 10 Nov", "src": "position", "desk": "SELL", "desk_why": "the plan's stop Rs 60 has traded"}}
    q = lambda c: {**nq(26100), "NSE_FO|7": {"last": c, "prev": 100.0, "high": c, "low": 90.0}}
    PA.step(st, at("09:30"), q(150.0), names)
    o = [x for x in PA.step(st, at("09:40"), q(152.0), names) if "new day" in x[0]]
    assert o[0][0] == "NIFTY 25000 PE 10 Nov new day high 152 | desk: SELL"
    assert "Desk for this position: SELL (the plan's stop Rs 60 has traded)." in o[0][1]
