"""The daily analyst (backend/market_why.py): pre-open signs and leans with their measured records, jolt alerts, the day's legs,
the why-it-moved review, the morning scorecard and the live ledger."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import market_why as MW        # noqa: E402

MODEL = MW.load_model()


def _closes():
    """Yahoo-style daily closes: last night the S&P fell 1.0%, Nasdaq 1.5%, US VIX rose 8%; the rest flat."""
    days = ["2026-12-03", "2026-12-04", "2026-12-07"]
    flat = {d: 100.0 for d in days}
    return {"^GSPC": {**flat, "2026-12-07": 99.0}, "^IXIC": {**flat, "2026-12-07": 98.5}, "^VIX": {**flat, "2026-12-07": 108.0},
            "BZ=F": flat, "INR=X": flat, "DX-Y.NYB": flat, "^TNX": flat, "GC=F": flat, "^INDIAVIX": {**flat, "2026-12-07": 100.5}}


def _nifty_daily(up=True):
    rows, px, d = [], 25000.0, datetime(2026, 10, 1)
    while len(rows) < 40:
        if d.weekday() < 5:
            px *= 1.003 if up else 0.997
            rows.append([d.strftime("%Y-%m-%d"), px * 0.999, px * 1.002, px * 0.996, px])
        d += timedelta(days=1)
    return [r for r in rows if r[0] < "2026-12-08"]


def test_model_has_the_findings_the_analyst_quotes():
    s = MODEL["signals"]
    assert s["spx"]["gap"]["verdict"] == "edge" and s["spx"]["gap"]["right_pct"] > 65
    assert s["spx"]["session"]["verdict"] != "edge"                      # after the open the overnight news is priced in
    assert MODEL["size"]["warnings"]["india_vix_high"]["big_day_pct"] > MODEL["size"]["base_big_day_pct"]
    assert set(MODEL["walk_forward_vote"]) == {"day", "session", "gap"}


def test_brief_reads_last_night_and_gives_records():
    now = datetime(2026, 12, 8, 8, 50)
    br = MW.brief(now, _closes(), _nifty_daily(), [-90000, -88000], 15.0, MODEL, [], None, "2026-12-08")
    by = {s["key"]: s for s in br["signs"]}
    assert by["spx"]["points"] == "DOWN" and by["ndx"]["points"] == "DOWN" and by["usvix"]["points"] == "DOWN"
    assert by["spx"]["record"]["gap"]["right_pct"] == MODEL["signals"]["spx"]["gap"]["right_pct"]
    assert by["fii_chg"]["points"] == "-"                                   # +2,000 contracts is under the 5,000 threshold
    assert by["mom2"]["points"] == "UP"                                     # NIFTY has been rising
    assert br["size"]["sigma_pts"] and abs(br["size"]["sigma_pct"] - 15 / 252 ** 0.5) < 0.01
    assert any(w["key"] == "us_big_night" for w in br["size"]["warnings"])
    assert br["to_expiry"]["sessions"] == 1
    assert any("After the open" in ln for ln in br["lines"])
    assert br["lean_session"]["direction"] in ("UP", "DOWN", "NONE")


def test_lean_counts_only_signs_chosen_on_2022_24():
    sg = [{"key": "spx", "dir": -1}, {"key": "ndx", "dir": -1}, {"key": "invix", "dir": 1}]
    m = {"walk_forward_vote": {"gap": {"chosen_on_2022_24": {"spx": "as read", "ndx": "as read"}, "test_right_pct": 63.0, "test_days_with_a_vote": 441,
                                       "test_two_plus_right_pct": 63.9, "test_days_two_plus_votes": 366, "ci95": [58.4, 67.4], "test_base_up_pct": 53.6}}}
    lg = MW.lean(sg, m, "gap")
    assert lg["direction"] == "DOWN" and lg["vote"] == -2 and lg["tested_right_pct"] == 63.9 and lg["edge"]
    assert lg["for"] == 2 and lg["against"] == 0 and "invix" not in lg["voters"]
    m["walk_forward_vote"]["gap"]["chosen_on_2022_24"]["spx"] = "reversed"
    assert MW.lean(sg, m, "gap")["direction"] == "NONE"                   # +1 - 1 = 0


def test_jolt_fires_once_per_direction_per_half_hour():
    st, t0 = {}, datetime(2026, 12, 8, 10, 0)
    news = [{"hm": "10:05", "headline": "RBI hikes repo rate by 50 bps; banks rally", "source": "x", "score": 3}]
    assert MW.jolt(st, t0, 26000, 25921, news) is None
    assert MW.jolt(st, t0 + timedelta(minutes=5), 26040, 25921, news) is None
    a = MW.jolt(st, t0 + timedelta(minutes=10), 26100, 25921, news, [{"name": "ICICI Bank", "chg_pct": 1.2, "pts": 25}])
    assert a and a["pts"] == 100 and a["window_min"] == 15 and "RBI" in " ".join(a["why"]) and "ICICI" in " ".join(a["why"])
    assert MW.jolt(st, t0 + timedelta(minutes=12), 26140, 25921, news) is None               # same direction inside 30 minutes
    d = MW.jolt(st, t0 + timedelta(minutes=20), 26000, 25921, news)
    assert d and d["pts"] < 0                                                                 # the other direction is new
    title, body = MW.jolt_text(a)
    assert title.startswith("NIFTY +100 pts in 15 min")
    assert MW.jolt(st, datetime(2026, 12, 8, 16, 0), 26500, 25921, news) is None              # outside market hours


def _bars():
    """09:15 25,900 -> 11:00 26,140 (up 240) -> 15:29 25,935 (down 205), one candle a minute."""
    out, t = [], datetime(2026, 12, 8, 9, 15)
    path = [(105, 25900, 26140), (269, 26140, 25935)]
    for n, a, b in path:
        for i in range(n):
            p = a + (b - a) * (i + 1) / n
            out.append([t.strftime("%H:%M"), p - 2, p + 3, p - 3, p, 0])
            t += timedelta(minutes=1)
    return out


def test_legs_find_the_swings():
    lg = MW.legs(_bars())
    big = sorted(lg, key=lambda x: -abs(x["pts"]))[:2]
    assert big[0]["pts"] > 200 and big[0]["from"] == "09:15" and big[1]["pts"] < -150


def test_news_items_parse_today_and_rank_causes_above_live_blogs():
    wire = [{"time": "08 Dec 10:01", "headline": "Stock Market LIVE Updates: Sensex up 300 points, Nifty above 26,000", "source": "a"},
            {"time": "08 Dec 10:03", "headline": "RBI hikes repo rate by 50 bps; bank stocks rally", "source": "b"},
            {"time": "07 Dec 10:03", "headline": "Old news about markets", "source": "c"},
            {"time": "08 Dec 10:05", "headline": "Film awards announced", "source": "d"}]
    n = MW.news_items("2026-12-08", wire)
    assert [x["hm"] for x in n] == ["10:01", "10:03", "10:05"]
    near = MW.near(n, "10:10", "10:30")
    assert near[0]["headline"].startswith("RBI") and all("Film" not in x["headline"] for x in near)


def test_review_scorecard_and_ledger():
    now = datetime(2026, 12, 8, 15, 40)
    br = MW.brief(datetime(2026, 12, 8, 8, 50), _closes(), _nifty_daily(), [-90000, -88000], 15.0, MODEL, [], None, "2026-12-08")
    macro = {"india": {"heavy": [{"name": "ICICI Bank", "chg_pct": 0.9, "pts": 20}, {"name": "Reliance", "chg_pct": -0.9, "pts": -19}]},
             "vix": {"last": 14.4, "prev": 15.0}, "factors": []}
    smart = {"day": "2026-12-08", "participants": [{"who": "FII", "series_fut": [-88818, -86488]}]}
    rows = [{"name": "Nifty 50", "bias": "Sideways", "direction_right": True, "close_in_range": True}]
    rv = MW.review(now, _bars(), 25921.0, br, macro, {}, smart, [], rows, [{"from": "10:00", "at": "10:15", "pts": 120}], MODEL)
    assert rv["gap_pts"] == round(_bars()[0][1] - 25921.0, 1) and rv["high"] > 26100 and rv["t_high"] < "11:30"
    txt = "\n".join(rv["lines"])
    assert "Biggest swing" in txt and "ICICI Bank" in txt and "India VIX 14.4" in txt and "Foreign funds" in txt and "Jolts today" in txt
    assert "forecast said Sideways: right" in txt
    sc = rv["scorecard"]
    assert sc["signs"] and isinstance(sc["signs"][0]["gap_right"], bool)
    h = MW.ledger_add([], br, rv)
    h = MW.ledger_add(h, br, rv)                                 # the same day twice is kept once
    assert len(h) == 1 and h[0]["signs"]["spx"] == -1
    st = MW.ledger_stats(h, MODEL)
    assert st["days"] == 1 and any(r["key"] == "spx" and r["hist_gap_pct"] for r in st["signs"])
    assert MW.review(now, [], 25921.0, br, macro, {}, smart, [], rows, [])["error"]


def test_sessions_to_expiry_skips_weekends_and_holidays():
    assert MW.sessions_to("2026-12-04", "2026-12-08") == 3          # Fri, Mon, Tue
    assert MW.sessions_to("2026-12-04", "2026-12-08", {"2026-12-07"}) == 2
    assert MW.sessions_to("2026-12-08", None) is None
