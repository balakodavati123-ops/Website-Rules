"""NIFTY 50 from the inside: every constituent's move, weight and contribution in index points, grouped by sector, with the day's drivers
(crude, rates, US yields, the rupee) mapped to the stocks they hit, each stock's own headlines, and the near-month future's volume read.

Weights: NSE's NIFTY 50 factsheet of 30 Nov 2026 gives the top ten and the sector totals exactly; the other forty are estimated inside
their sector's total (marked approx). Weights then drift with each stock's price since the previous close, as a free-float index does.
Volume: the index has none, so the near-month NIFTY future's 1-minute volume is used. Relative volume compares the last 15 minutes' share of
today's volume with the usual share of those minutes (docs/models/volume_profile.json, from 496 sessions), so the heavy open and close do
not read as "high". quant/run_volume.py measured what it means: on 2024-26 data heavy volume did NOT make a 15-minute push more likely to
carry on (46% did), so the read is shown as context, not used as a trade filter. Nothing here places an order.
"""
from __future__ import annotations

import re
from datetime import datetime

# (symbol, name, sector, weight %, exact?) — exact = from NSE's factsheet top ten
TABLE = [
    ("HDFCBANK", "HDFC Bank", "Banks & finance", 11.09, True), ("ICICIBANK", "ICICI Bank", "Banks & finance", 9.99, True),
    ("SBIN", "SBI", "Banks & finance", 3.98, True), ("AXISBANK", "Axis Bank", "Banks & finance", 3.31, True), ("KOTAKBANK", "Kotak Bank", "Banks & finance", 3.12, True),
    ("BAJFINANCE", "Bajaj Finance", "Banks & finance", 2.45, False), ("SHRIRAMFIN", "Shriram Finance", "Banks & finance", 1.3, False),
    ("BAJAJFINSV", "Bajaj Finserv", "Banks & finance", 1.05, False), ("JIOFIN", "Jio Financial", "Banks & finance", 1.0, False),
    ("HDFCLIFE", "HDFC Life", "Banks & finance", 0.95, False), ("SBILIFE", "SBI Life", "Banks & finance", 0.94, False),
    ("RELIANCE", "Reliance", "Oil, gas & energy", 7.65, True), ("ONGC", "ONGC", "Oil, gas & energy", 0.85, False), ("COALINDIA", "Coal India", "Oil, gas & energy", 0.65, False),
    ("INFY", "Infosys", "IT", 3.46, True), ("TCS", "TCS", "IT", 2.2, False), ("HCLTECH", "HCL Tech", "IT", 1.25, False), ("TECHM", "Tech Mahindra", "IT", 0.55, False),
    ("WIPRO", "Wipro", "IT", 0.45, False),
    ("M&M", "M&M", "Autos", 2.59, True), ("MARUTI", "Maruti", "Autos", 1.6, False), ("BAJAJ-AUTO", "Bajaj Auto", "Autos", 0.8, False),
    ("EICHERMOT", "Eicher Motors", "Autos", 0.75, False), ("TMPV", "Tata Motors PV", "Autos", 0.67, False),
    ("ITC", "ITC", "FMCG", 2.0, False), ("HINDUNILVR", "HUL", "FMCG", 1.9, False), ("NESTLEIND", "Nestle", "FMCG", 0.8, False), ("TATACONSUM", "Tata Consumer", "FMCG", 0.74, False),
    ("BHARTIARTL", "Bharti Airtel", "Telecom", 5.4, True),
    ("SUNPHARMA", "Sun Pharma", "Healthcare", 1.6, False), ("MAXHEALTH", "Max Healthcare", "Healthcare", 0.8, False), ("CIPLA", "Cipla", "Healthcare", 0.75, False),
    ("DRREDDY", "Dr Reddy's", "Healthcare", 0.7, False), ("APOLLOHOSP", "Apollo Hospitals", "Healthcare", 0.67, False),
    ("LT", "L&T", "Construction & capital goods", 4.07, True), ("BEL", "BEL", "Construction & capital goods", 1.22, False),
    ("TATASTEEL", "Tata Steel", "Metals", 1.25, False), ("HINDALCO", "Hindalco", "Metals", 1.05, False), ("JSWSTEEL", "JSW Steel", "Metals", 0.95, False),
    ("ADANIENT", "Adani Enterprises", "Metals", 0.8, False),
    ("ETERNAL", "Eternal (Zomato)", "Consumer", 1.9, False), ("TRENT", "Trent", "Consumer", 1.3, False), ("TITAN", "Titan", "Consumer", 1.6, False),
    ("ASIANPAINT", "Asian Paints", "Consumer", 0.96, False),
    ("NTPC", "NTPC", "Power", 1.3, False), ("POWERGRID", "Power Grid", "Power", 1.07, False),
    ("ULTRACEMCO", "UltraTech Cement", "Cement", 1.3, False), ("GRASIM", "Grasim", "Cement", 0.97, False),
    ("ADANIPORTS", "Adani Ports", "Transport", 1.2, False), ("INDIGO", "IndiGo", "Transport", 1.06, False),
]
NAME = {s: n for s, n, *_ in TABLE}
SECTOR = {s: sec for s, _, sec, *_ in TABLE}
WEIGHT = {s: w for s, _, _, w, _ in TABLE}
EXACT = {s for s, *_, e in TABLE if e}
ALIAS = {"HDFCBANK": ["hdfc bank"], "ICICIBANK": ["icici bank"], "SBIN": ["sbi", "state bank"], "AXISBANK": ["axis bank"], "KOTAKBANK": ["kotak"],
         "BAJFINANCE": ["bajaj finance"], "SHRIRAMFIN": ["shriram finance"], "BAJAJFINSV": ["bajaj finserv"], "JIOFIN": ["jio financial", "jio finance"],
         "HDFCLIFE": ["hdfc life"], "SBILIFE": ["sbi life"], "RELIANCE": ["reliance industries", "reliance", "ril"], "ONGC": ["ongc"], "COALINDIA": ["coal india"],
         "INFY": ["infosys"], "TCS": ["tcs", "tata consultancy"], "HCLTECH": ["hcl tech", "hcltech"], "TECHM": ["tech mahindra"], "WIPRO": ["wipro"],
         "M&M": ["mahindra & mahindra", "m&m"], "MARUTI": ["maruti"], "BAJAJ-AUTO": ["bajaj auto"], "EICHERMOT": ["eicher", "royal enfield"], "TMPV": ["tata motors"],
         "ITC": ["itc"], "HINDUNILVR": ["hindustan unilever", "hul"], "NESTLEIND": ["nestle"], "TATACONSUM": ["tata consumer"], "BHARTIARTL": ["bharti airtel", "airtel"],
         "SUNPHARMA": ["sun pharma"], "MAXHEALTH": ["max healthcare"], "CIPLA": ["cipla"], "DRREDDY": ["dr reddy"], "APOLLOHOSP": ["apollo hospitals"],
         "LT": ["larsen", "l&t"], "BEL": ["bharat electronics", "bel"], "TATASTEEL": ["tata steel"], "HINDALCO": ["hindalco"], "JSWSTEEL": ["jsw steel"],
         "ADANIENT": ["adani enterprises"], "ETERNAL": ["eternal", "zomato", "blinkit"], "TRENT": ["trent", "zudio"], "TITAN": ["titan"], "ASIANPAINT": ["asian paints"],
         "NTPC": ["ntpc"], "POWERGRID": ["power grid"], "ULTRACEMCO": ["ultratech"], "GRASIM": ["grasim"], "ADANIPORTS": ["adani ports"], "INDIGO": ["indigo", "interglobe"]}
# how each driver usually hits a stock: -1 hurts, +1 helps (sector research and common market practice; context, not a model)
DRIVERS = {
    "crude": ({"INDIGO": -1, "ASIANPAINT": -1, "MARUTI": -1, "M&M": -1, "BAJAJ-AUTO": -1, "EICHERMOT": -1, "TMPV": -1, "ULTRACEMCO": -1, "GRASIM": -1,
               "HINDUNILVR": -1, "NESTLEIND": -1, "TITAN": -1, "ADANIPORTS": -1, "ONGC": 1, "COALINDIA": 1},
              "Dearer crude: airlines, paints, autos, cement and FMCG pay more for fuel and inputs; ONGC and Coal India gain"),
    "rupee": ({"INFY": 1, "TCS": 1, "HCLTECH": 1, "TECHM": 1, "WIPRO": 1, "SUNPHARMA": 1, "CIPLA": 1, "DRREDDY": 1, "INDIGO": -1, "MARUTI": -1, "BHARTIARTL": -1,
               "HDFCBANK": -1, "ICICIBANK": -1}, "Weaker rupee: exporters (IT, pharma) earn more; importers and the big banks (foreign selling) suffer"),
    "us_yields": ({"INFY": -1, "TCS": -1, "HCLTECH": -1, "TECHM": -1, "WIPRO": -1, "HDFCBANK": -1, "ICICIBANK": -1, "BAJFINANCE": -1},
                  "Higher US yields: foreign funds pull money from emerging markets; IT (US client budgets) and the big banks are sold first"),
    "rates": ({"HDFCBANK": -1, "ICICIBANK": -1, "SBIN": -1, "AXISBANK": -1, "KOTAKBANK": -1, "BAJFINANCE": -1, "SHRIRAMFIN": -1, "BAJAJFINSV": -1,
               "MARUTI": -1, "M&M": -1, "BAJAJ-AUTO": -1}, "Rate-hike fears: banks and lenders (bond losses, slower loans) and autos (dearer loans) fall"),
}
LV = {"crude": ("brent", 1.5), "rupee": ("usdinr", 0.25), "us_yields": ("us10y", 1.0)}


def _news_for(sym: str, rows: list) -> list[dict]:
    pats = [re.compile(r"\b" + re.escape(a) + r"\b", re.I) for a in ALIAS.get(sym, [sym.lower()])]
    out = []
    for n in reversed(rows or []):
        h = str(n.get("headline") or "")
        if any(p.search(h) for p in pats):
            out.append({"time": n.get("time"), "source": n.get("source"), "headline": h[:180], "hint": n.get("hint") or n.get("category") or ""})
            if len(out) >= 3:
                break
    return out


def volume_read(bars: list, profile: dict) -> dict:
    """bars: today's 1-minute futures candles [HH:MM, o, h, l, c, v]; profile: {HH:MM: usual share of the day's volume}."""
    b = [x for x in bars or [] if x and x[5]]
    if len(b) < 20 or not profile:
        return {}
    cum = sum(float(x[5]) for x in b)
    last = b[-15:]
    v15 = sum(float(x[5]) for x in last)
    p_all = sum(profile.get(x[0], 0) for x in b)
    p15 = sum(profile.get(x[0], 0) for x in last)
    if not (cum and p_all and p15):
        return {}
    rv = round((v15 / cum) / (p15 / p_all), 2)
    a, c = float(last[0][1]), float(last[-1][4])
    mv = round((c - a) / a * 100, 2)
    lvl = "heavy" if rv > 1.3 else "thin" if rv < 0.8 else "normal"
    d = "rising" if mv >= 0.1 else "falling" if mv <= -0.1 else "flat"
    txt = (f"NIFTY future {d} {mv:+.2f}% in the last 15 minutes on {lvl} volume ({rv:.1f}x the usual for this time of day)."
           + (" Heavy volume behind a move is common (big pushes nearly always come with it), and in 2024-26 it did not make the move more likely to carry on: context, not a signal."
              if d != "flat" else ""))
    step = max(1, len(b) // 75)
    series = [[x[0], float(x[4]), sum(float(y[5]) for y in b[i:i + step])] for i, x in list(enumerate(b))[::step]]
    return {"rv15": rv, "move15_pct": mv, "level": lvl, "direction": d, "text": txt, "day_volume": int(cum), "series": series,
            "per_min": {x[0]: int(float(x[5])) for x in b}}


def build(now: datetime, qs: dict, nifty_prev: float | None, news: list, factors: list, themes: list, fut_bars: list | None, profile: dict | None) -> dict:
    """qs: {symbol: [price, change %, high, low, volume, open?, ...]} (the engine's real-time snapshot of every NSE stock)."""
    seen = [s for s in WEIGHT if s in qs]
    if not seen:
        return {"at": now.strftime("%H:%M:%S"), "day": now.strftime("%Y-%m-%d"), "stocks": []}
    drift = {s: WEIGHT[s] * (1 + float(qs[s][1]) / 100) / (1 + 0) for s in seen}              # weights drift with today's price move
    tot = sum(drift.values())
    fx = {f.get("key"): f.get("chg_pct") for f in factors or []}
    active = {}
    for k, (fk, th) in LV.items():
        c = fx.get(fk)
        if c is not None and abs(c) >= th:
            active[k] = c
    if any(t.get("key") == "rates" and (t.get("neg") or 0) >= 2 for t in themes or []):
        active["rates"] = 1
    rows = []
    for s in seen:
        q = qs[s]
        px, ch = float(q[0]), float(q[1])
        w = drift[s] / tot * 100
        pts = round(WEIGHT[s] / 100 * ch / 100 * nifty_prev, 1) if nifty_prev else None
        hi, lo = float(q[2] or px), float(q[3] or px)
        dr = []
        for k, sign in active.items():
            e = DRIVERS[k][0].get(s)
            if e:
                hurt = e * (1 if sign > 0 else -1) < 0
                dr.append({"driver": k, "effect": "hurts" if hurt else "helps"})
        rows.append({"sym": s, "name": NAME[s], "sector": SECTOR[s], "w": round(w, 2), "exact": s in EXACT, "px": px, "chg": round(ch, 2), "pts": pts,
                     "hi": hi, "lo": lo, "near": "high" if hi > lo and (px - lo) / (hi - lo) >= 0.9 else "low" if hi > lo and (px - lo) / (hi - lo) <= 0.1 else "",
                     "vol": int(q[4] or 0), "turnover_cr": round(px * float(q[4] or 0) / 1e7, 1), "drivers": dr, "news": _news_for(s, news)})
    up = sum(1 for r in rows if r["chg"] > 0.05)
    dn = sum(1 for r in rows if r["chg"] < -0.05)
    wchg = round(sum(r["w"] * r["chg"] for r in rows) / 100, 2)
    pts = round(sum(r["pts"] or 0 for r in rows), 1)
    sec = {}
    for r in rows:
        x = sec.setdefault(r["sector"], {"sector": r["sector"], "w": 0.0, "pts": 0.0, "up": 0, "n": 0, "wchg": 0.0})
        x["w"] += r["w"]; x["pts"] += r["pts"] or 0; x["n"] += 1; x["up"] += r["chg"] > 0.05; x["wchg"] += r["w"] * r["chg"]
    sectors = sorted(({**x, "w": round(x["w"], 2), "pts": round(x["pts"], 1), "chg": round(x["wchg"] / x["w"], 2) if x["w"] else 0} for x in sec.values()), key=lambda x: -x["w"])
    for x in sectors:
        x.pop("wchg", None)
    mood = ("Broad rally: most stocks are rising" if up >= 35 else "Most stocks rising" if up >= 30 else "Broad sell-off: most stocks are falling" if dn >= 35
            else "Most stocks falling" if dn >= 30 else "Mixed: no clear majority")
    hidden = ""
    if wchg > 0.15 and up < 25:
        hidden = f"NIFTY is up on a few heavyweights while only {up} of {len(rows)} stocks rise: a narrow move, easier to reverse."
    elif wchg < -0.15 and dn < 25:
        hidden = f"NIFTY is down on a few heavyweights while only {dn} of {len(rows)} stocks fall: a narrow move, easier to reverse."
    drivers = []
    for k, c in active.items():
        hit = [r for r in rows if any(d["driver"] == k for d in r["drivers"])]
        if not hit:
            continue
        hurt = [r for r in hit if any(d["driver"] == k and d["effect"] == "hurts" for d in r["drivers"])]
        avg = round(sum(r["chg"] for r in hurt) / len(hurt), 2) if hurt else None
        drivers.append({"driver": k, "move": c if k != "rates" else None, "why": DRIVERS[k][1], "hurt": [r["sym"] for r in hurt], "hurt_avg_chg": avg,
                        "hurt_pts": round(sum(r["pts"] or 0 for r in hurt), 1), "helped": [r["sym"] for r in hit if r not in hurt]})
    lead = sorted(rows, key=lambda r: -(r["pts"] or 0))
    return {"at": now.strftime("%H:%M:%S"), "day": now.strftime("%Y-%m-%d"), "weights_note": "Top ten and sector totals from NSE's factsheet (30 Nov 2026); other weights approximate",
            "summary": {"up": up, "down": dn, "flat": len(rows) - up - dn, "seen": len(rows), "weighted_chg": wchg, "pts": pts, "mood": mood, "narrow": hidden,
                        "leaders": [r["sym"] for r in lead[:5]], "laggards": [r["sym"] for r in lead[::-1][:5]]},
            "sectors": sectors, "drivers": drivers, "stocks": sorted(rows, key=lambda r: -r["w"]), "volume": volume_read(fut_bars or [], profile or {})}
