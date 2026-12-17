"""Overnight watch: what the NIFTY options you carry overnight are likely worth at the next open.

1. The gap. World markets' moves since NIFTY's 15:30 close (S&P 500 futures, Nikkei, Hang Seng, the rupee, Brent, the dollar index),
   through the model for the nearest check time (docs/models/overnight_gap.json, quant/run_overnight_gap.py). Each check time has its
   tested record and its own range of errors. GIFT Nifty (NSE IX), when it can be read, is shown beside it: its move since 15:30.
2. Your book at the open. Each leg's volatility is read from its closing price (Black-Scholes, time counted in trading sessions with a
   night worth W_NIGHT of a session), then priced at the open: NIFTY moved by the gap, one night's time gone, volatility moved the way
   India VIX moves with NIFTY. Book P&L at the open = what each leg is worth then minus its closing price, times your quantity.
3. The odds. The gap estimate plus each of its tested errors (40 equally likely cases) gives the range and the chance your book is up.

Alerts (only when you carry NIFTY options overnight): an evening read, 06:45, 08:45, a change of 0.4% or more after 06:45, and at
09:08 the open from NSE's pre-open auction. Alerts only: nothing here places an order."""
from __future__ import annotations

import json
import math
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

W_NIGHT = 0.68          # a night's share of a session's variance: NIFTY gap variance / open-to-close variance, 2022-2026
VIX_PER_PCT = -3.96     # India VIX's % change for a 1% NIFTY move (daily closes 2022-2026, correlation -0.60)
SLOTS = (("evening", "20:30"), ("morning", "06:45"), ("final", "08:45"))
CHANGE_PCT = 0.4
GIFT_URL = "https://www.nseix.com/api/derivatives-watch?inst_type1=IDX&inst_type2=STK&type=live"


def load_model(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def _mins(hm: str) -> int:
    """Minutes since NIFTY's 15:30 close, through the night."""
    return (int(hm[:2]) * 60 + int(hm[3:5]) - 930) % 1440


def check_for(model: dict, hm: str) -> str | None:
    """The latest check time at or before hm (the first one in the early evening)."""
    cs = sorted((model or {}).get("checks") or {}, key=_mins)
    if not cs:
        return None
    past = [c for c in cs if _mins(c) <= _mins(hm)]
    return past[-1] if past else cs[0]


def estimate(model: dict, moves: dict, hm: str) -> dict | None:
    """moves: {input key: % move since NIFTY's close}. The gap estimate, its 8-in-10 range, its errors and whether it calls a side."""
    cp = check_for(model, hm)
    if not cp:
        return None
    c = model["checks"][cp]
    miss = [k for k in model.get("inputs") or [] if moves.get(k) is None]
    pct = float(c["intercept"]) + sum(float(w) * float(moves.get(k) or 0) for k, w in c["weights"].items())
    t = c.get("test") or {}
    edge = (t.get("corr") or 0) >= 0.3 and (t.get("direction_hit") or 0) >= 55
    return {"check": cp, "pct": round(pct, 3), "p10": round(pct + float(t.get("p10_pct") or 0), 3), "p90": round(pct + float(t.get("p90_pct") or 0), 3),
            "errors": c.get("errors") or [0.0], "edge": edge, "test": t, "missing": miss}


def gift_parse(js: dict) -> dict | None:
    """GIFT Nifty: the nearest NIFTY index future on NSE IX with a traded price."""
    rows = [r for r in (js or {}).get("data") or [] if str(r.get("INSTRUMENTTYPE") or "") == "FUTIDX" and r.get("SYMBOL") == "NIFTY"
            and float(r.get("LASTPRICE") or 0) > 0]
    if not rows:
        return None

    def exp(r):
        try:
            return datetime.strptime(r["EXPIRYDATE"], "%d-%b-%Y").date()
        except (KeyError, ValueError):
            return date.max
    r = min(rows, key=exp)
    return {"px": float(r["LASTPRICE"]), "expiry": exp(r).isoformat() if exp(r) != date.max else None, "at": r.get("TIMESTMP"),
            "close": float(r["CLOSE"]) if r.get("CLOSE") else None}


def gift_read(timeout: float = 10) -> dict | None:
    req = urllib.request.Request(GIFT_URL, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.nseix.com/"})
    return gift_parse(json.loads(urllib.request.urlopen(req, timeout=timeout).read()))


def trading_day(d: date, holidays: set) -> bool:
    return d.weekday() < 5 and d.isoformat() not in holidays


def next_open(now: datetime, holidays: set) -> date:
    """The trading day whose open comes next (today before 09:15 on a trading day)."""
    d = now.date()
    if now.strftime("%H:%M") >= "09:15" or not trading_day(d, holidays):
        d += timedelta(days=1)
        while not trading_day(d, holidays):
            d += timedelta(days=1)
    return d


def sessions_from(open_day: date, expiry: date, holidays: set) -> int:
    """Trading sessions from open_day to expiry, both included."""
    n, d = 0, open_day
    while d <= expiry and n < 60:
        n += trading_day(d, holidays)
        d += timedelta(days=1)
    return n


def _ncdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs(S: float, K: float, T: float, sig: float, kind: str) -> float:
    if T <= 0 or sig <= 0:
        return max(0.0, S - K) if kind == "CE" else max(0.0, K - S)
    v = sig * math.sqrt(T)
    d1 = (math.log(S / K) + 0.5 * v * v) / v
    d2 = d1 - v
    return S * _ncdf(d1) - K * _ncdf(d2) if kind == "CE" else K * _ncdf(-d2) - S * _ncdf(-d1)


def implied_vol(price: float, S: float, K: float, T: float, kind: str) -> float | None:
    intrinsic = max(0.0, S - K) if kind == "CE" else max(0.0, K - S)
    if price is None or T <= 0 or price <= intrinsic + 0.01:
        return None
    lo, hi = 0.01, 3.0
    if bs(S, K, T, hi, kind) < price:
        return None
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if bs(S, K, T, mid, kind) < price else (lo, mid)
    return (lo + hi) / 2


def leg_value_at_open(leg: dict, spot: float, gap_pct: float, n_sess: int, w: float = W_NIGHT) -> float | None:
    """A leg's price at the open for a gap of gap_pct, from its closing price. None if its volatility can't be read."""
    K, kind, close = float(leg["strike"]), leg["kind"], float(leg["close"])
    s1 = spot * (1 + gap_pct / 100)
    if kind == "FUT":
        return close * (1 + gap_pct / 100)
    t_close, t_open = n_sess * (1 + w) / 252, (n_sess * (1 + w) - w) / 252
    iv = implied_vol(close, spot, K, t_close, kind)
    if iv is None:
        intrinsic = max(0.0, spot - K) if kind == "CE" else max(0.0, K - spot)
        if close > intrinsic + 0.01:
            return None
        return max(0.0, s1 - K) if kind == "CE" else max(0.0, K - s1)      # priced at intrinsic: stays at intrinsic
    return bs(s1, K, t_open, iv * max(0.3, 1 + VIX_PER_PCT * gap_pct / 100), kind)


def book_pnl(legs: list, spot: float, gap_pct: float) -> tuple[float, list]:
    tot, per = 0.0, []
    for g in legs:
        v = leg_value_at_open(g, spot, gap_pct, g["n_sess"])
        if v is None:
            per.append(None)
            continue
        p = (v - float(g["close"])) * float(g["qty"])
        tot += p
        per.append(round(p, 2))
    return round(tot, 2), per


def legs_from(broker: dict, closes: dict, open_day: date, holidays: set) -> tuple[list, list]:
    """Your NIFTY options (and futures) still open after today, with their closing prices. closes: {security_id: price}."""
    legs, skipped = [], []
    for r in (broker or {}).get("open") or []:
        if r.get("symbol") != "NIFTY" or not r.get("qty") or r.get("kind") not in ("CE", "PE", "FUT") or not r.get("expiry"):
            continue
        ex = date.fromisoformat(str(r["expiry"])[:10])
        if ex < open_day:
            continue                                                # expired today: settled, nothing at the open
        cl = closes.get(str(r.get("security_id"))) or r.get("ltp")
        nm = f"{int(float(r.get('strike') or 0))} {r['kind']}" if r["kind"] != "FUT" else "FUT"
        if not cl:
            skipped.append(nm + " (no closing price)")
            continue
        legs.append({"name": nm, "kind": r["kind"], "strike": float(r.get("strike") or 0), "expiry": ex.isoformat(), "qty": float(r["qty"]),
                     "avg": float(r.get("avg") or 0), "close": float(cl), "n_sess": sessions_from(open_day, ex, holidays)})
    return legs, skipped


def view(legs: list, spot: float, est: dict, limit_left: float | None = None) -> dict:
    """The book at the open: likely, 8-in-10 range, chance it is up, each leg, the gap that would hit the day's loss limit."""
    gaps = [est["pct"] + float(e) for e in est["errors"]]
    pnls = sorted(book_pnl(legs, spot, g)[0] for g in gaps)
    likely, per = book_pnl(legs, spot, est["pct"])
    q = lambda p: pnls[min(len(pnls) - 1, max(0, int(round(p * (len(pnls) - 1)))))]
    sens = {f"{g:+.1f}": book_pnl(legs, spot, g)[0] for g in (-1.0, -0.5, 0.0, 0.5, 1.0)}
    out = {"likely_rs": likely, "low_rs": q(0.1), "high_rs": q(0.9), "chance_up": round(sum(p > 0 for p in pnls) / len(pnls) * 100),
           "legs": [{**{k: g[k] for k in ("name", "qty", "close", "expiry")}, "at_open_rs": p,
                     "value_at_open": (round(g["close"] + p / g["qty"], 2) if p is not None and g["qty"] else None)} for g, p in zip(legs, per)],
           "if_gap": sens, "stop_gap": None}
    if limit_left is not None and limit_left > 0:                    # the gap nearest 0 on either side that costs the rest of today's limit
        hits = [g / 20 for g in range(-60, 61) if book_pnl(legs, spot, g / 20)[0] <= -limit_left]
        if hits:
            out["stop_gap"] = min(hits, key=abs)
    return out


def _rs(x) -> str:
    return "?" if x is None else f"{'+' if x >= 0 else '−'}₹{abs(x):,.0f}"


def words(kind: str, est: dict, v: dict, legs: list, gift: dict | None, open_day: date, limit: float) -> tuple[str, str, int, str]:
    """(title, body, priority, tags) for the phone."""
    t = est.get("test") or {}
    when = open_day.strftime("%a %d %b")
    gl = f"GIFT Nifty {gift['pct']:+.2f}% since 15:30." if gift and gift.get("pct") is not None else ""
    worst = min((x for x in v["legs"] if x["at_open_rs"] is not None), key=lambda x: x["at_open_rs"], default=None)
    best = max((x for x in v["legs"] if x["at_open_rs"] is not None), key=lambda x: x["at_open_rs"], default=None)
    lg = " · ".join(s for s in ((f"Hurts most: {worst['name']} ×{worst['qty']:g} {_rs(worst['at_open_rs'])}" if worst and worst["at_open_rs"] < 0 else ""),
                                (f"Helps most: {best['name']} ×{best['qty']:g} {_rs(best['at_open_rs'])}" if best and best["at_open_rs"] > 0 else "")) if s)
    sg = v["if_gap"]
    sens = f"If NIFTY opens −1%: {_rs(sg['-1.0'])} · −0.5%: {_rs(sg['-0.5'])} · +0.5%: {_rs(sg['+0.5'])} · +1%: {_rs(sg['+1.0'])}"
    stop = f"A gap of {v['stop_gap']:+.2f}% would use up the rest of your ₹{limit:,.0f} day limit at the open." if v.get("stop_gap") is not None else ""
    rec = (f"Tested at {est['check']} on {t.get('days')} days ({str(t.get('from', ''))[:7]} to {str(t.get('to', ''))[:7]}): "
           f"the gap's side right {t.get('direction_hit', 0):.0f} in 100 ({t.get('big_hit') or 0:.0f} in 100 when 0.3% or more); off by {t.get('mae_pct', 0):.2f}% on average.")
    if kind == "auction":
        title = f"NIFTY opens {est['pct']:+.2f}% (pre-open auction): your book {_rs(v['likely_rs'])}"
        body = [f"At the open your options are worth about {_rs(v['likely_rs'])} against yesterday's close.", lg, stop.replace("would use up", "uses up") if v.get("stop_gap") is not None and abs(v["stop_gap"]) <= abs(est["pct"]) else "",
                "Your exit plan and the ₹5,000 STOP watch from 09:15. Alert only."]
        return title, "\n".join(x for x in body if x), 4, "sunrise"
    if not est["edge"]:
        title = f"Overnight: your book at the {when} open"
        body = [f"Too early to call the gap: at this hour world markets were right on its side only {t.get('direction_hit', 0):.0f} in 100 times.",
                f"A typical open (8 in 10: {est['p10']:+.2f}% to {est['p90']:+.2f}%) moves your book {_rs(v['low_rs'])} to {_rs(v['high_rs'])}.",
                sens, gl, stop, "Next read at 06:45, then 08:45. Alert only."]
        return title, "\n".join(x for x in body if x), 3, "crescent_moon"
    title = (f"Before the open: NIFTY {est['pct']:+.2f}% likely · your book {_rs(v['likely_rs'])}" if kind == "final"
             else f"Overnight: NIFTY {est['pct']:+.2f}% likely at the open · your book {_rs(v['likely_rs'])}")
    body = [f"8 in 10 opens: {est['p10']:+.2f}% to {est['p90']:+.2f}% → your book {_rs(v['low_rs'])} to {_rs(v['high_rs'])}. Up at the open: {v['chance_up']}% chance.",
            gl, lg, sens, stop, rec, "Alert only: nothing trades before 09:15."]
    pr = 4 if kind == "final" or v["likely_rs"] <= -0.5 * limit else 3
    return title, "\n".join(x for x in body if x), pr, "crescent_moon" if kind != "final" else "sunrise"


def due(st: dict, now: datetime, est: dict, open_day: date) -> str | None:
    """Which alert is due now, if any: evening (20:30-23:00) / morning (06:45) / final (08:45) / change. A missed morning read is
    skipped when the final one is already due, so two alerts never come a minute apart."""
    hm, sent = now.strftime("%H:%M"), st.setdefault("sent", {})
    if now.date() < open_day:
        return "evening" if "evening" not in sent and SLOTS[0][1] <= hm < "23:00" else None
    if hm >= "09:05":
        return None
    due_ = [n for n, at in SLOTS[1:] if at <= hm]
    if due_ and due_[-1] not in sent:
        for n in due_[:-1]:
            sent.setdefault(n, "skipped")
        return due_[-1]
    last = st.get("last_pct")
    if "morning" in sent and "final" not in sent and "change" not in sent and hm < "08:45" and est["edge"] and last is not None and abs(est["pct"] - last) >= CHANGE_PCT:
        return "change"
    return None
