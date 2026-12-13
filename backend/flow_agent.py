"""Breadth and flow: your rule for buying NIFTY calls and puts, read from inside the index and from the option chain.

Your rule (CEO, 11 Dec 2026): when most of the big index stocks are rising and the option money is bullish, buy NIFTY calls; when most
are falling and the option money is bearish, buy puts. Nothing else triggers a buy.

Inputs, both published by the engine every minute:
  nifty50.json    the 50 stocks: each one's index weight and its change today (backend/nifty50.py), and the NIFTY future's last 15 minutes
  fno_chain.json  the live weekly option chain: per strike and side, price now and at yesterday's close, and today's change in open interest

The read (the same arithmetic runs in the browser, docs/flow.js; tests/test_flow_agent.py checks they agree):
  breadth   the share of NIFTY's weight in rising stocks, and how many of the 10 heaviest are rising
  flow      within 300 points of spot, two measures that do not depend on which way prices moved, averaged (each -1 to +1):
              writers  (put OI added - call OI added today) / (the two added together): sellers add puts below a market they
                       expect to hold up and calls above one they expect to stall, so more fresh puts than calls reads bullish
              volume   (call volume - put volume) / (the two together): where the day's trading is
            The textbook "build-up" labels (long build-up, short covering ...) are shown for context only: they classify by the option's
            price change, and on a day NIFTY rises every call price is up and every put price down, so they only repeat NIFTY's own move.
  now       the NIFTY future's move in the last 15 minutes must not be running against the call

BUY CALL when at least 60% of the weight is rising, 6 or more of the 10 heaviest are rising, the flow score is +0.20 or more and the
future is not falling right now (15-minute move above -0.10%). BUY PUT is the mirror. These thresholds were set by hand, not fitted.
How it has done is measured live from 11 Dec 2026 on real option prices (backend/trade_call.py: flow_track). Nothing here places an order.
"""
from __future__ import annotations

from datetime import datetime

RULE_LEADS = True               # CEO, 13 Dec 2026: every desk that buys NIFTY options follows this rule. False gives the desks back their own signals.
OPEN_FROM, OPEN_TO = "09:15", "15:30"
ENTRY_FROM, ENTRY_TO = "09:45", "14:45"     # the same buying hours as the one trade (backend/trade_call.py)
W_MIN, TOP_MIN, FLOW_MIN, M15_MAX_AGAINST = 60.0, 6, 0.20, 0.10
BAND = 300                      # points either side of spot for the option flow
STRONG_W, STRONG_FLOW = 70.0, 0.50


def breadth(n50: dict | None) -> dict | None:
    st = [s for s in (n50 or {}).get("stocks") or [] if s.get("w") is not None and s.get("chg") is not None]
    if len(st) < 40:
        return None
    tot = sum(float(s["w"]) for s in st) or 1.0
    up = [s for s in st if float(s["chg"]) > 0]
    dn = [s for s in st if float(s["chg"]) < 0]
    top = sorted(st, key=lambda s: -float(s["w"]))[:10]
    return {"w_up": round(100 * sum(float(s["w"]) for s in up) / tot, 1), "w_down": round(100 * sum(float(s["w"]) for s in dn) / tot, 1),
            "up": len(up), "down": len(dn), "seen": len(st),
            "top10_up": sum(1 for s in top if float(s["chg"]) > 0), "top10_down": sum(1 for s in top if float(s["chg"]) < 0),
            "top10": [{"sym": s.get("sym"), "w": s["w"], "chg": s["chg"], "pts": s.get("pts")} for s in top],
            "pts": round(sum(float(s.get("pts") or 0) for s in st), 1)}


def _kind(doi: float, ltp: float, cp: float) -> str | None:
    if not doi or not ltp or not cp or ltp == cp:
        return None
    if doi > 0:
        return "long build-up" if ltp > cp else "short build-up"
    return "short covering" if ltp > cp else "long unwinding"


def _m(x: float) -> str:
    """OI in units (NIFTY lot 65) as millions with a sign."""
    return f"{x / 1e6:+.1f}M"


def flow(chain: dict | None, band: float = BAND) -> dict | None:
    rows = (chain or {}).get("rows") or []
    spot = float((chain or {}).get("spot") or 0)
    if not rows or not spot:
        return None
    add = {"CE": 0.0, "PE": 0.0}
    gross = {"CE": 0.0, "PE": 0.0}
    vol = {"CE": 0.0, "PE": 0.0}
    by = {}
    for r in rows:
        if abs(float(r.get("k") or 0) - spot) > band:
            continue
        for side in ("CE", "PE"):
            o = r.get(side.lower()) or {}
            d = float(o.get("doi") or 0)
            add[side] += d
            gross[side] += abs(d)
            vol[side] += float(o.get("vol") or 0)
            k = _kind(d, float(o.get("ltp") or 0), float(o.get("cp") or 0))
            if k:
                by[f"{side} {k}"] = by.get(f"{side} {k}", 0.0) + abs(d)
    den = abs(add["PE"]) + abs(add["CE"])
    vden = vol["CE"] + vol["PE"]
    if not den or not vden:
        return None
    writers = (add["PE"] - add["CE"]) / den
    volume = (vol["CE"] - vol["PE"]) / vden
    return {"score": round((writers + volume) / 2, 3), "writers": round(writers, 3), "volume": round(volume, 3),
            "put_oi_added": round(add["PE"]), "call_oi_added": round(add["CE"]),
            "put_call_volume": round(vol["PE"] / vol["CE"], 2) if vol["CE"] else None,
            "buildup": {k: round(v) for k, v in sorted(by.items(), key=lambda x: -x[1])}, "band": band}


def read(n50: dict | None, chain: dict | None) -> dict:
    """The rule's verdict now: {fire, direction, strength, why, missing, breadth, flow, m15}."""
    b, f = breadth(n50), flow(chain)
    m15 = ((n50 or {}).get("volume") or {}).get("move15_pct")
    m15 = float(m15) if m15 is not None else None
    out = {"fire": False, "direction": "NONE", "strength": "none", "breadth": b, "flow": f, "m15": m15, "missing": [],
           "rule": f"{W_MIN:.0f}% of the weight and {TOP_MIN} of the 10 heaviest one way, option flow {FLOW_MIN:+.2f} or stronger that way, the future not running against it in the last 15 minutes"}
    if not b or not f:
        out["why"] = "Waiting for the 50 stocks and the option chain."
        out["missing"] = ["data"]
        return out
    lean = "UP" if b["w_up"] >= b["w_down"] else "DOWN"
    s = 1 if lean == "UP" else -1
    w = b["w_up"] if lean == "UP" else b["w_down"]
    t10 = b["top10_up"] if lean == "UP" else b["top10_down"]
    miss = []
    if w < W_MIN:
        miss.append(f"only {w:.0f}% of NIFTY's weight is {'rising' if lean == 'UP' else 'falling'} (needs {W_MIN:.0f}%)")
    if t10 < TOP_MIN:
        miss.append(f"only {t10} of the 10 heaviest are {'rising' if lean == 'UP' else 'falling'} (needs {TOP_MIN})")
    if s * f["score"] < FLOW_MIN:
        miss.append(f"the option flow is {f['score']:+.2f} (needs {s * FLOW_MIN:+.2f} or {'more' if s > 0 else 'less'})")
    if m15 is not None and s * m15 < -M15_MAX_AGAINST:
        miss.append(f"the future is {'falling' if s > 0 else 'rising'} right now ({m15:+.2f}% in 15 minutes)")
    out["lean"] = lean
    pa, ca = f["put_oi_added"], f["call_oi_added"]
    head = (f"{w:.0f}% of NIFTY's weight {'rising' if lean == 'UP' else 'falling'} ({b['up']} up, {b['down']} down), {t10} of the 10 heaviest; "
            f"option flow {f['score']:+.2f}: writers added {_m(pa)} put and {_m(ca)} call open interest (units) today ({f['writers']:+.2f}), "
            f"put/call volume {f['put_call_volume']} ({f['volume']:+.2f})")
    if miss:
        out.update(missing=miss, why=f"No trade: {'; '.join(miss)}. ({head})")
        return out
    strong = w >= STRONG_W and s * f["score"] >= STRONG_FLOW
    out.update(fire=True, direction=lean, strength="strong" if strong else "fired",
               why=f"{'BUY CALLS' if lean == 'UP' else 'BUY PUTS'}: {head}.")
    return out


MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def _dmy(day: str | None) -> str:
    d = str(day or "")
    return f"{int(d[8:10])} {MON[int(d[5:7]) - 1]}" if len(d) >= 10 else d


def session_read(n50: dict | None, chain: dict | None, now: datetime) -> dict:
    """The rule as every desk and every card sees it at `now`. In market hours, on today's data: the live read (state "live").
    Otherwise state "closed" (or "waiting" in market hours with no data for today yet): it never fires, and `last` keeps the
    latest read for reference, so nothing on the dashboard shows a BUY from a market that has shut."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    fresh = (n50 or {}).get("day") == day and (chain or {}).get("day") == day
    hours = now.weekday() < 5 and OPEN_FROM <= hm <= OPEN_TO
    if hours and fresh:
        return {**read(n50, chain), "state": "live"}
    lr = read(n50, chain) if (n50 or {}).get("stocks") and (chain or {}).get("rows") else None
    last = None
    if lr and lr.get("breadth") and lr.get("flow"):
        side = lr["direction"] if lr["fire"] else lr.get("lean")
        last = {"day": (n50 or {}).get("day"), "at": str((n50 or {}).get("at") or "")[:5], "fire": lr["fire"], "direction": lr["direction"], "lean": lr.get("lean"),
                "said": ("calls" if side == "UP" else "puts") if lr["fire"] else "no trade", "why": lr["why"], "breadth": lr["breadth"], "flow": lr["flow"], "m15": lr["m15"]}
    state = "waiting" if hours else "closed"
    why = ("No live data for today yet (a market holiday, or the feeds are late): your rule does not fire without it." if state == "waiting"
           else "Market closed: your rule reads the 50 stocks and the option money again from 09:15 on the next market day.")
    if last:
        why += f" Its last read ({_dmy(last['day'])} {last['at']}) said {last['said']}: nothing is bought on it."
    return {"fire": False, "direction": "NONE", "strength": "none", "state": state, "missing": ["market closed" if state == "closed" else "today's live data"],
            "breadth": None, "flow": None, "m15": None, "last": last, "why": why,
            "rule": f"{W_MIN:.0f}% of the weight and {TOP_MIN} of the 10 heaviest one way, option flow {FLOW_MIN:+.2f} or stronger that way, the future not running against it in the last 15 minutes"}


def side_of(direction: str | None) -> int:
    d = str(direction or "").upper()
    return 1 if d in ("UP", "CE", "CALL", "CALLS") else -1 if d in ("DOWN", "PE", "PUT", "PUTS") else 0


def allows(rule: dict | None, side: int, now: datetime, expiry: str | None = None) -> tuple[bool, str]:
    """May a desk BUY a NIFTY option on `side` (+1 calls, -1 puts) now? Only when your rule has fired that way, in its buying hours
    (09:45-14:45, as the one trade), and not on expiry day. With RULE_LEADS off every desk is free again. Returns (ok, the reason in plain words)."""
    if not RULE_LEADS:
        return True, "your rule is not leading the desks (RULE_LEADS off)"
    hm, want = now.strftime("%H:%M"), "calls" if side > 0 else "puts" if side < 0 else "both sides"
    if not side:
        return False, "your rule buys one side only, calls or puts, when the 50 stocks and the option money agree"
    if expiry and expiry == now.strftime("%Y-%m-%d"):
        return False, "expiry day: your rule's desks buy nothing that expires today"
    if not (ENTRY_FROM <= hm <= ENTRY_TO):
        return False, f"outside your rule's buying hours ({ENTRY_FROM}-{ENTRY_TO})"
    if not rule or not rule.get("fire"):
        return False, f"your rule is not saying {want}" + (f": {'; '.join((rule or {}).get('missing') or [])}" if (rule or {}).get("missing") else "")
    if side_of(rule.get("direction")) != side:
        return False, f"your rule says {'calls' if rule['direction'] == 'UP' else 'puts'}, not {want}"
    return True, f"your rule says {want}"
