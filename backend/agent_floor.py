"""The trading floor: one agent per job, each watching one thing all session and handing its read to the desk every minute (every
15 seconds on close-watch days). Paper only: no agent places an order, and the desk's only call stays your rule (backend/flow_agent.py).

  Stock agents (10)    one per heaviest NIFTY stock: buyers or sellers in control of THAT stock (day change, VWAP, last hour's trades,
                       order book)
  Order-book analyst   the ten together, weighted (backend/order_books.py): buyers in control, sellers in control, or mixed
  Volume agent         the ten's traded volume in the last 5 minutes against their 5-minute average today, and how much of it was buying
  News agent           big scheduled events today, market headlines of the last 30 minutes, the macro desk's caution
  Gamma agent          expiry day or the day before; how many rupees the at-the-money option moves for 50 NIFTY points
  Strategist           your rule's call, whether the order books and the stock agents agree, and an exit watch on your open NIFTY
                       options when control flips against them

The watch level: CLOSE WATCH on expiry day, the day before it, a big event day, a market headline in the last 30 minutes, a volume
surge (2x+), or VIX up 5%+; otherwise NORMAL. On close watch the engine re-reads the order books every 15 seconds instead of every minute.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta

SURGE = 2.0
VIX_JUMP = 5.0
NEWS_MIN = 30


def _sg(x: float | None) -> int:
    return 0 if x is None else (x > 0) - (x < 0)


# ----------------------------------------------------------------------------------------------------------------- the stock agents
def stock_agent(s: dict, w: float) -> dict:
    """One heaviest stock: four votes (day change, VWAP, last hour's trades beyond +/-0.10, order book beyond +/-0.05)."""
    votes = {"day": _sg(s.get("chg")), "vwap": 1 if s.get("above_vwap") else -1 if s.get("below_vwap") else 0,
             "trades": _sg(s["press"]) if s.get("press") is not None and abs(s["press"]) >= 0.10 else 0,
             "book": _sg(s["book"]) if s.get("book") is not None and abs(s["book"]) >= 0.05 else 0}
    net = sum(votes.values())
    side = 1 if net >= 2 and votes["day"] > 0 and votes["vwap"] > 0 else -1 if net <= -2 and votes["day"] < 0 and votes["vwap"] < 0 else 0
    bits = [f"{s.get('chg', 0):+.2f}%", "above VWAP" if votes["vwap"] > 0 else "below VWAP" if votes["vwap"] < 0 else "at VWAP"]
    if votes["trades"]:
        bits.append("buyers last hour" if votes["trades"] > 0 else "sellers last hour")
    if votes["book"]:
        bits.append("more bids" if votes["book"] > 0 else "more offers")
    return {"sym": s["sym"], "w": w, "side": side, "verdict": "BUYERS" if side > 0 else "SELLERS" if side < 0 else "MIXED",
            "votes": votes, "text": ", ".join(bits)}


# ----------------------------------------------------------------------------------------------------------------- volume, news, gamma
def volume_agent(bars: dict, syms) -> dict:
    """bars: {sym: [[HH:MM, o, h, l, c, v], ...]} finished minutes. Ratio of the last 5 minutes to the day's 5-minute average
    (from 09:30, so the opening burst does not set the bar), and the share of that volume in minutes that closed up."""
    v5 = up5 = base = n = 0.0
    for s in syms:
        bs = bars.get(s) or []
        if len(bs) < 20:
            continue
        last = bs[-5:]
        v5 += sum(b[5] for b in last)
        up5 += sum(b[5] for b in last if b[4] > b[1])
        day = [b for b in bs[:-5] if b[0] >= "09:30"] or bs[:-5]
        base += sum(b[5] for b in day) / max(len(day), 1) * 5
        n += 1
    if n < 5 or not base:
        return {"ratio": None, "buy_share": None, "verdict": "WAITING", "text": "needs 20 minutes of trading"}
    r, bsh = v5 / base, (up5 / v5 if v5 else 0.5)
    verdict = "SURGE" if r >= SURGE else "QUIET" if r < 0.6 else "NORMAL"
    lean = "mostly buying" if bsh >= 0.6 else "mostly selling" if bsh <= 0.4 else "two-way"
    return {"ratio": round(r, 2), "buy_share": round(bsh, 2), "verdict": verdict, "side": (1 if bsh >= 0.6 else -1 if bsh <= 0.4 else 0) if verdict == "SURGE" else 0,
            "text": f"{r:.1f}x the usual 5-minute volume, {lean}"}


def news_agent(now: datetime, events: list | None, pulse: dict | None, caution: dict | None) -> dict:
    """Big scheduled events today; market-moving headlines in the last 30 minutes (the news desk's scored signals); macro caution."""
    today = now.date().isoformat()
    ev = [e for e in events or [] if e.get("hits_day") == today or e.get("status") in ("today", "just out")]
    cut = now.timestamp() - NEWS_MIN * 60
    fresh = [s for s in (pulse or {}).get("signals") or [] if float(s.get("ts") or 0) >= cut and abs(float(s.get("score") or 0)) >= 2]
    cz = (caution or {}).get("level")
    level = "HIGH" if ev or len(fresh) >= 2 else "WATCH" if fresh or cz in ("WATCH", "HIGH", "ALERT") else "QUIET"
    head = (ev[0].get("title") if ev else None) or (fresh[0].get("headline") if fresh else None) or ((caution or {}).get("headlines") or [None])[0]
    text = (f"big day: {ev[0].get('title')}" if ev else f"{len(fresh)} market headline(s) in {NEWS_MIN} min" if fresh else "no big event or fresh headline")
    tone = sum(1 if s.get("tone") == "positive" else -1 if s.get("tone") == "negative" else 0 for s in fresh)
    return {"level": level, "events": [e.get("title") for e in ev][:3], "fresh": len(fresh), "tone": tone, "headline": head, "text": text}


def _ncdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def gamma_agent(now: datetime, chain: dict | None) -> dict:
    """Expiry day or the day before; the at-the-money call's value change for a 50-point NIFTY move (Black-Scholes on its own IV)."""
    ch = chain or {}
    exp, atm, spot = ch.get("expiry"), ch.get("atm"), ch.get("spot")
    if not (exp and atm and spot):
        return {"expiry_day": False, "day_before": False, "text": "waiting for the option chain", "per_50": None}
    d0, de = now.date(), date.fromisoformat(exp)
    nxt = d0 + timedelta(days=1)
    while nxt.weekday() >= 5:
        nxt += timedelta(days=1)
    row = next((r for r in ch.get("rows") or [] if float(r["k"]) == float(atm)), {})
    ce = row.get("ce") or {}
    iv = float(ce.get("iv") or 0) / 100
    today_left = max(0.0, min(375.0, (now.replace(hour=15, minute=30, second=0, microsecond=0) - now).total_seconds() / 60))
    if d0 >= de:
        trade_min = max(1.0, today_left)
    else:                                                  # the rest of today, the full sessions in between, and expiry day itself
        between = sum(1 for i in range(1, (de - d0).days) if (d0 + timedelta(days=i)).weekday() < 5)
        trade_min = today_left + 375.0 * (between + 1)
    out = {"expiry_day": d0 == de, "day_before": nxt == de, "expiry": exp, "atm": atm, "iv": round(iv * 100, 1) if iv else None}
    if iv > 0:
        S, K, T = float(spot), float(atm), trade_min / 375 / 252
        v = iv * math.sqrt(T)
        d1 = (math.log(S / K) + v * v / 2) / v
        delta, gamma = _ncdf(d1), math.exp(-d1 * d1 / 2) / math.sqrt(2 * math.pi) / (S * v)
        per50 = delta * 50 + 0.5 * gamma * 2500
        px = float(ce.get("ask") or ce.get("ltp") or 0)
        out.update(per_50=round(per50, 1), delta=round(delta, 2), gamma=round(gamma, 5), atm_px=px,
                   pct_50=round(100 * per50 / px) if px else None)
    tag = "EXPIRY DAY" if out["expiry_day"] else "DAY BEFORE EXPIRY" if out["day_before"] else f"expiry {exp}"
    out["text"] = tag + (f": the at-the-money call moves about Rs {out['per_50']:.0f} ({out['pct_50']}%) for 50 points" if out.get("per_50") and out.get("pct_50") else "")
    return out


# ----------------------------------------------------------------------------------------------------------------- the strategist
def your_options(broker: dict | None, audit: dict | None) -> list[dict]:
    """Your open NIFTY options: broker.json's open positions, else the audit trail's open contracts."""
    out = []
    for r in (broker or {}).get("open") or []:
        try:
            q = float(r.get("qty") or 0)
        except (TypeError, ValueError):
            q = 0
        if r.get("symbol") == "NIFTY" and r.get("kind") in ("CE", "PE") and q:
            out.append({"name": f"NIFTY {float(r.get('strike') or 0):.0f} {r['kind']}", "kind": r["kind"], "qty": q})
    if not out:
        for c in (audit or {}).get("contracts") or []:
            if c.get("status") == "OPEN" and c.get("kind") in ("CE", "PE") and c.get("open_qty"):
                out.append({"name": c.get("name"), "kind": c["kind"], "qty": c["open_qty"]})
    return out


def strategist(R: dict, stocks: list[dict], rule: dict | None, mine: list[dict], buy: bool = True) -> dict:
    """Your rule's call (unchanged), whether the books and the stock agents agree, and the exit watch on your options. buy: the one trade says BUY
    on this side now; without it the word is the side only, so no screen says BUY while the plan card says wait."""
    W = sum(s["w"] for s in stocks) or 1
    buy_w, sell_w = sum(s["w"] for s in stocks if s["side"] > 0) / W, sum(s["w"] for s in stocks if s["side"] < 0) / W
    rule = rule or {}
    rd = 1 if rule.get("direction") == "UP" else -1 if rule.get("direction") == "DOWN" else 0
    fired = bool(rule.get("fire"))
    book = R.get("side") or 0
    if fired and rd:
        agree = "the order books agree" if book == rd else "the order books disagree" if book == -rd else "the order books are mixed"
        call = (("BUY " if buy else "") + ("CALLS" if rd > 0 else "PUTS") + ("" if buy else " side, no BUY yet")) + " · " + agree
    else:
        call = "NO TRADE" + (f" · order books: {R.get('verdict', '').lower()}" if R.get("verdict") else "")
    exits = []
    for o in mine:
        against = -1 if o["kind"] == "CE" else 1
        if book == against or (sell_w if against < 0 else buy_w) >= 0.6:
            who = "sellers" if against < 0 else "buyers"
            exits.append({"name": o["name"], "text": f"{who} in control against your {o['name']}: a warning, the coach decides the sale", "why": R.get("why")})
    return {"call": call, "rule": rule.get("direction") if fired else "NONE", "book": book, "buy_w": round(buy_w, 3), "sell_w": round(sell_w, 3),
            "exit_watch": exits, "holding": [o["name"] for o in mine]}


# ----------------------------------------------------------------------------------------------------------------- the floor
def build(now: datetime, R: dict, heavy: list[tuple[str, float]], bars: dict, chain: dict | None, events: list | None, pulse: dict | None,
          macro: dict | None, rule: dict | None, broker: dict | None, audit: dict | None, vix_chg: float | None = None, buy: bool = True) -> dict:
    wt = dict(heavy)
    stocks = [stock_agent(s, wt.get(s["sym"], 0.0)) for s in R.get("stocks") or []]
    vol = volume_agent(bars, [s for s, _ in heavy])
    news = news_agent(now, events, pulse, (macro or {}).get("caution"))
    gam = gamma_agent(now, chain)
    st = strategist(R, stocks, rule, your_options(broker, audit), buy)
    why = []
    if gam.get("expiry_day"):
        why.append("expiry day")
    elif gam.get("day_before"):
        why.append("the day before expiry")
    if news["events"]:
        why.append("big event: " + news["events"][0])
    if news["fresh"]:
        why.append(f"{news['fresh']} market headline(s) in {NEWS_MIN} min")
    if vol.get("verdict") == "SURGE":
        why.append(f"volume {vol['ratio']:.1f}x")
    if vix_chg is not None and vix_chg >= VIX_JUMP:
        why.append(f"VIX +{vix_chg:.1f}%")
    level = "CLOSE WATCH" if why else "NORMAL"
    nb, ns = sum(s["side"] > 0 for s in stocks), sum(s["side"] < 0 for s in stocks)
    agents = [
        {"id": "stocks", "name": "Stock agents", "watches": "each of the 10 heaviest", "tone": 1 if nb >= 6 else -1 if ns >= 6 else 0,
         "verdict": f"{nb} buyers · {ns} sellers", "text": f"{st['buy_w']:.0%} of their weight with buyers, {st['sell_w']:.0%} with sellers"},
        {"id": "book", "name": "Order-book analyst", "watches": "the ten together", "tone": R.get("side") or 0,
         "verdict": R.get("verdict") or "NO DATA", "text": (R.get("why") or "") + (f" · book {R['book_says']}" if R.get("book_says") else "")},
        {"id": "volume", "name": "Volume agent", "watches": "traded volume", "tone": vol.get("side", 0), "verdict": vol["verdict"], "text": vol["text"]},
        {"id": "news", "name": "News agent", "watches": "events and headlines", "tone": _sg(news["tone"]) if news["fresh"] else 0,
         "verdict": news["level"], "text": news["text"], "headline": news["headline"]},
        {"id": "gamma", "name": "Gamma agent", "watches": "expiry and option speed", "tone": 0,
         "verdict": "EXPIRY" if gam.get("expiry_day") else "DAY BEFORE" if gam.get("day_before") else "NORMAL", "text": gam["text"]},
        {"id": "strategist", "name": "Strategist", "watches": "your rule + the floor", "tone": 1 if st["rule"] == "UP" else -1 if st["rule"] == "DOWN" else 0,
         "verdict": st["call"].split(" · ")[0], "text": st["call"] + (f" · EXIT WATCH: {st['exit_watch'][0]['name']}" if st["exit_watch"] else "")},
    ]
    return {"at": now.strftime("%H:%M:%S"), "level": {"level": level, "why": why}, "agents": agents, "stocks": stocks,
            "volume": vol, "news": news, "gamma": gam, "strategist": st}
