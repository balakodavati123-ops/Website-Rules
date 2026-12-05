"""Event agent: reads market-moving headlines the moment they land, maps each to the stocks it should lift and sink (a playbook), and
signals only when prices CONFIRM the playbook in the first minutes: the "long" basket must beat the "short" basket by a threshold.
Every signal is scored afterwards (basket spread 60 minutes later and at the close), so the agent's record is measured, not claimed.

Why confirmation: on the 10 RBI rate changes since 2022 (quant/run_rbi_sectors.py, Upstox 1-minute candles) "hike -> banks beat lending
companies" held 6 or 7 times out of 10; on 4 Dec 2026 banks led NBFCs by about 1% within 15 minutes and 2.2% by the close. A playbook is
a lean; the first minutes of price say whether today is one of the days it works. Signals are alerts and paper records; nothing here
places an order.
"""
from __future__ import annotations

import re
from datetime import datetime

BANKS = ["HDFCBANK", "ICICIBANK", "SBIN", "AXISBANK", "KOTAKBANK", "INDUSINDBK"]
NBFC = ["BAJFINANCE", "SHRIRAMFIN", "BAJAJFINSV", "CHOLAFIN", "MUTHOOTFIN", "LICHSGFIN"]
IT = ["TCS", "INFY", "HCLTECH", "WIPRO", "TECHM"]
CRUDE_HURT = ["INDIGO", "ASIANPAINT", "BPCL", "HINDPETRO", "IOC"]
CRUDE_HELP = ["ONGC", "OIL", "COALINDIA"]
HIKE = r"\b(hikes?|raises?|increases?|hiked|raised)\b[^.]{0,40}\b(repo|rate|rates|policy rate)\b|\brepo\b[^.]{0,30}\b(hiked|raised|up)\b"
CUT = r"\b(cuts?|lowers?|reduces?|slashed|trims?)\b[^.]{0,40}\b(repo|rate|rates|policy rate)\b|\brepo\b[^.]{0,30}\b(cut|lowered|reduced)\b"
PLAYBOOKS = [
    {"id": "rbi_hike", "index": 1, "name": "RBI rate hike", "rx": HIKE, "need": r"\b(rbi|reserve bank of india|mpc|repo)\b", "long": BANKS, "short": NBFC,
     "why": "A hike lifts banks' lending margins quickly, while lenders that borrow from banks (NBFCs) pay more for funds",
     "buy": "calls on the big banks (HDFC Bank, ICICI Bank, SBI) or a BANKNIFTY ATM call; puts on NBFCs (Bajaj Finance, Shriram Finance)"},
    {"id": "rbi_cut", "index": 1, "name": "RBI rate cut", "rx": CUT, "need": r"\b(rbi|reserve bank of india|mpc|repo)\b", "long": NBFC, "short": BANKS,
     "why": "A cut lowers NBFCs' funding costs at once, while banks' lending margins narrow",
     "buy": "calls on NBFCs (Bajaj Finance, Shriram Finance); puts on banks only if they confirm weakness"},
    {"id": "us_yields", "index": -1, "name": "US yields jump / hawkish Fed", "cat": {"US-RATES"}, "long": BANKS[:2], "short": IT,
     "why": "Higher US yields pull foreign money from emerging markets; IT (US client budgets) is sold first",
     "buy": "puts on IT (TCS, Infosys, HCL Tech)"},
    {"id": "crude_spike", "index": -1, "name": "Crude spike / Gulf shipping attack", "cat": {"ENERGY-UP", "GEOPOLITICS"}, "need": r"\b(crude|oil|brent|tanker|hormuz|vessel|shipping)\b",
     "long": CRUDE_HELP, "short": CRUDE_HURT, "why": "Dearer crude helps producers and hurts airlines, paints and oil marketers",
     "buy": "puts on IndiGo, Asian Paints or the oil marketers; calls on ONGC"},
]
CONFIRM = 0.30          # % by which the long basket must beat the short basket since the headline, within WINDOW minutes
WINDOW = 20


def _m(t: str) -> int:
    return int(t[:2]) * 60 + int(t[3:5])


def _avg(qs: dict, names: list) -> float | None:
    xs = [float(qs[s][1]) for s in names if s in qs]
    return sum(xs) / len(xs) if xs else None


def match(headline: str, category: str | None) -> dict | None:
    h = headline.lower()
    for p in PLAYBOOKS:
        if p.get("need") and not re.search(p["need"], h):
            continue
        if ("rx" in p and re.search(p["rx"], h)) or ("cat" in p and category in p["cat"]):
            return p
    return None


def step(now: datetime, news: list, qs: dict, state: dict) -> list[dict]:
    """news: today's headline rows {time 'DD Mon HH:MM', headline, category}; qs: {symbol: [price, change %, ...]} live.
    state (kept between calls): {day, watch: {pid: {...}}, signals: [...]}. Returns signals that just confirmed (to push now)."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if state.get("day") != day:
        state.clear()
        state.update(day=day, watch={}, signals=[])
    if not ("09:15" <= hm <= "15:10"):
        return []
    today_tag = now.strftime("%d %b")
    for n in news or []:
        t = str(n.get("time") or "")
        if not t.startswith(today_tag):
            continue
        p = match(str(n.get("headline") or ""), n.get("category"))
        if not p or p["id"] in state["watch"]:
            continue
        lo, sh = _avg(qs, p["long"]), _avg(qs, p["short"])
        if lo is None or sh is None:
            continue
        state["watch"][p["id"]] = {"pid": p["id"], "seen": hm, "headline": str(n.get("headline"))[:200], "base": round(lo - sh, 3), "status": "watching"}
    new = []
    for pid, w in state["watch"].items():
        p = next(x for x in PLAYBOOKS if x["id"] == pid)
        lo, sh = _avg(qs, p["long"]), _avg(qs, p["short"])
        if lo is None or sh is None:
            continue
        spread = lo - sh - w["base"]
        w["spread_now"] = round(spread, 2)
        if w["status"] == "watching":
            if spread >= CONFIRM:
                w.update(status="confirmed", at=hm, spread_at_signal=round(spread, 2))
                best_long = sorted((s for s in p["long"] if s in qs), key=lambda s: -float(qs[s][1]))[:3]
                weak_short = sorted((s for s in p["short"] if s in qs), key=lambda s: float(qs[s][1]))[:3]
                sig = {"id": f"{pid}-{hm}", "pid": pid, "index_side": p["index"], "name": p["name"], "at": hm, "headline": w["headline"], "spread": round(spread, 2), "why": p["why"], "buy": p["buy"],
                       "strongest": best_long, "weakest": weak_short,
                       "exit": "Exit when the gap between the two groups gives back a third of its best since the signal, or by 15:15."}
                state["signals"].append(sig)
                new.append(sig)
            elif _m(hm) - _m(w["seen"]) > WINDOW:
                w["status"] = "not confirmed"
        elif w["status"] == "confirmed":
            w["best"] = max(w.get("best", spread), spread)
            if "60m" not in w and _m(hm) - _m(w["at"]) >= 60:
                w["60m"] = round(spread - w["spread_at_signal"], 2)
            w["close"] = round(spread - w["spread_at_signal"], 2)          # updated until the last call of the day
    return new


def text(sig: dict) -> tuple[str, str]:
    return (f"EVENT: {sig['name']} - prices confirm",
            f"{sig['headline']}\nSince the headline the leaders beat the laggards by {sig['spread']:.2f}% ({sig['at']}). {sig['why']}.\n"
            f"Consider: {sig['buy']}. Strongest now: {', '.join(sig['strongest'])}; weakest: {', '.join(sig['weakest'])}.\n{sig['exit']}")
