"""The agent floor (backend/agent_floor.py) and the Charts page's candle feed (backend/option_charts.py), on hand-made data (no network)."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import agent_floor as AF          # noqa: E402
import option_charts as OCH       # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 12, 14, 11, 0, tzinfo=IST)            # a Monday; expiry Tuesday 15 Dec


def st(sym, chg, above, press, book):
    return {"sym": sym, "chg": chg, "above_vwap": above is True, "below_vwap": above is False, "press": press, "book": book}


def test_a_stock_agent_needs_the_day_and_vwap_with_it():
    assert AF.stock_agent(st("A", 0.5, True, 0.3, 0.1), 5)["verdict"] == "BUYERS"
    assert AF.stock_agent(st("A", -0.5, False, -0.3, -0.1), 5)["verdict"] == "SELLERS"
    assert AF.stock_agent(st("A", 0.5, False, 0.3, 0.1), 5)["verdict"] == "MIXED"        # up, but below VWAP
    a = AF.stock_agent(st("A", 0.5, True, 0.05, None), 5)
    assert a["verdict"] == "BUYERS" and a["votes"]["trades"] == 0 and a["votes"]["book"] == 0 and "above VWAP" in a["text"]


def bars(n, vol=100, last_vol=100, up=True):
    out = [[f"{9 + (15 + i) // 60:02d}:{(15 + i) % 60:02d}", 100, 101, 99, 100.5, vol] for i in range(n)]
    for b in out[-5:]:
        b[5], b[4] = last_vol, (100.5 if up else 99.5)
    return out


def test_the_volume_agent_sees_a_surge_and_its_side():
    syms = [f"S{i}" for i in range(10)]
    v = AF.volume_agent({s: bars(60, 100, 300) for s in syms}, syms)
    assert v["verdict"] == "SURGE" and v["ratio"] == 3.0 and v["side"] == 1 and "mostly buying" in v["text"]
    v = AF.volume_agent({s: bars(60, 100, 300, up=False) for s in syms}, syms)
    assert v["side"] == -1
    assert AF.volume_agent({s: bars(60) for s in syms}, syms)["verdict"] == "NORMAL"
    assert AF.volume_agent({s: bars(10) for s in syms}, syms)["verdict"] == "WAITING"


def test_the_news_agent_levels():
    ts = NOW.timestamp()
    pulse = {"signals": [{"ts": ts - 60, "score": 3, "tone": "negative", "headline": "a"}, {"ts": ts - 120, "score": -2, "tone": "negative", "headline": "b"},
                         {"ts": ts - 3600, "score": 4, "headline": "old"}]}
    n = AF.news_agent(NOW, [], pulse, None)
    assert n["level"] == "HIGH" and n["fresh"] == 2 and n["tone"] == -2
    assert AF.news_agent(NOW, [{"title": "RBI policy", "hits_day": "2026-12-14", "status": "today"}], {}, None)["events"] == ["RBI policy"]
    assert AF.news_agent(NOW, [], {}, {"level": "WATCH", "headlines": ["x"]})["level"] == "WATCH"
    assert AF.news_agent(NOW, [], {}, None)["level"] == "QUIET"


def chain(expiry="2026-12-15", iv=13.0):
    return {"expiry": expiry, "atm": 26000.0, "spot": 26000.0, "rows": [{"k": 26000.0, "ce": {"iv": iv, "ask": 100.0}}]}


def test_the_gamma_agent_knows_expiry_and_the_day_before():
    g = AF.gamma_agent(NOW, chain())
    assert g["day_before"] and not g["expiry_day"] and 0.45 < g["delta"] < 0.55 and 20 < g["per_50"] < 40
    g2 = AF.gamma_agent(NOW.replace(day=15, hour=13), chain())
    assert g2["expiry_day"] and g2["per_50"] > g["per_50"] - 5                    # gamma is bigger with an hour or two left
    fri = datetime(2026, 12, 11, 11, 0, tzinfo=IST)                                  # Friday before a Monday expiry
    assert AF.gamma_agent(fri, chain("2026-12-14"))["day_before"]
    assert AF.gamma_agent(NOW, {})["per_50"] is None


def test_the_strategist_keeps_your_rule_and_watches_your_exits():
    stocks = [AF.stock_agent(st(f"S{i}", -0.5, False, -0.3, -0.2), 10) for i in range(10)]
    R = {"side": -1, "verdict": "SELLERS IN CONTROL", "why": "sellers"}
    s = AF.strategist(R, stocks, {"fire": True, "direction": "UP"}, [{"name": "NIFTY 26000 CE", "kind": "CE", "qty": 65}])
    assert s["call"] == "BUY CALLS · the order books disagree" and s["sell_w"] == 1.0
    assert s["exit_watch"][0]["name"] == "NIFTY 26000 CE" and "sellers in control" in s["exit_watch"][0]["text"]
    s = AF.strategist(R, stocks, {"fire": False}, [{"name": "NIFTY 25900 PE", "kind": "PE", "qty": 65}])
    assert s["call"].startswith("NO TRADE") and not s["exit_watch"]


def test_your_options_from_broker_then_the_audit_trail():
    assert AF.your_options({"open": [{"symbol": "NIFTY", "kind": "CE", "strike": 26000, "qty": 65}]}, {})[0]["name"] == "NIFTY 26000 CE"
    au = {"contracts": [{"status": "OPEN", "kind": "PE", "open_qty": 65, "name": "NIFTY 25,750 PE"}, {"status": "CLOSED", "kind": "CE", "open_qty": 0}]}
    assert [o["name"] for o in AF.your_options({}, au)] == ["NIFTY 25,750 PE"]


def test_close_watch_on_the_day_before_expiry():
    R = {"side": 1, "verdict": "BUYERS IN CONTROL", "stocks": [st(f"S{i}", 0.5, True, 0.3, 0.1) for i in range(10)]}
    F = AF.build(NOW, R, [(f"S{i}", 10.0) for i in range(10)], {}, chain(), [], {}, {}, {"fire": True, "direction": "UP"}, {}, {})
    assert F["level"] == {"level": "CLOSE WATCH", "why": ["the day before expiry"]}
    assert [a["id"] for a in F["agents"]] == ["stocks", "book", "volume", "news", "gamma", "strategist"]
    assert F["agents"][-1]["verdict"] == "BUY CALLS"
    F = AF.build(NOW.replace(day=9), R, [(f"S{i}", 10.0) for i in range(10)], {}, chain(), [], {}, {}, {}, {}, {}, vix_chg=6.0)
    assert F["level"]["level"] == "CLOSE WATCH" and F["level"]["why"] == ["VIX +6.0%"]
    F = AF.build(NOW.replace(day=9), R, [(f"S{i}", 10.0) for i in range(10)], {}, chain(), [], {}, {}, {}, {}, {})
    assert F["level"]["level"] == "NORMAL"


# ----------------------------------------------------------------------------------------------------------------- the candle feed
def test_the_feed_takes_finished_minutes_and_backfills():
    F = OCH.Feed()
    ch = {"expiry": "2026-12-15", "atm": 26000.0, "rows": [{"k": 26000.0 + 50 * i, "ce": {"key": f"C{i}"}, "pe": {"key": f"P{i}"}} for i in range(-5, 6)]}
    keys = F.want("2026-12-14", ch, [{"key": "Y1", "label": "NIFTY 25,750 PE", "kind": "PE", "strike": 25750, "expiry": "2026-12-15"},
                                     {"key": "OLD", "label": "x", "expiry": "2026-12-08"}])
    assert OCH.NIFTY_KEY in keys and "Y1" in keys and "OLD" not in keys and len([k for k in keys if k[0] in "CP"]) == 14
    t = int(datetime(2026, 12, 14, 10, 0, tzinfo=IST).timestamp() * 1000)
    q = {"a": {"instrument_token": "C0", "prev_ohlc": {"open": 1, "high": 2, "low": 0.5, "close": 1.5, "volume": 10, "ts": t}},
         "b": {"instrument_token": "C0", "prev_ohlc": {"open": 1, "high": 2, "low": 0.5, "close": 1.6, "volume": 12, "ts": t}},
         "c": {"instrument_token": "C0", "prev_ohlc": {"open": 9, "high": 9, "low": 9, "close": 9, "volume": 1, "ts": t - 86400000}},
         "d": {"instrument_token": "nope", "prev_ohlc": {"open": 1, "high": 1, "low": 1, "close": 1, "ts": t}}}
    assert F.add_quotes(q) == 1 and F.c["C0"][t // 1000][3] == 1.6                 # the same minute updates, yesterday's is ignored
    assert F.to_fill()[:2] == [OCH.NIFTY_KEY, "Y1"]
    past = {"2026-12-10": [["15:28", 5, 5, 5, 5, 1]], "2026-12-11": [["09:15", 4, 4, 4, 4, 1], ["15:40", 9, 9, 9, 9, 1]]}
    F.fill("Y1", past, [["09:15", 3, 3, 3, 3, 2]])
    s = F.series("Y1")
    assert len(s["c"]) == 3 and s["c"][0][1] == 5 and s["c"][-1][1] == 3               # two past sessions for yours; after-hours dropped
    F.fill("C1", past, [])
    assert len(F.series("C1")["c"]) == 1                                              # a strike keeps only the last session
    files = F.files(NOW)
    assert {"cx_index.json", "cx_C0.json", "cx_Y1.json"} <= set(files)
    idx = files["cx_index.json"]["series"]
    assert idx[0]["src"] == "yours" and {x["src"] for x in idx} == {"yours", "chain"}
    assert set(F.files(NOW, only={"Y1"})) == {"cx_index.json", "cx_Y1.json"}
    assert OCH.Feed.file_of(OCH.NIFTY_KEY) == "cx_NIFTY.json" and OCH.Feed.file_of("NSE_FO|52801") == "cx_NSE_FO_52801.json"


def test_the_feed_starts_a_new_day_clean():
    F = OCH.Feed()
    F.want("2026-12-14", {}, [{"key": "Y1", "label": "a", "expiry": "2026-12-15"}])
    F.fill("Y1", {}, [["10:00", 1, 1, 1, 1, 1]])
    F.want("2026-12-15", {}, [])
    assert F.c == {} and "Y1" in F.meta and not F.filled
    F.want("2026-12-16", {}, [])
    assert "Y1" not in F.meta                                                        # expired: dropped


def test_yours_from_the_audit_trail_and_broker():
    au = {"contracts": [{"sid": "52801", "kind": "PE", "name": "NIFTY 25,750 PE · 15 Dec", "strike": 25750.0, "expiry": "2026-12-15", "status": "OPEN"},
                        {"sid": "1", "kind": "CE", "name": "x", "expiry": "2026-12-08", "status": "CLOSED"}]}
    br = {"open": [{"symbol": "NIFTY", "kind": "CE", "security_id": "777", "strike": 26000, "expiry": "2026-12-15"}]}
    ys = OCH.yours_from(au, br)
    assert [y["key"] for y in ys][:2] == ["NSE_FO|52801", "NSE_FO|777"] and ys[0]["status"] == "OPEN"
