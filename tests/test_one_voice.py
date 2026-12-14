"""One voice (CEO, 13 Dec 2026): your breadth-and-flow rule is the only call on the desk.

Every desk that buys NIFTY options takes its side from it (the one trade, the EMA9/VWAP desk, the setup engine), the straddle desk is off,
nothing fires on a closed market, and the other agents are shown as opinions for or against it. Hand-made inputs, no personal data."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import decision as DEC              # noqa: E402
import desks as D                   # noqa: E402
import ema_vwap_live as EV          # noqa: E402
import flow_agent as FA             # noqa: E402
import trade_call as TC             # noqa: E402
from test_desks import chain as up_chain        # noqa: E402
from test_flow_agent import chain, n50          # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
FRI = lambda h, m: datetime(2026, 12, 11, h, m, tzinfo=IST)       # the test files are dated 11 Dec 2026 (a Friday)
CALLS = {"fire": True, "direction": "UP", "state": "live", "missing": []}
PUTS = {"fire": True, "direction": "DOWN", "state": "live", "missing": []}
NONE = {"fire": False, "direction": "NONE", "state": "live", "missing": ["only 55% of NIFTY's weight is rising (needs 60%)"]}


# ---------- the rule as everyone sees it
def test_a_closed_market_never_fires_but_keeps_the_last_read():
    r = FA.session_read(n50(), chain(), FRI(16, 5))                 # after the close, on the day's last data
    assert not r["fire"] and r["state"] == "closed" and r["direction"] == "NONE"
    assert r["last"]["said"] == "calls" and r["last"]["breadth"]["w_up"] > 80 and "nothing is bought on it" in r["why"]
    sun = FA.session_read(n50(), chain(), datetime(2026, 12, 13, 21, 40, tzinfo=IST))
    assert sun["state"] == "closed" and not sun["fire"] and "11 Dec" in sun["why"]
    assert FA.session_read(n50(), chain(), FRI(13, 15))["fire"]      # in market hours on today's data it is the live read
    wait = FA.session_read({**n50(), "day": "2026-12-10"}, chain(), FRI(10, 0))
    assert wait["state"] == "waiting" and not wait["fire"]


def test_a_desk_may_buy_only_the_side_your_rule_says_in_its_hours():
    assert FA.allows(CALLS, 1, FRI(10, 0), "2026-12-15") == (True, "your rule says calls")
    assert not FA.allows(CALLS, -1, FRI(10, 0), "2026-12-15")[0]                 # puts against a calls rule
    assert not FA.allows(NONE, 1, FRI(10, 0), "2026-12-15")[0]                    # the rule is not firing
    assert "buying hours" in FA.allows(CALLS, 1, FRI(9, 30), "2026-12-15")[1]     # the first 30 minutes
    assert "buying hours" in FA.allows(CALLS, 1, FRI(14, 50), "2026-12-15")[1]
    assert "expiry day" in FA.allows(CALLS, 1, FRI(10, 0), "2026-12-11")[1]
    assert not FA.allows(CALLS, 0, FRI(10, 0), None)[0]                           # both sides at once (a straddle)


def test_switching_the_lead_off_hands_the_desks_back(monkeypatch):
    monkeypatch.setattr(FA, "RULE_LEADS", False)
    assert FA.allows(NONE, -1, FRI(9, 20), None)[0]


# ---------- the EMA9/VWAP desk
def _ema_run(rule, up=True):
    """One crossover on the 10:30 candle, with prices from a hand-made chain; the indicators are fixed so only the gate is tested."""
    import pytest
    mp = pytest.MonkeyPatch()
    rows = [("10:27", "10:30", 0, 0, 0, 25150.0, 25140.0, 25130.0)] * 5
    mp.setattr(EV, "three_minute", lambda *a, **k: [])
    mp.setattr(EV, "indicators", lambda *a, **k: rows)
    mp.setattr(EV, "signals", lambda *a, **k: [{"i": 4, "end": "10:30", "up": up, "dn": not up, "take": True, "why": "crossover"}])
    book = D.new_book()
    ctx = {"bars1": [["09:15", 1, 1, 1, 1, 1]], "ema0": 25100.0, "chains": {"2026-12-15": up_chain(25150)}, "expiry": "2026-12-15", "lot": 65, "spot": 25150.0,
           "room": None, "rule": rule, "near_expiry": "2026-12-15", "caution": None, "call": None}
    try:
        view = EV.step(book, FRI(10, 31), ctx, set())
    finally:
        mp.undo()
    return book, view


def test_the_ema_desk_buys_a_call_only_when_your_rule_says_calls():
    book, _ = _ema_run(CALLS, up=True)
    assert [t["legs"][0]["kind"] for t in book["trades"]] == ["CE"]
    book, view = _ema_run(PUTS, up=True)
    assert not book["trades"] and "your rule says puts" in view["skipped"]
    assert book["ema_vwap_state"]["rule_skips"][-1]["dir"] == "up"
    book, view = _ema_run(NONE, up=False)
    assert not book["trades"] and "not saying puts" in view["skipped"]
    book, _ = _ema_run(PUTS, up=False)
    assert [t["legs"][0]["kind"] for t in book["trades"]] == ["PE"]


# ---------- the setup engine
def test_the_setup_engine_drops_a_setup_against_your_rule(monkeypatch):
    import structures as STR
    from test_decision import T, _bars, _chain, _ctx
    monkeypatch.setattr(STR, "REALIZED_TO_IMPLIED", 2.2)
    bars = _bars(330)
    S = bars[-1][4]
    kw = dict(S=S, hi=S, lo=25000, bars=bars, chain=_chain(S), prev=S - 400, call={}, quote=None, capital=400000.0,
              validation={"non-directional": {"positive_backtest_expectancy": False}})
    free = [x for x in DEC.step(T(13, 0), _ctx(**kw), {}) if x["type"] in ("setup", "breakout")]
    assert len(free) == 1 and free[0]["directional_bias"] == "BULLISH"                  # without your rule: a bullish setup
    st = {}
    led = [x for x in DEC.step(T(13, 0), _ctx(**kw, rule=PUTS), st) if x["type"] in ("setup", "breakout")]
    assert not led and "your rule says puts" in st["last_skip"]["why"] and not st["positions"]
    agree = [x for x in DEC.step(T(13, 0), _ctx(**kw, rule=CALLS), {}) if x["type"] in ("setup", "breakout")]
    assert len(agree) == 1 and set(agree[0]) == set(free[0])                            # the payload format is unchanged


# ---------- the straddle desk
def test_the_straddle_desk_trades_every_day_even_while_your_rule_leads():
    """CEO, 14 Dec 2026: one paper straddle every trading day. It buys calls and puts together, so it is not a direction call."""
    now = datetime(2026, 11, 17, 10, 5, tzinfo=IST)
    base = {"spot": 25150.0, "prev": 25000.0, "chains": {"2026-11-19": up_chain(25150), "2026-11-26": up_chain(25150)}, "expiry": "2026-11-19", "lot": 65}
    sd = {"ok": True, "strike": 25100, "expiry": "2026-11-26", "entry": "10:00", "target": None, "stop": 0.3, "why": "matches",
          "rule": {"entry": "10:00", "expiry": "next week", "strike": "x", "filter": "all"}, "train": {"n": 300, "avg_rs": 120, "win_rate": 44},
          "test": {"n": 200, "avg_rs": 80, "win_rate": 42}, "knn": {"k": 40, "avg_rs": 150, "win_rate": 48}}
    book = D.new_book()
    D.fno_step(book, now, {**base, "straddle": sd, "rule_leads": True}, set())
    assert [t["strategy"] for t in book["trades"]] == ["long_straddle"]
    D.fno_step(book, now, {**base, "straddle": sd, "rule_leads": True}, set())
    assert len(book["trades"]) == 1                                                     # one a day


def test_the_paper_desk_has_its_own_money():
    """From 8 to 11 Dec the paper desk was sized from your INDmoney buying power, which your own trades had used: Rs 140 to Rs 15,000 free
    against a Rs 21,000-28,000 straddle, so it skipped every day. It now trades its own paper money."""
    open_ = [{"desk": "FNO", "status": "OPEN", "margin_rs": 21000}, {"desk": "FNO", "status": "WIN", "margin_rs": 99999}, {"desk": "EQUITY", "status": "OPEN", "margin_rs": 5000}]
    assert D.paper_room([]) == D.PAPER_FNO_CAPITAL == 100000
    assert D.paper_room(open_) == 79000 and D.paper_room(open_, 20000) == 0
    now = datetime(2026, 11, 17, 10, 5, tzinfo=IST)
    base = {"spot": 25150.0, "prev": 25000.0, "chains": {"2026-11-19": up_chain(25150), "2026-11-26": up_chain(25150)}, "expiry": "2026-11-19", "lot": 65,
            "room": [D.paper_room([])], "real_bp": 1347.45}
    sd = {"ok": True, "strike": 25100, "expiry": "2026-11-26", "entry": "10:00", "target": None, "stop": 0.3}
    book = D.new_book()
    D.fno_step(book, now, {**base, "straddle": sd}, set())
    t = book["trades"][0]
    assert t["strategy"] == "long_straddle" and t["fits_indmoney"] is False                # it trades on paper, and says your account could not


def test_the_range_and_your_account_notes():
    row = {"be_up": 26150, "be_dn": 25750}
    assert "reaches it up and down" in D.range_note({"ranges": {"session": [25696, 26188]}}, row)[0]
    assert "outside the range" in D.range_note({"ranges": {"session": [25800, 26100]}}, row)[0]
    assert D.range_note(None, row) == [] and D.range_note({"ranges": {"session": [1, 2]}}, {}) == []
    assert D.real_note(26164.5, 21000)[0].endswith("it would fit.") and "would not fit" in D.real_note(1347.45, 21000)[0]
    assert D.real_note(None, 21000) == []


# ---------- the one trade and the dashboard's agents list
def _build(rule, now, macro=None, ema=None):
    return TC.build(now, macro or {"session": "open" if rule.get("state") == "live" else "closed", "day": now.strftime("%Y-%m-%d"),
                                   "nifty": {"last": 25866.0, "prev": 25720.0}},
                    {}, {}, {}, {}, chain(), {}, {}, {}, None, {}, flow=rule, ema=ema)


def test_closed_market_says_closed_everywhere_and_names_no_option():
    r = FA.session_read(n50(), chain(), datetime(2026, 12, 13, 21, 40, tzinfo=IST))
    out = _build(r, datetime(2026, 12, 13, 21, 40, tzinfo=IST))
    g = out["plan"]["gates"][0]
    assert g["ok"] is False and g["now"] == "market closed: it reads again from 09:15" and not g["now"].endswith("· ")
    assert out["plan"]["action"] == "WAIT" and out["plan"]["if_you_trade"] is None and out["flow"]["buy_ok"] is False
    assert TC.alert(None, out) is None


def test_the_rule_alert_waits_for_the_buying_hours():
    early = _build({**FA.read(n50(), chain()), "state": "live"}, FRI(9, 30))
    assert early["flow"]["fire"] and not early["flow"]["buy_ok"] and TC.alert(None, early) is None   # fired at 09:30: no phone call yet
    ok = _build({**FA.read(n50(), chain()), "state": "live"}, FRI(10, 0))
    a = TC.alert(None, ok)
    assert ok["flow"]["buy_ok"] and a and a[0] == "Your rule: BUY CALLS"


def test_the_agents_are_shown_for_or_against_your_rule():
    macro = {"session": "open", "day": "2026-12-11", "nifty": {"last": 25866.0, "prev": 25720.0},
             "call": {"direction": "DOWN", "hit": 56, "tested_days": 300, "measured": "right 56% of 300 days"},
             "caution": {"level": "WATCH", "side": "DOWN", "text": "WATCH: 3 shock headlines. Shocks like this often hit Indian shares."}}
    ema = {"today": {"now": {"side": "EMA9 above VWAP (calls side)"}}}
    out = _build({**FA.read(n50(), chain()), "state": "live"}, FRI(11, 0), macro, ema)
    A = out["agents"]
    by = {o["name"]: o for o in A["opinions"]}
    assert A["side"] == "UP" and by["Live call · all factors"]["agrees"] is False and by["News shock watch"]["agrees"] is False
    assert A["against"] == 2 and A["rule_leads"] and any(d["name"] == "Straddle desk" and d["status"].startswith("on") for d in A["desks"])
    assert next(d for d in A["desks"] if d["name"] == "EMA9/VWAP desk")["lean"] == "UP"
    quiet = _build(FA.session_read(n50(), chain(), datetime(2026, 12, 13, 21, 40, tzinfo=IST)), datetime(2026, 12, 13, 21, 40, tzinfo=IST), macro)
    assert quiet["agents"]["side"] == "NONE" and all(o["agrees"] is None for o in quiet["agents"]["opinions"])
    assert quiet["agents"]["lean"] == "UP"                                               # the last read leaned calls


def test_every_entry_window_is_the_same():
    assert (FA.ENTRY_FROM, FA.ENTRY_TO) == (TC.ENTRY_FROM, TC.ENTRY_TO)
