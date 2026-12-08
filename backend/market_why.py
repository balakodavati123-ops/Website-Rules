"""The desk's daily market analyst: why NIFTY moved, what could move it next, and which early signs have actually worked.

Three things a trading day, each saved to docs/data/why.json and pushed to the phone (ntfy):
  08:50        Before the open   every sign known before 09:15 (last night's US close and US VIX, yesterday's crude, rupee, dollar,
                                 yields, gold and India VIX, foreign funds' index futures, NIFTY's own trend), each with how often it
                                 has been right since 2022; the opening-gap lean and the full-day lean from the signs chosen on
                                 2022-2024 and tested on 2025-2026; how big the day may be (India VIX, big-day warnings); events;
                                 and how far NIFTY usually travels by the next expiry (what an option buyer needs).
  09:15-15:30  Jolts             NIFTY moves 0.35%+ inside 15 minutes or 0.6%+ inside an hour: the move, the headlines of the last
                                 30 minutes, the heavyweights and the world prices behind it.
  15:40        Why NIFTY moved   the gap against the session, the day's legs with their times and the headlines around each, the
                                 stocks and sectors that made the points, world prices, India VIX, foreign funds, the jolts, and a
                                 scorecard of the morning's signs.
Every day is kept in docs/data/why_history.json, so the live record of each sign builds up next to the 2022-2026 one.

What the history says (quant/run_why.py, 1,101 sessions Feb 2022 - Dec 2026; docs/models/why_model.json)
  * About 40% of NIFTY's daily movement happens overnight, in the opening gap, before anyone in India can trade.
  * Last night's S&P 500, Nasdaq and US VIX called the gap's direction about 72% of the time (gaps are up 60% of days anyway)
    and the full day's about 58%. After the open they are no help (46-47%): the gap has already priced them in.
  * Nothing measured calls the direction of the session (09:15 to the close) reliably: the best combination was right 54% of
    test days, with an interval that includes a coin toss.
  * The SIZE of the day is more predictable than its direction: with India VIX at 17+ a 1% day came 38% of the time against 18%
    on all days; after a 1% day 32%; after a 1% night on Wall Street 28%. RBI and Fed days were no bigger than other days.
So the analyst explains every move and says plainly when a sign has an edge and when it is a coin toss. Nothing here places an order.
"""
from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "docs" / "models" / "why_model.json"
YAHOO = {"spx": "^GSPC", "ndx": "^IXIC", "usvix": "^VIX", "brent": "BZ=F", "usdinr": "INR=X", "dxy": "DX-Y.NYB", "us10y": "^TNX",
         "gold": "GC=F", "invix": "^INDIAVIX"}
JOLT = ((15, 0.35), (60, 0.60))            # (minutes, % move) that count as a jolt
JOLT_GAP_MIN = 30                          # one jolt alert per direction per half hour
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MARKET_WORDS = re.compile(r"\b(nifty|sensex|bank nifty|markets?|stocks?|shares|equit(y|ies)|rbi|fed|fii|fpi|crude|oil|rupee|dollar|yields?|"
                          r"inflation|rates?|tariffs?|war|gdp|sebi|budget|rally|sell-?off|slump|surge|plunge|jumps?|falls?)\b", re.I)


def load_model(path: Path = MODEL) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def _f(x, nd: int = 0) -> str:
    return f"{x:,.{nd}f}" if x is not None else "?"


def _pct(a, b) -> float | None:
    return (b / a - 1) * 100 if a and b is not None else None


def _last_two(series: dict, before: str) -> tuple | None:
    ks = sorted(k for k in (series or {}) if k < before)
    return (series[ks[-2]], series[ks[-1]], ks[-1]) if len(ks) >= 2 else None


# ---------------------------------------------------------------- signs known before 09:15
def inputs(day: str, closes: dict, nifty_daily: list[list], fii_series: list | None) -> dict:
    """The raw readings, in the same units as quant/run_why.py. closes: {Yahoo symbol: {YYYY-MM-DD: close}};
    nifty_daily: [[YYYY-MM-DD, o, h, l, c], ...] oldest first; fii_series: foreign funds' net index futures, oldest first."""
    x, asof = {}, {}
    for k, sym in YAHOO.items():
        t = _last_two(closes.get(sym) or {}, day)
        if t and t[0]:
            x[k], asof[k] = (t[1] / t[0] - 1) * 100, t[2]
    if fii_series and len(fii_series) >= 2:
        x["fii_chg"], x["fii_level"] = fii_series[-1] - fii_series[-2], fii_series[-1]
    h = [r for r in nifty_daily or [] if r[0] < day]
    if len(h) >= 21:
        c = [r[4] for r in h]
        x["mom1"], x["mom2"], x["mom5"] = (c[-1] / c[-2] - 1) * 100, (c[-1] / c[-3] - 1) * 100, (c[-1] / c[-6] - 1) * 100
        x["ma20"] = (c[-1] / (sum(c[-20:]) / 20) - 1) * 100
        y = h[-1]
        if y[2] > y[3]:
            x["loc"] = (y[4] - y[3]) / (y[2] - y[3]) - 0.5
        x["_prev_close"], x["_prev_day"] = c[-1], h[-1][0]
    return {"x": x, "asof": asof}


def reading(k: str, v: float) -> str:
    if k in ("fii_chg", "fii_level"):
        return (f"{'added' if v > 0 else 'cut'} {abs(v):,.0f} net long contracts" if k == "fii_chg" else
                f"net {'long' if v > 0 else 'short'} {abs(v):,.0f} contracts")
    if k == "loc":
        return "closed in the upper third" if v > 0.17 else "closed in the lower third" if v < -0.17 else "closed mid-range"
    if k == "ma20":
        return f"{v:+.1f}% from its 20-day average"
    return f"{v:+.2f}%"


def signs(x: dict, model: dict) -> list[dict]:
    """Each sign that is on today, which way it points and its record (2022-2026) on the gap, the session and the full day."""
    out = []
    for k, m in (model.get("signals") or {}).items():
        v = x.get(k)
        if k == "gap" or v is None:
            continue
        on = abs(v) >= m["threshold"]
        d = 0 if not on else (1 if v * m.get("sign", 1) > 0 else -1)
        strong = abs(v) >= m["strong_threshold"]
        rec = {t: m.get(t + ("_strong" if strong and t + "_strong" in m else "")) or m.get(t) for t in ("gap", "session", "day")}
        out.append({"key": k, "label": m["label"], "value": round(v, 3), "reading": reading(k, v), "points": {1: "UP", -1: "DOWN", 0: "-"}[d],
                    "dir": d, "strong": bool(strong and on), "record": {t: {"right_pct": (r or {}).get("right_pct"), "days": (r or {}).get("days"),
                                                                              "verdict": (r or {}).get("verdict")} for t, r in rec.items()}})
    return sorted(out, key=lambda s: (s["dir"] == 0, -(s["record"]["day"]["right_pct"] or 0) if s["dir"] else 0))


def lean(sg: list[dict], model: dict, target: str) -> dict:
    """The vote of the signs chosen on 2022-2024 only (quant/run_why.py walk-forward), with its 2025-2026 record."""
    wf = (model.get("walk_forward_vote") or {}).get(target) or {}
    chosen = wf.get("chosen_on_2022_24") or {}
    by = {s["key"]: s for s in sg}
    votes = [(k, (1 if how == "as read" else -1) * by[k]["dir"]) for k, how in chosen.items() if k in by and by[k]["dir"]]
    v = sum(d for _, d in votes)
    rate, n = (wf.get("test_two_plus_right_pct"), wf.get("test_days_two_plus_votes")) if abs(v) >= 2 else (wf.get("test_right_pct"), wf.get("test_days_with_a_vote"))
    lo = (wf.get("ci95") or [None])[0]
    edge = bool(rate and lo and lo > 50)
    return {"target": target, "vote": v, "direction": "UP" if v > 0 else "DOWN" if v < 0 else "NONE", "voters": [k for k, d in votes if d * v > 0],
            "for": sum(1 for _, d in votes if d * v > 0), "against": sum(1 for _, d in votes if d * v < 0),
            "tested_right_pct": rate if v else None, "tested_days": n if v else None, "edge": edge if v else False,
            "base_up_pct": wf.get("test_base_up_pct")}


def size(vix: float | None, prev: float | None, x: dict, model: dict, event_today: bool) -> dict:
    sz = model.get("size") or {}
    sig_pct = vix / math.sqrt(252) if vix else None
    warn = []
    w = sz.get("warnings") or {}
    tests = {"us_big_night": abs(x.get("spx") or 0) >= 1.0, "us_fear_jump": (x.get("usvix") or 0) >= 10, "india_vix_high": (vix or 0) >= 17,
             "india_vix_jump": (x.get("invix") or 0) >= 5, "big_yesterday": abs(x.get("mom1") or 0) >= 1.0, "crude_shock": abs(x.get("brent") or 0) >= 3.0,
             "event": event_today}
    for k, on in tests.items():
        if on and k in w:
            warn.append({"key": k, "label": w[k]["label"], "big_day_pct": w[k]["big_day_pct"], "days": w[k]["days"]})
    band = None
    for lab, lo, hi in (("under 12", 0, 12), ("12-14", 12, 14), ("14-16", 14, 16), ("16-20", 16, 20), ("20+", 20, 99)):
        if vix and lo <= vix < hi:
            band = {"band": lab, **((sz.get("by_vix") or {}).get(lab) or {})}
    return {"vix": vix, "sigma_pct": round(sig_pct, 2) if sig_pct else None, "sigma_pts": round(prev * sig_pct / 100) if prev and sig_pct else None,
            "move_over_sigma_median": sz.get("move_over_sigma_median"), "base_big_day_pct": sz.get("base_big_day_pct"), "warnings": warn,
            "vix_band": band, "big_day_odds_pct": max([wv["big_day_pct"] for wv in warn if wv["key"] != "event"] or [band.get("big_day_pct") if band else sz.get("base_big_day_pct")])}


def sessions_to(day: str, expiry: str | None, holidays: set | None = None) -> int | None:
    """Trading sessions from today to the expiry, both included (weekends and listed holidays skipped)."""
    if not expiry:
        return None
    d, e, n = date.fromisoformat(day), date.fromisoformat(expiry), 0
    while d <= e and n < 30:
        if d.weekday() < 5 and d.isoformat() not in (holidays or set()):
            n += 1
        d += timedelta(days=1)
    return n


def brief(now: datetime, closes: dict, nifty_daily: list[list], fii_series: list | None, vix: float | None, model: dict,
          events: list | None = None, forecast_view: dict | None = None, expiry: str | None = None, holidays: set | None = None) -> dict:
    """The before-the-open note. events: macro.json events (status/at/title/expected); forecast_view: forecast.json views['Nifty 50']."""
    day = now.strftime("%Y-%m-%d")
    inp = inputs(day, closes, nifty_daily, fii_series)
    x = inp["x"]
    sg = signs(x, model)
    lg, ld, ls = lean(sg, model, "gap"), lean(sg, model, "day"), lean(sg, model, "session")
    ev_today = [e for e in events or [] if e.get("status") in ("today", "just out")]
    ev_soon = [e for e in events or [] if e.get("status") == "upcoming" and str(e.get("at", ""))[:10] <= (now.date() + timedelta(days=3)).isoformat()]
    prev = x.get("_prev_close")
    sz = size(vix, prev, x, model, bool(ev_today))
    run = None
    ar = model.get("after_a_run") or {}
    if (x.get("mom2") or 0) >= 1.0 and ar.get("two_sessions_up_1pct"):
        run = {"after": "two sessions up 1%+", **ar["two_sessions_up_1pct"]}
    elif (x.get("mom2") or 0) <= -1.0 and ar.get("two_sessions_down_1pct"):
        run = {"after": "two sessions down 1%+", **ar["two_sessions_down_1pct"]}
    n_exp = sessions_to(day, expiry, holidays)
    reach = None
    ns = model.get("n_session_moves") or {}
    if n_exp:
        r = ns.get(str(min(5, n_exp))) or {}
        reach = {"expiry": expiry, "sessions": n_exp, "fall_1pct": r.get("fall_1pct_or_more"), "rise_1pct": r.get("rise_1pct_or_more"),
                 "fall_2pct": r.get("fall_2pct_or_more"), "rise_2pct": r.get("rise_2pct_or_more"), "median_abs_pct": r.get("median_abs_pct")}
    fv = forecast_view or {}
    lines = []
    if lg["direction"] != "NONE":
        lines.append(f"Opening gap: {'up' if lg['direction'] == 'UP' else 'down'} more likely, {lg['for']} signs to {lg['against']} ({', '.join(_lab(model, k) for k in lg['voters'][:3])}). "
                     f"Signs like these called the gap right {lg['tested_right_pct']}% of {lg['tested_days']} test days (gaps were up {lg['base_up_pct']}% of days anyway).")
    else:
        lines.append("Opening gap: the overnight signs are quiet or split; no lean.")
    if ld["direction"] != "NONE":
        lines.append(f"Full day (close to close): lean {ld['direction']}, {ld['for']} signs to {ld['against']}, right {ld['tested_right_pct']}% of {ld['tested_days']} test days"
                     + (": a small edge, most of it in the gap." if ld["edge"] else ": not clearly better than a coin toss."))
    lines.append("After the open (09:15 to the close): no sign has a tested edge; the best combination was right "
                 f"{((model.get('walk_forward_vote') or {}).get('session') or {}).get('test_right_pct', '?')}% and could be luck. Do not bet on direction from these alone.")
    for s in sg:
        r = s["record"]["session"]
        if s["strong"] and s["dir"] and r.get("verdict") == "reversed" and r.get("right_pct"):
            lines.append(f"Watch for a fade after the open: on days with a reading like this ({s['label'].lower()} {s['reading']}), the session from 09:15 "
                         f"went the other way {100 - r['right_pct']:.0f}% of {r['days']} times since 2022.")
    if sz.get("sigma_pts"):
        lines.append(f"Size: India VIX {_f(vix, 1)} means a typical day of about ±{sz['sigma_pts']:,} points ({sz['sigma_pct']}%); "
                     f"chance of a 1%+ day about {sz['big_day_odds_pct']}% (18% on an average day)."
                     + (" Warnings on: " + "; ".join(w["label"] for w in sz["warnings"]) + "." if sz["warnings"] else ""))
    for e in ev_today[:2]:
        lines.append(f"Today: {e.get('title')} ({e.get('when_text', '')}). " + str(e.get("expected") or "").split(". ")[0] + ".")
    for e in ev_soon[:2]:
        lines.append(f"Coming up {e.get('when_text', str(e.get('at', ''))[:16])}: {e.get('title')}.")
    if run:
        lines.append(f"After {run['after']}: the next day went the same way {run['next_day_same_way_pct']}% of {run['days']} times since 2022; "
                     f"a 1%+ reversal within three days came {run['next3_reverse_1pct_pct']}% of the time.")
    if reach:
        lines.append(f"To expiry ({reach['expiry']}, {reach['sessions']} session{'s' if reach['sessions'] > 1 else ''} incl. today): NIFTY fell 1%+ in "
                     f"{reach['fall_1pct']}% and rose 1%+ in {reach['rise_1pct']}% of such windows since 2022. An option bought out of the money needs that move, and soon.")
    if fv.get("support") or fv.get("resistance"):
        lines.append(f"Levels: support {', '.join(_f(v) for v in fv.get('support') or [])}; resistance {', '.join(_f(v) for v in fv.get('resistance') or [])}.")
    head = ("gap likely " + lg["direction"].lower() if lg["direction"] != "NONE" else "no overnight lean") + \
           (f", day lean {ld['direction'].lower()}" if ld["direction"] != "NONE" else "") + (f", ±{sz['sigma_pts']} pts typical" if sz.get("sigma_pts") else "")
    return {"day": day, "at": now.strftime("%H:%M"), "prev_close": prev, "prev_day": x.get("_prev_day"), "signs": sg, "lean_gap": lg, "lean_day": ld,
            "lean_session": ls, "size": sz, "after_run": run, "to_expiry": reach, "events_today": [e.get("title") for e in ev_today],
            "events_soon": [e.get("title") for e in ev_soon], "asof": inp["asof"], "headline": head, "lines": lines}


def _lab(model: dict, k: str) -> str:
    return ((model.get("signals") or {}).get(k) or {}).get("label", k)


# ---------------------------------------------------------------- news
def news_items(day: str, *feeds: list) -> list[dict]:
    """Today's headlines from news_wire / news_feed ({time: '08 Dec 10:12', headline, source}) and news_pulse signals ({t: '10:12:30', headline})."""
    d = date.fromisoformat(day)
    tag = f"{d.day:02d} {MON[d.month - 1]}"
    out, seen = [], set()
    for feed in feeds:
        for r in feed or []:
            hl = str(r.get("headline") or "").strip()
            key = re.sub(r"\s+-\s+[^-]{2,40}$", "", hl).lower()[:90]           # the same story from two papers ("... - The Hindu", "... - Deccan Herald")
            if not hl or key in seen:
                continue
            t = str(r.get("time") or "")
            if t.startswith(tag):
                hm = t[-5:]
            elif r.get("t") and str(r.get("day", day)) == day:
                hm = str(r["t"])[:5]
            else:
                continue
            seen.add(key)
            out.append({"hm": hm, "headline": hl, "source": r.get("source", ""), "score": _relevance(hl)})
    return sorted(out, key=lambda r: r["hm"])


LIVE_BLOG = re.compile(r"\b(live( updates| blog)?|updates|today \||market today|closing bell|opening bell)\b", re.I)


def _relevance(hl: str) -> int:
    """Market words in the headline; running live-blog headlines describe the move rather than cause it, so they rank last."""
    n = len(MARKET_WORDS.findall(hl))
    return max(1, n - 4) if n and LIVE_BLOG.search(hl) else n


def near(news: list[dict], start: str, end: str, before_min: int = 30, k: int = 3) -> list[dict]:
    """Market headlines published from `before_min` minutes before start until end, most relevant first."""
    s0 = (datetime.strptime(start, "%H:%M") - timedelta(minutes=before_min)).strftime("%H:%M")
    rs = [n for n in news if s0 <= n["hm"] <= end and n["score"] > 0]
    return sorted(rs, key=lambda n: (-n["score"], n["hm"]))[:k]


# ---------------------------------------------------------------- jolts in market hours
def jolt(state: dict, now: datetime, px: float | None, prev_close: float | None, news: list[dict], heavy: list | None = None,
         factors: list | None = None, bank_chg: float | None = None) -> dict | None:
    """Feed NIFTY's latest price once a minute or so. Returns an alert the first time a jolt crosses a threshold (once per direction per half hour)."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if state.get("day") != day:
        state.clear()
        state.update({"day": day, "px": [], "sent": {}, "jolts": []})
    if not px or not ("09:15" <= hm <= "15:30"):
        return None
    ts = now.timestamp()
    pts = state["px"]
    if not pts or ts - pts[-1][0] >= 20:
        pts.append((ts, px))
    del pts[:max(0, len(pts) - 400)]
    for mins, th in JOLT:
        old = [p for t, p in pts if ts - t <= mins * 60 + 30]
        if len(old) < 2:
            continue
        lo, hi = min(old), max(old)
        up = px - lo
        dn = hi - px
        mv, d = (up, 1) if up >= dn else (-dn, -1)
        ref = lo if d > 0 else hi
        if abs(mv) / ref * 100 < th:
            continue
        key = "up" if d > 0 else "down"
        last = state["sent"].get(key)
        if last and ts - last < JOLT_GAP_MIN * 60:
            return None
        state["sent"][key] = ts
        t0 = (now - timedelta(minutes=mins)).strftime("%H:%M")
        hl = near(news, t0, hm, before_min=30, k=3)
        hv = sorted([h for h in heavy or [] if h.get("pts") is not None and h["pts"] * d > 0], key=lambda h: -abs(h["pts"]))[:3]
        fx = sorted([f for f in factors or [] if f.get("effect_pts") and f["effect_pts"] * d > 0 and not f.get("stale")], key=lambda f: -abs(f["effect_pts"]))[:2]
        why = []
        if hl:
            why.append("Headlines: " + " | ".join(f"{n['hm']} {n['headline'][:110]}" for n in hl))
        if hv:
            why.append("Pulling it: " + ", ".join(f"{h.get('name', h.get('symbol'))} {h['chg_pct']:+.1f}% ({h['pts']:+.0f} pts on the day)" for h in hv))
        if bank_chg is not None:
            why.append(f"Bank Nifty {bank_chg:+.2f}% on the day.")
        if fx:
            why.append("World: " + ", ".join(f"{f['name']} {f['chg_pct']:+.2f}%" for f in fx))
        if not why:
            why.append("No headline or world price explains it yet: often order flow (big funds, option hedging) or stop-losses being hit.")
        a = {"at": hm, "window_min": mins, "from": t0, "pts": round(mv), "pct": round(mv / ref * 100, 2), "price": round(px, 2),
             "day_pts": round(px - prev_close) if prev_close else None, "why": why, "headlines": hl}
        state["jolts"].append(a)
        return a
    return None


def jolt_text(a: dict) -> tuple[str, str]:
    title = f"NIFTY {'+' if a['pts'] > 0 else ''}{a['pts']} pts in {a['window_min']} min ({a['from']}-{a['at']})"
    body = f"Now {a['price']:,.0f}" + (f" ({a['day_pts']:+,} on the day)" if a.get("day_pts") is not None else "") + ". " + " ".join(a["why"])
    return title, body[:1500]


# ---------------------------------------------------------------- after the close
def legs(bars: list[list], th_pct: float = 0.25) -> list[dict]:
    """Zig-zag of the day's 1-minute candles [HH:MM, o, h, l, c, ...]: moves of th_pct% or more between turning points."""
    if not bars:
        return []
    th = bars[0][1] * th_pct / 100
    piv = [(bars[0][0], bars[0][1])]
    ext_t, ext_p, d = bars[0][0], bars[0][1], 0
    for b in bars:
        t, h, l = b[0], b[2], b[3]
        if d >= 0 and h > ext_p:
            ext_t, ext_p = t, h
        if d <= 0 and l < ext_p:
            ext_t, ext_p = t, l
        if d == 0:
            if h - piv[0][1] >= th:
                d, ext_t, ext_p = 1, t, h
            elif piv[0][1] - l >= th:
                d, ext_t, ext_p = -1, t, l
            continue
        if d > 0 and ext_p - l >= th:
            piv.append((ext_t, ext_p))
            d, ext_t, ext_p = -1, t, l
        elif d < 0 and h - ext_p >= th:
            piv.append((ext_t, ext_p))
            d, ext_t, ext_p = 1, t, h
    last = bars[-1]
    if d and abs(ext_p - piv[-1][1]) >= th and ext_t != piv[-1][0]:
        piv.append((ext_t, ext_p))
    if piv[-1][0] != last[0]:
        piv.append((last[0], last[4]))
    return [{"from": a[0], "to": b[0], "start": round(a[1], 2), "end": round(b[1], 2), "pts": round(b[1] - a[1], 1)} for a, b in zip(piv, piv[1:])]


def review(now: datetime, bars: list[list], prev_close: float | None, br: dict | None, macro: dict | None, n50: dict | None,
           smart: dict | None, news: list[dict], forecast_rows: list | None, jolts: list | None, model: dict | None = None) -> dict:
    """Why NIFTY moved today. bars: today's NIFTY 1-minute candles [HH:MM, o, h, l, c, v] oldest first."""
    day = now.strftime("%Y-%m-%d")
    m, n5, sm = macro or {}, n50 or {}, smart or {}
    if not bars:
        return {"day": day, "at": now.strftime("%H:%M"), "error": "no 1-minute candles for today"}
    o, c = bars[0][1], bars[-1][4]
    hi_b, lo_b = max(bars, key=lambda b: b[2]), min(bars, key=lambda b: b[3])
    prev = prev_close or (br or {}).get("prev_close") or ((m.get("nifty") or {}).get("prev"))
    gap, ses, tot = (o - prev if prev else None), c - o, (c - prev if prev else None)
    sg = (br or {}).get("size") or {}
    lg = legs(bars)
    big = sorted(lg, key=lambda x: -abs(x["pts"]))[:3]
    for L in big:
        L["headlines"] = near(news, L["from"], L["to"], before_min=30, k=3)
    lines = []
    lines.append(f"NIFTY closed at {c:,.0f}, {tot:+,.0f} points ({tot / prev * 100:+.2f}%)." if prev else f"NIFTY closed at {c:,.0f}.")
    if gap is not None:
        share = abs(gap) / (abs(gap) + abs(ses)) * 100 if abs(gap) + abs(ses) else 0
        lines.append(f"It opened {gap:+,.0f} from yesterday's close and then moved {ses:+,.0f} from 09:15 to the close: "
                     f"{'most of the day was decided overnight' if share >= 60 else 'most of the day happened in the session' if share <= 40 else 'the gap and the session counted about equally'}. "
                     f"High {hi_b[2]:,.0f} at {hi_b[0]}, low {lo_b[3]:,.0f} at {lo_b[0]} (range {hi_b[2] - lo_b[3]:,.0f}"
                     + (f", against a typical ±{sg['sigma_pts']} day" if sg.get("sigma_pts") else "") + ").")
    for L in big[:2]:
        hl = L.get("headlines") or []
        lines.append(f"Biggest swing: {L['from']}-{L['to']} {L['pts']:+,.0f} pts ({L['start']:,.0f} to {L['end']:,.0f})."
                     + (" Headlines around it: " + " | ".join(f"{h['hm']} {h['headline'][:100]}" for h in hl) + "." if hl else " No market headline was published around it: order flow or option hedging."))
    heavy = sorted((m.get("india") or {}).get("heavy") or [], key=lambda h: -abs(h.get("pts") or 0))[:4]
    if heavy:
        lines.append("Points inside NIFTY: " + ", ".join(f"{h['name']} {h['chg_pct']:+.1f}% ({h['pts']:+.0f})" for h in heavy) + ".")
    secs = sorted([s for s in n5.get("sectors") or [] if s.get("pts") is not None], key=lambda s: -abs(s["pts"]))[:3]
    if secs:
        lines.append("Sectors: " + ", ".join(f"{s['sector']} {s['pts']:+.0f} pts" for s in secs) + ".")
    br_ = (n5.get("summary") or {})
    if br_.get("seen"):
        lines.append(f"Breadth: {br_.get('up')} of {br_.get('seen')} NIFTY stocks rose ({br_.get('mood', '')}).")
    fx = sorted([f for f in m.get("factors") or [] if f.get("effect_pts") and not f.get("stale")], key=lambda f: -abs(f["effect_pts"]))[:3]
    if fx:
        lines.append("World since yesterday's close: " + ", ".join(f"{f['name']} {f['chg_pct']:+.2f}% ({f['effect_pts']:+.0f} pts by the desk's weights)" for f in fx) + ".")
    vx = m.get("vix") or {}
    if vx.get("last") and vx.get("prev"):
        ch = (vx["last"] / vx["prev"] - 1) * 100
        lines.append(f"India VIX {vx['last']:.1f} ({ch:+.1f}%): traders expect {'bigger' if ch > 3 else 'smaller' if ch < -3 else 'similar'} moves ahead.")
    fii = next((p for p in sm.get("participants") or [] if p.get("who") == "FII"), None)
    if fii and fii.get("series_fut"):
        s = fii["series_fut"]
        lines.append(f"Foreign funds: net {'short' if s[-1] < 0 else 'long'} {abs(s[-1]):,} index futures ({s[-1] - s[-2]:+,} on the last NSE report, {sm.get('day', '')}).")
    if jolts:
        lines.append("Jolts today: " + "; ".join(f"{j['from']}-{j['at']} {j['pts']:+} pts" for j in jolts[:4]) + ".")
    card = score(br, gap, ses, tot)
    if card.get("lines"):
        lines.extend(card["lines"])
    fr = next((r for r in forecast_rows or [] if r.get("name") == "Nifty 50"), None)
    if fr:
        lines.append(f"The desk's 08:45 forecast said {fr['bias']}: {'right' if fr.get('direction_right') else 'wrong'}; the close was {'inside' if fr.get('close_in_range') else 'outside'} its range.")
    return {"day": day, "at": now.strftime("%H:%M"), "prev_close": prev, "open": o, "high": hi_b[2], "t_high": hi_b[0], "low": lo_b[3], "t_low": lo_b[0],
            "close": c, "gap_pts": round(gap, 1) if gap is not None else None, "session_pts": round(ses, 1), "day_pts": round(tot, 1) if tot is not None else None,
            "day_pct": round(tot / prev * 100, 2) if prev and tot is not None else None, "range_pts": round(hi_b[2] - lo_b[3], 1),
            "legs": lg, "big_legs": big, "heavy": heavy, "sectors": secs, "jolts": jolts or [], "scorecard": card, "lines": lines,
            "headline": f"NIFTY {tot:+,.0f} pts ({tot / prev * 100:+.2f}%): gap {gap:+,.0f}, session {ses:+,.0f}" if prev else f"NIFTY closed {c:,.0f}"}


def score(br: dict | None, gap, ses, tot) -> dict:
    """Which of the morning's signs were right today (gap and full day), and the two leans."""
    if not br or gap is None:
        return {}
    rows = []
    for s in br.get("signs") or []:
        if s["dir"]:
            rows.append({"key": s["key"], "dir": s["dir"], "gap_right": s["dir"] * gap > 0, "day_right": s["dir"] * tot > 0, "session_right": s["dir"] * ses > 0})
    lg, ld = br.get("lean_gap") or {}, br.get("lean_day") or {}
    dmap = {"UP": 1, "DOWN": -1}
    out = {"signs": rows, "lean_gap": None, "lean_day": None, "lines": []}
    if lg.get("direction") in dmap:
        out["lean_gap"] = dmap[lg["direction"]] * gap > 0
    if ld.get("direction") in dmap:
        out["lean_day"] = dmap[ld["direction"]] * tot > 0
    parts = []
    if out["lean_gap"] is not None:
        parts.append(f"gap lean {lg['direction'].lower()}: {'right' if out['lean_gap'] else 'wrong'}")
    if out["lean_day"] is not None:
        parts.append(f"day lean {ld['direction'].lower()}: {'right' if out['lean_day'] else 'wrong'}")
    if rows:
        parts.append(f"{sum(r['day_right'] for r in rows)} of {len(rows)} signs had the day's direction")
    if parts:
        out["lines"].append("This morning's signs: " + "; ".join(parts) + ".")
    return out


# ---------------------------------------------------------------- the live record
def ledger_add(hist: list[dict], br: dict | None, rv: dict) -> list[dict]:
    if not br or rv.get("gap_pts") is None:
        return hist
    sc = rv.get("scorecard") or {}
    row = {"day": rv["day"], "gap": rv["gap_pts"], "session": rv["session_pts"], "day_pts": rv["day_pts"], "day_pct": rv.get("day_pct"),
           "big": abs(rv.get("day_pct") or 0) >= 1.0, "sigma_pts": (br.get("size") or {}).get("sigma_pts"), "range_pts": rv.get("range_pts"),
           "signs": {s["key"]: s["dir"] for s in br.get("signs") or [] if s["dir"]}, "lean_gap": (br.get("lean_gap") or {}).get("direction"),
           "lean_day": (br.get("lean_day") or {}).get("direction"), "lean_gap_right": sc.get("lean_gap"), "lean_day_right": sc.get("lean_day"),
           "big_odds": (br.get("size") or {}).get("big_day_odds_pct"), "headline": rv.get("headline")}
    return ([h for h in hist if h.get("day") != row["day"]] + [row])[-500:]


def ledger_stats(hist: list[dict], model: dict | None = None) -> dict:
    """Live record of each sign and lean since the analyst started, next to its 2022-2026 record."""
    sig = {}
    for h in hist:
        for k, d in (h.get("signs") or {}).items():
            s = sig.setdefault(k, {"days": 0, "gap": 0, "day": 0, "session": 0})
            s["days"] += 1
            s["gap"] += d * (h.get("gap") or 0) > 0
            s["day"] += d * (h.get("day_pts") or 0) > 0
            s["session"] += d * (h.get("session") or 0) > 0
    rows = []
    for k, s in sig.items():
        m = ((model or {}).get("signals") or {}).get(k) or {}
        rows.append({"key": k, "label": m.get("label", k), "days": s["days"], "gap_right_pct": round(s["gap"] / s["days"] * 100), "day_right_pct": round(s["day"] / s["days"] * 100),
                     "session_right_pct": round(s["session"] / s["days"] * 100), "hist_day_pct": (m.get("day") or {}).get("right_pct"), "hist_gap_pct": (m.get("gap") or {}).get("right_pct")})
    lgs = [h["lean_gap_right"] for h in hist if h.get("lean_gap_right") is not None]
    lds = [h["lean_day_right"] for h in hist if h.get("lean_day_right") is not None]
    sz = [h for h in hist if h.get("sigma_pts") and h.get("day_pts") is not None]
    return {"days": len(hist), "signs": sorted(rows, key=lambda r: -r["days"]),
            "lean_gap": {"days": len(lgs), "right": sum(lgs)}, "lean_day": {"days": len(lds), "right": sum(lds)},
            "inside_sigma_pct": round(sum(abs(h["day_pts"]) <= h["sigma_pts"] for h in sz) / len(sz) * 100) if sz else None,
            "big_days": sum(1 for h in hist if h.get("big"))}


def brief_text(br: dict) -> tuple[str, str]:
    return f"Before the open: {br['headline']}", "\n".join(br["lines"])[:3000]


def review_text(rv: dict) -> tuple[str, str]:
    return f"Why NIFTY moved: {rv['headline']}", "\n".join(rv.get("lines") or [])[:3500]
