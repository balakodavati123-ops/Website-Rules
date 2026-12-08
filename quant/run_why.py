"""Why NIFTY moves, and what can be known before it moves: measured on every session from Jan 2022 to today.

Data (all real, nothing simulated)
  NIFTY 50 1-minute candles (Upstox, the charts branch: nifty50_1m_YYYY.bin.gz), so the open, high, low, close and the time of each are exact.
  Yahoo Finance daily closes: S&P 500, Nasdaq, US VIX, Brent crude, dollar in rupees, US dollar index, US 10-year yield, gold, India VIX.
  NSE participant-wise open interest (quant/data/participants_hist.json): foreign institutions' net index futures.
  RBI policy days and the session after each Fed decision: docs/models/event_study.json.

Every leading signal uses only what is public before 09:15 IST on the day: last night's US close, yesterday's crude, rupee, dollar, yields,
gold and India VIX, yesterday's NSE participant data, NIFTY's own past closes. Three things are scored for each:
  gap      previous close -> 09:15 open (the overnight move)
  session  09:15 open -> 15:29 close (what you can still trade after the open)
  day      previous close -> close
Each signal says up or down; it is "right" when the move went that way. The rate comes with a 95% interval and with the two halves
(2022-2024 and 2025-2026) separately: a signal earns "edge" only if both halves agree and the interval clears 50%.

Also measured
  where the move happens   the gap's share of the day, the first hour, midday, the last hour; when the high and the low are made
  size                     India VIX's one-day move (VIX / sqrt 252) against the real move; big-day (1%+) warnings and how often they work
  biggest days             the 20 largest moves and whether anything known before 09:15 pointed to them
  after a run              after two sessions up or down 1%+, the next one and three sessions
  N-session moves          how far NIFTY travels in 1 to 5 sessions (what an option bought days before expiry needs)
  walk-forward vote        signals chosen on 2022-2024 only, then voted on 2025-2026, the honest test of combining them

Usage: python quant/run_why.py <dir with nifty50_1m_YYYY.bin.gz>
Writes quant/results/why_moves.json (everything) and docs/models/why_model.json (what the live analyst, backend/market_why.py, reads).
Research only. Nothing here places an order.
"""
from __future__ import annotations

import gzip
import json
import math
import struct
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from src.data.macro_news_feed import yahoo_daily   # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
SPLIT = date(2025, 1, 1)
YAHOO = {"spx": "^GSPC", "ndx": "^IXIC", "usvix": "^VIX", "brent": "BZ=F", "usdinr": "INR=X", "dxy": "DX-Y.NYB", "us10y": "^TNX",
         "gold": "GC=F", "invix": "^INDIAVIX"}
BIG = 1.0                       # a big day: NIFTY closes 1%+ from the previous close


# ---------------------------------------------------------------- data
def load_minutes(folder: Path) -> dict[str, list[tuple]]:
    """{day: [(HH:MM, o, h, l, c), ...]} from the yearly binary files."""
    days: dict[str, list] = defaultdict(list)
    for f in sorted(folder.glob("nifty50_1m_*.bin.gz")):
        raw = gzip.decompress(f.read_bytes())
        n = len(raw) // 20
        for i in range(n):
            ts, o, h, l, c = struct.unpack_from("<5i", raw, i * 20)
            t = datetime.fromtimestamp(ts, IST)
            days[t.strftime("%Y-%m-%d")].append((t.strftime("%H:%M"), o / 100, h / 100, l / 100, c / 100))
    return {d: sorted(v) for d, v in days.items()}


def at(bars: list[tuple], hhmm: str) -> float | None:
    """Close of the last candle that starts before hhmm."""
    px = None
    for b in bars:
        if b[0] >= hhmm:
            break
        px = b[4]
    return px


def sessions(mins: dict[str, list]) -> list[dict]:
    """One row per complete session (370+ candles), with the previous session's close."""
    out, prev = [], None
    for d in sorted(mins):
        b = mins[d]
        if len(b) < 370 or b[0][0] != "09:15":
            prev = None if len(b) < 200 else b[-1][4]
            continue
        hi = max(b, key=lambda x: x[2])
        lo = min(b, key=lambda x: x[3])
        row = {"day": d, "open": b[0][1], "high": hi[2], "low": lo[3], "close": b[-1][4], "t_high": hi[0], "t_low": lo[0],
               "p1015": at(b, "10:15"), "p1300": at(b, "13:00"), "p1430": at(b, "14:30"), "prev": prev}
        out.append(row)
        prev = b[-1][4]
    return [r for r in out if r["prev"]]


def prev_move(s: dict, d: date, back: int = 1) -> float | None:
    """The latest completed daily move strictly before d (US closes land before India opens)."""
    ks = sorted(k for k in s if k < d)
    if len(ks) < back + 1:
        return None
    a, b = s[ks[-1 - back]], s[ks[-1]]
    return (b / a - 1) * 100 if a else None


def prev_level(s: dict, d: date) -> float | None:
    ks = [k for k in s if k < d]
    return s[max(ks)] if ks else None


def fii_net(hist: dict) -> dict[date, float]:
    out = {}
    for k, v in hist.items():
        f = (v or {}).get("FII") or {}
        if "Future Index Long" in f:
            out[date.fromisoformat(k)] = f["Future Index Long"] - f["Future Index Short"]
    return out


# ---------------------------------------------------------------- statistics
def wilson(k: int, n: int) -> tuple[float, float]:
    if not n:
        return (0.0, 0.0)
    z, p = 1.96, k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (round((c - h) * 100, 1), round((c + h) * 100, 1))


def score(rows: list[dict], key: str, target: str, strong: bool = False) -> dict:
    sel = [r for r in rows if r["sig"].get(key) and r.get(target) is not None and (not strong or r["strong"].get(key))]
    def part(rs):
        k = sum(1 for r in rs if r["sig"][key] * r[target] > 0)
        return k, len(rs)
    k, n = part(sel)
    k1, n1 = part([r for r in sel if r["d"] < SPLIT])
    k2, n2 = part([r for r in sel if r["d"] >= SPLIT])
    lo, hi = wilson(k, n)
    h1, h2 = (round(k1 / n1 * 100, 1) if n1 else None), (round(k2 / n2 * 100, 1) if n2 else None)
    if n >= 60 and lo > 50 and h1 and h2 and h1 > 52 and h2 > 52:
        verdict = "edge"
    elif n >= 60 and hi < 50 and h1 is not None and h2 is not None and h1 < 48 and h2 < 48:
        verdict = "reversed"            # right less than half the time in both halves: the opposite reading is the edge
    else:
        verdict = "coin flip"
    return {"days": n, "right_pct": round(k / n * 100, 1) if n else None, "ci95": [lo, hi], "h2022_24": h1, "h2025_26": h2,
            "days_2022_24": n1, "days_2025_26": n2, "verdict": verdict}


# ---------------------------------------------------------------- signals known before 09:15
SIGNALS = {
    # key: (label, what it reads, sign: +1 if a rise points NIFTY up, threshold to count, strong threshold)
    "spx": ("S&P 500 last night", "US large caps' close before India opens", +1, 0.25, 1.0),
    "ndx": ("Nasdaq last night", "US tech; leads Indian IT", +1, 0.3, 1.2),
    "usvix": ("US VIX last night", "US fear gauge (a rise is bad for NIFTY)", -1, 3.0, 10.0),
    "brent": ("Brent crude yesterday", "dearer oil is bad for India", -1, 1.0, 3.0),
    "usdinr": ("Dollar in rupees yesterday", "a weaker rupee is bad for NIFTY", -1, 0.15, 0.4),
    "dxy": ("US dollar index yesterday", "a strong dollar pulls money out of India", -1, 0.2, 0.6),
    "us10y": ("US 10-year yield yesterday", "higher US yields pull money to US bonds", -1, 1.0, 3.0),
    "gold": ("Gold yesterday", "a run to safety", -1, 0.5, 2.0),
    "invix": ("India VIX yesterday", "India's fear gauge (a rise is bad)", -1, 3.0, 8.0),
    "fii_chg": ("Foreign funds' index futures yesterday", "change in their net long futures (NSE data)", +1, 5000, 20000),
    "fii_level": ("Foreign funds' net futures position", "net long or short index futures", +1, 50000, 150000),
    "mom1": ("NIFTY's last session", "follow yesterday's move", +1, 0.3, 1.0),
    "mom2": ("NIFTY's last two sessions", "follow the two-day move", +1, 0.5, 1.5),
    "mom5": ("NIFTY's last five sessions", "follow the week's move", +1, 1.0, 3.0),
    "ma20": ("NIFTY against its 20-day average", "above it: uptrend", +1, 0.5, 2.0),
    "loc": ("Where NIFTY closed in yesterday's range", "upper third: buyers held the close", +1, 0.17, 0.35),
}


def build_rows(ses: list[dict], Y: dict, fii: dict, events: dict) -> list[dict]:
    closes = {date.fromisoformat(r["day"]): r["close"] for r in ses}
    order = [date.fromisoformat(r["day"]) for r in ses]
    rows = []
    for i, r in enumerate(ses):
        d = date.fromisoformat(r["day"])
        if i < 21:
            continue
        x = {k: prev_move(Y[k], d) for k in ("spx", "ndx", "usvix", "brent", "usdinr", "dxy", "us10y", "gold", "invix")}
        fk = sorted(k for k in fii if k < d)
        x["fii_chg"] = fii[fk[-1]] - fii[fk[-2]] if len(fk) >= 2 and (d - fk[-1]).days <= 5 else None
        x["fii_level"] = fii[fk[-1]] if fk and (d - fk[-1]).days <= 5 else None
        past = [closes[order[j]] for j in range(i - 21, i)]
        x["mom1"] = (past[-1] / past[-2] - 1) * 100
        x["mom2"] = (past[-1] / past[-3] - 1) * 100
        x["mom5"] = (past[-1] / past[-6] - 1) * 100
        x["ma20"] = (past[-1] / (sum(past[-20:]) / 20) - 1) * 100
        y_ = ses[i - 1]
        x["loc"] = ((y_["close"] - y_["low"]) / (y_["high"] - y_["low"]) - 0.5) if y_["high"] > y_["low"] else None
        sig, strong = {}, {}
        for k, (_, _, s, th, st) in SIGNALS.items():
            v = x.get(k)
            sig[k] = 0 if v is None or abs(v) < th else (1 if v * s > 0 else -1)
            strong[k] = v is not None and abs(v) >= st
        gap = (r["open"] / r["prev"] - 1) * 100
        sig["gap"], strong["gap"] = (0 if abs(gap) < 0.2 else (1 if gap > 0 else -1)), abs(gap) >= 0.6
        vix_prev = prev_level(Y["invix"], d)
        rows.append({"d": d, "day": r["day"], "x": x, "sig": sig, "strong": strong, "gap_pct": gap,
                     "gap": gap, "session": (r["close"] / r["open"] - 1) * 100, "dayret": (r["close"] / r["prev"] - 1) * 100,
                     "range": (r["high"] - r["low"]) / r["prev"] * 100, "vix_prev": vix_prev, "row": r,
                     "event": events.get(r["day"])})
    return rows


# ---------------------------------------------------------------- analyses
def where_it_moves(rows: list[dict]) -> dict:
    def legs(rs):
        g = [abs(r["gap"]) for r in rs]
        h1 = [abs(r["row"]["p1015"] / r["row"]["open"] - 1) * 100 for r in rs if r["row"]["p1015"]]
        mid = [abs(r["row"]["p1430"] / r["row"]["p1015"] - 1) * 100 for r in rs if r["row"]["p1015"] and r["row"]["p1430"]]
        last = [abs(r["row"]["close"] / r["row"]["p1430"] - 1) * 100 for r in rs if r["row"]["p1430"]]
        return {"gap": round(float(np.mean(g)), 2), "first_hour_0915_1015": round(float(np.mean(h1)), 2),
                "midday_1015_1430": round(float(np.mean(mid)), 2), "last_hour_1430_1530": round(float(np.mean(last)), 2)}
    big = [r for r in rows if abs(r["dayret"]) >= BIG]
    gshare = [r["gap"] / r["dayret"] for r in big if r["dayret"]]
    same_dir = [r for r in big if r["gap"] * r["dayret"] > 0]
    fh = [r for r in rows if r["row"]["p1015"]]
    fh_dir = sum(1 for r in fh if (r["row"]["p1015"] - r["row"]["open"]) * (r["row"]["close"] - r["row"]["open"]) > 0)
    fh_strong = [r for r in fh if abs(r["row"]["p1015"] / r["row"]["open"] - 1) * 100 >= 0.4]
    fh_s = sum(1 for r in fh_strong if (r["row"]["close"] - r["row"]["p1015"]) * (r["row"]["p1015"] - r["row"]["open"]) > 0)
    t_hi = defaultdict(int)
    t_lo = defaultdict(int)
    for r in rows:
        for key, tt in (("hi", r["row"]["t_high"]), ("lo", r["row"]["t_low"])):
            b = "09:15-09:44" if tt < "09:45" else "09:45-11:59" if tt < "12:00" else "12:00-14:29" if tt < "14:30" else "14:30-15:29"
            (t_hi if key == "hi" else t_lo)[b] += 1
    n = len(rows)
    gv = float(np.var([r["gap"] for r in rows]))
    sv = float(np.var([r["session"] for r in rows]))
    return {"days": n, "average_size_pct": legs(rows), "big_days": len(big), "big_days_average_size_pct": legs(big),
            "gap_share_of_variance_pct": round(gv / (gv + sv) * 100, 1),
            "big_days_gap_same_direction_pct": round(len(same_dir) / len(big) * 100, 1) if big else None,
            "big_days_median_gap_share_pct": round(float(np.median(gshare)) * 100, 1) if gshare else None,
            "first_hour_sets_direction_pct": round(fh_dir / len(fh) * 100, 1),
            "after_strong_first_hour_rest_continues_pct": round(fh_s / len(fh_strong) * 100, 1) if fh_strong else None,
            "after_strong_first_hour_days": len(fh_strong),
            "high_made_pct": {k: round(v / n * 100, 1) for k, v in sorted(t_hi.items())},
            "low_made_pct": {k: round(v / n * 100, 1) for k, v in sorted(t_lo.items())}}


def size(rows: list[dict]) -> dict:
    rs = [r for r in rows if r["vix_prev"]]
    sig = np.array([r["vix_prev"] / math.sqrt(252) for r in rs])
    mv = np.array([abs(r["dayret"]) for r in rs])
    rg = np.array([r["range"] for r in rs])
    ylag = np.array([abs(rows[i - 1]["dayret"]) for i, r in enumerate(rows) if r["vix_prev"] and i > 0])
    mv2 = np.array([abs(r["dayret"]) for i, r in enumerate(rows) if r["vix_prev"] and i > 0])
    base = float((mv >= BIG).mean())
    warn = {
        "us_big_night": ("S&P 500 moved 1%+ last night", lambda r: r["x"].get("spx") is not None and abs(r["x"]["spx"]) >= 1.0),
        "us_fear_jump": ("US VIX rose 10%+ last night", lambda r: (r["x"].get("usvix") or 0) >= 10),
        "india_vix_high": ("India VIX at 17 or more", lambda r: (r["vix_prev"] or 0) >= 17),
        "india_vix_jump": ("India VIX rose 5%+ yesterday", lambda r: (r["x"].get("invix") or 0) >= 5),
        "big_yesterday": ("NIFTY moved 1%+ yesterday", lambda r: abs(r["x"].get("mom1") or 0) >= 1.0),
        "event": ("RBI policy day or the session after a Fed decision", lambda r: bool(r["event"])),
        "crude_shock": ("Brent moved 3%+ yesterday", lambda r: abs(r["x"].get("brent") or 0) >= 3.0),
    }
    wout = {}
    anyw = []
    for k, (lab, f) in warn.items():
        on = [r for r in rows if f(r)]
        hits = sum(1 for r in on if abs(r["dayret"]) >= BIG)
        wout[k] = {"label": lab, "days": len(on), "big_day_pct": round(hits / len(on) * 100, 1) if on else None,
                   "lift": round(hits / len(on) / base, 2) if on and base else None}
    for r in rows:
        anyw.append(any(f(r) for k, (lab, f) in warn.items() if k != "event"))
    on = [r for r, w in zip(rows, anyw) if w]
    big = [r for r in rows if abs(r["dayret"]) >= BIG]
    caught = sum(1 for r, w in zip(rows, anyw) if w and abs(r["dayret"]) >= BIG)
    return {"days": len(rs), "base_big_day_pct": round(base * 100, 1),
            "vix_one_day_sigma_median_pct": round(float(np.median(sig)), 2),
            "move_over_sigma_median": round(float(np.median(mv / sig)), 2),
            "beyond_1_sigma_pct": round(float((mv > sig).mean()) * 100, 1), "beyond_2_sigma_pct": round(float((mv > 2 * sig).mean()) * 100, 1),
            "range_over_sigma_median": round(float(np.median(rg / sig)), 2),
            "corr_vix_vs_move": round(float(np.corrcoef(sig, mv)[0, 1]), 2), "corr_vix_vs_range": round(float(np.corrcoef(sig, rg)[0, 1]), 2),
            "corr_yesterday_move_vs_move": round(float(np.corrcoef(ylag, mv2)[0, 1]), 2),
            "by_vix": {lab: (lambda sel: {"days": len(sel), "avg_move_pct": round(float(np.mean([abs(r["dayret"]) for r in sel])), 2) if sel else None,
                                          "avg_range_pct": round(float(np.mean([r["range"] for r in sel])), 2) if sel else None,
                                          "big_day_pct": round(sum(abs(r["dayret"]) >= BIG for r in sel) / len(sel) * 100, 1) if sel else None})(
                [r for r in rs if lo <= r["vix_prev"] < hi]) for lab, lo, hi in (("under 12", 0, 12), ("12-14", 12, 14), ("14-16", 14, 16), ("16-20", 16, 20), ("20+", 20, 99))},
            "warnings": wout, "any_warning": {"days": len(on), "big_day_pct": round(sum(abs(r["dayret"]) >= BIG for r in on) / len(on) * 100, 1) if on else None,
                                              "big_days_caught_pct": round(caught / len(big) * 100, 1) if big else None}}


def biggest(rows: list[dict], n: int = 20) -> list[dict]:
    out = []
    for r in sorted(rows, key=lambda r: -abs(r["dayret"]))[:n]:
        pre = [SIGNALS[k][0] for k in SIGNALS if r["sig"].get(k) and r["strong"].get(k) and r["sig"][k] * r["dayret"] > 0]
        out.append({"day": r["day"], "move_pct": round(r["dayret"], 2), "gap_pct": round(r["gap"], 2), "session_pct": round(r["session"], 2),
                    "spx_last_night_pct": round(r["x"]["spx"], 2) if r["x"].get("spx") is not None else None,
                    "india_vix_before": round(r["vix_prev"], 1) if r["vix_prev"] else None, "event": r["event"],
                    "known_before_0915": pre, "mostly_overnight": abs(r["gap"]) >= 0.5 * abs(r["dayret"])})
    return out


def after_run(rows: list[dict]) -> dict:
    out = {}
    for lab, cond in (("two_sessions_up_1pct", lambda m: m >= 1.0), ("two_sessions_down_1pct", lambda m: m <= -1.0)):
        nxt1, nxt3 = [], []
        for i in range(len(rows) - 3):
            m2 = rows[i]["x"]["mom2"]
            if cond(m2):
                nxt1.append(rows[i]["dayret"])
                nxt3.append(sum(rows[j]["dayret"] for j in range(i, i + 3)))
        up = 1 if "up" in lab else -1
        out[lab] = {"days": len(nxt1), "next_day_same_way_pct": round(sum(1 for v in nxt1 if v * up > 0) / len(nxt1) * 100, 1) if nxt1 else None,
                    "next_day_avg_pct": round(float(np.mean(nxt1)), 2) if nxt1 else None,
                    "next3_same_way_pct": round(sum(1 for v in nxt3 if v * up > 0) / len(nxt3) * 100, 1) if nxt3 else None,
                    "next3_avg_pct": round(float(np.mean(nxt3)), 2) if nxt3 else None,
                    "next3_reverse_1pct_pct": round(sum(1 for v in nxt3 if v * up <= -1.0) / len(nxt3) * 100, 1) if nxt3 else None}
    return out


def n_session(rows: list[dict]) -> dict:
    cl = [r["row"]["close"] for r in rows]
    out = {}
    for n in (1, 2, 3, 4, 5):
        rets = np.array([(cl[i + n] / cl[i] - 1) * 100 for i in range(len(cl) - n)])
        out[str(n)] = {"days": len(rets), "median_abs_pct": round(float(np.median(np.abs(rets))), 2),
                       **{f"fall_{k}pct_or_more": round(float((rets <= -k).mean()) * 100, 1) for k in (0.5, 1, 1.5, 2, 3)},
                       **{f"rise_{k}pct_or_more": round(float((rets >= k).mean()) * 100, 1) for k in (0.5, 1, 1.5, 2, 3)}}
    return out


def walk_forward_vote(rows: list[dict], target: str) -> dict:
    """Choose signals on 2022-2024 only (53%+ right, or 47%- and then flipped, on 150+ days), then let them vote on 2025-2026."""
    train = [r for r in rows if r["d"] < SPLIT]
    test = [r for r in rows if r["d"] >= SPLIT]
    chosen = {}
    for k in list(SIGNALS) + (["gap"] if target == "session" else []):
        sel = [r for r in train if r["sig"].get(k) and r[target] is not None]
        if len(sel) < 150:
            continue
        p = sum(1 for r in sel if r["sig"][k] * r[target] > 0) / len(sel)
        if p >= 0.53:
            chosen[k] = 1
        elif p <= 0.47:
            chosen[k] = -1
    votes = []
    for r in test:
        v = sum(chosen[k] * r["sig"].get(k, 0) for k in chosen)
        if v:
            votes.append((v, r[target]))
    k = sum(1 for v, y in votes if v * y > 0)
    strong = [(v, y) for v, y in votes if abs(v) >= 2]
    ks = sum(1 for v, y in strong if v * y > 0)
    base_up = sum(1 for r in test if r[target] > 0) / len(test) * 100 if test else None
    return {"chosen_on_2022_24": {k: ("as read" if s > 0 else "reversed") for k, s in chosen.items()}, "test_days_with_a_vote": len(votes),
            "test_right_pct": round(k / len(votes) * 100, 1) if votes else None, "ci95": list(wilson(k, len(votes))),
            "test_days_two_plus_votes": len(strong), "test_two_plus_right_pct": round(ks / len(strong) * 100, 1) if strong else None,
            "test_base_up_pct": round(base_up, 1) if base_up is not None else None}


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/db")
    mins = load_minutes(folder)
    ses = sessions(mins)
    start = date.fromisoformat(ses[0]["day"]) - timedelta(days=40)
    end = date.today()
    Y = {k: yahoo_daily(s, start, end) for k, s in YAHOO.items()}
    missing = [k for k, v in Y.items() if len(v) < 200]
    fii = fii_net(json.loads((HERE / "data" / "participants_hist.json").read_text()))
    ev = json.loads((ROOT / "docs/models/event_study.json").read_text())
    events = {r["day"]: "RBI policy day" for r in ev.get("rbi_rows", [])}
    events.update({r["day"]: "session after a Fed decision" for r in ev.get("fed_rows", [])})
    rows = build_rows(ses, Y, fii, events)
    sigs = {}
    for k, (lab, what, _, th, st) in SIGNALS.items():
        sigs[k] = {"label": lab, "reads": what, "threshold": th, "strong_threshold": st,
                   "day": score(rows, k, "dayret"), "gap": score(rows, k, "gap"), "session": score(rows, k, "session"),
                   "day_strong": score(rows, k, "dayret", strong=True), "session_strong": score(rows, k, "session", strong=True)}
    sigs["gap"] = {"label": "The opening gap (follow it)", "reads": "09:15 open against yesterday's close", "threshold": 0.2, "strong_threshold": 0.6,
                   "session": score(rows, "gap", "session"), "session_strong": score(rows, "gap", "session", strong=True)}
    up_day = sum(1 for r in rows if r["dayret"] > 0) / len(rows) * 100
    up_ses = sum(1 for r in rows if r["session"] > 0) / len(rows) * 100
    up_gap = sum(1 for r in rows if r["gap"] > 0) / len(rows) * 100
    res = {"generated": datetime.now(IST).strftime("%Y-%m-%dT%H:%M"), "from": rows[0]["day"], "to": rows[-1]["day"], "days": len(rows),
           "status": "VERIFIED_HISTORICAL: Upstox NIFTY 1-minute candles; Yahoo Finance daily closes; NSE participant open interest",
           "missing_series": missing,
           "base_rates": {"day_up_pct": round(up_day, 1), "session_up_pct": round(up_ses, 1), "gap_up_pct": round(up_gap, 1)},
           "signals": sigs, "where_it_moves": where_it_moves(rows), "size": size(rows), "biggest_days": biggest(rows),
           "after_a_run": after_run(rows), "n_session_moves": n_session(rows),
           "walk_forward_vote": {"day": walk_forward_vote(rows, "dayret"), "session": walk_forward_vote(rows, "session"), "gap": walk_forward_vote(rows, "gap")}}
    out = HERE / "results" / "why_moves.json"
    out.write_text(json.dumps(res, indent=1))
    model = {k: res[k] for k in ("generated", "from", "to", "days", "base_rates", "where_it_moves", "after_a_run", "n_session_moves", "walk_forward_vote")}
    model["signals"] = {k: {"label": v["label"], "sign": SIGNALS[k][2] if k in SIGNALS else 1, "threshold": v["threshold"], "strong_threshold": v["strong_threshold"],
                            **{t: {x: v[t][x] for x in ("days", "right_pct", "ci95", "h2022_24", "h2025_26", "verdict")} for t in ("day", "gap", "session", "session_strong", "day_strong") if t in v}}
                        for k, v in sigs.items()}
    model["size"] = res["size"]
    (ROOT / "docs/models/why_model.json").write_text(json.dumps(model, indent=1))
    print(f"{len(rows)} sessions {rows[0]['day']} .. {rows[-1]['day']}; missing series: {missing or 'none'}")
    print(f"base rates: day up {up_day:.1f}%, session up {up_ses:.1f}%, gap up {up_gap:.1f}%")
    for k, v in sigs.items():
        line = f"{v['label'][:42]:42s}"
        for t in ("gap", "session", "day"):
            if t in v:
                s = v[t]
                line += f" | {t} {s['right_pct']}% n={s['days']} [{s['h2022_24']}/{s['h2025_26']}] {s['verdict']}"
        print(line)
    print(json.dumps(res["where_it_moves"], indent=0)[:1500])
    print(json.dumps(res["size"], indent=0)[:2500])
    print(json.dumps(res["after_a_run"]))
    print(json.dumps(res["walk_forward_vote"]))


if __name__ == "__main__":
    main()
