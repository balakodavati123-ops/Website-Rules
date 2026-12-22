"""The ten heaviest NIFTY stocks, minute by minute: are buyers or sellers in control? And on expiry day, from 12:00 to 14:00, a PAPER-only
watch of the cheap far out-of-the-money NIFTY option on that side (the CEO's gamma-blast idea), recorded so it can be judged.

What is read for each heavyweight (Upstox full quotes, every engine cycle, and its 1-minute candles once a minute):
  - the order book: total quantity waiting to buy vs to sell (the whole book), and the best five bids vs the best five offers;
  - the trades: price vs yesterday's close, price vs today's VWAP, and the last hour's buying pressure (each minute's close location in
    its range, weighted by volume: -1 every minute closed at its low, +1 at its high).
Weighted by NIFTY weight (NSE factsheet, 30 Nov 2026; backend/nifty50.py).

"Buyers in control" is the same rule quant/run_expiry_heavyweights.py tests on 114 past expiry days from the heavyweights' trades:
60%+ of the ten's weight above yesterday's close, 60%+ above VWAP, buying pressure above zero, NIFTY not down 0.05%+ in 15 minutes
(sellers: the mirror). The order-book numbers are shown beside it and RECORDED, not used: no archive we can reach keeps past order books,
so whether the book adds anything is unknown until these daily logs cover enough expiry days (order_books_YYYY-MM-DD.json).

The expiry watch (paper only: nothing is ordered, and no desk buys on it). On expiry day the rule is checked every 5 minutes, as in the
study, and two plays are noted:
  - "first": the first time it fires between 12:00 and 14:00 (the CEO's idea as first tested);
  - "strong_1230": the first STRONG signal (70%+ of the weight, last hour's trades +0.05 or more) between 12:30 and 13:00, the study's best
    window. It was picked after looking at the results, so it is only a lead until these live days confirm or reject it.
Each play notes 1 lot of two options on that side at the ask: the cheap one (out of the money, nearest the money, ask Rs 0.30-10) and the
at-the-money one. It follows their bids: the best multiple reached, when they reached 1.5x/2x/3x/5x/10x/15x, and the value at 15:15.
"""
from __future__ import annotations

from datetime import datetime

import nifty50 as N50

HEAVY = sorted(((s, w) for s, _, _, w, _ in N50.TABLE), key=lambda x: -x[1])[:10]
SYMS = {s for s, _ in HEAVY}
SHARE, CAP, FLOOR = 0.60, 10.0, 0.30
WATCH_FROM, WATCH_TO, WATCH_EXIT = "12:00", "14:00", "15:15"
MULTS = (1.5, 2, 3, 5, 10, 15)
STRONG_SHARE, STRONG_PRESS = 0.70, 0.05
PLAYS = (("first", "first signal, 12:00-14:00", "12:00", "14:00", False),
         ("strong_1230", "first strong signal, 12:30-13:00 (the study's lead)", "12:30", "13:00", True))
LEGS = (("cheap", "cheap: out of the money, Rs 10 or less"), ("atm", "at the money"))


def _imb(a, b) -> float | None:
    a, b = float(a or 0), float(b or 0)
    return (a - b) / (a + b) if a + b > 0 else None


def pressure(bars: list | None, upto: str | None = None) -> float | None:
    """The last 60 finished minutes: sum of close location x volume / volume. bars: [[HH:MM, o, h, l, c, v], ...] oldest first."""
    bs = [b for b in bars or [] if upto is None or b[0] < upto][-60:]
    num = den = 0.0
    for _, o, h, l, c, v in bs:
        if h > l and v:
            num += ((c - l) - (h - c)) / (h - l) * v
            den += v
    return num / den if den else None


def stock(sym: str, q: list | None, book: list | None, bars: list | None, upto: str | None = None) -> dict | None:
    """q: the engine's [price, change %, high, low, volume]; book: [vwap, total buy qty, total sell qty, best-5 bid qty, best-5 ask qty]."""
    if not q:
        return None
    px, ch = float(q[0]), float(q[1])
    vwap, bq, sq, b5, a5 = (list(book or []) + [None] * 5)[:5]
    return {"sym": sym, "px": px, "chg": round(ch, 2), "vwap": round(float(vwap), 2) if vwap else None,
            "above_vwap": bool(vwap) and px > float(vwap), "below_vwap": bool(vwap) and px < float(vwap),
            "book": round(_imb(bq, sq), 3) if _imb(bq, sq) is not None else None, "top5": round(_imb(b5, a5), 3) if _imb(b5, a5) is not None else None,
            "press": round(pressure(bars, upto), 3) if pressure(bars, upto) is not None else None}


def read(qs: dict, books: dict, bars: dict, nifty15_pct: float | None, upto: str | None = None) -> dict:
    """The ten together, weighted; and the rule's verdict."""
    rows = [(w, stock(s, qs.get(s), books.get(s), bars.get(s), upto)) for s, w in HEAVY]
    rs = [(w, r) for w, r in rows if r]
    out = {"stocks": [r for _, r in rs], "n": len(rs)}
    if len(rs) < 8:
        return {**out, "side": 0, "verdict": "NO DATA", "why": "fewer than 8 of the 10 heaviest stocks have prices"}
    W = sum(w for w, _ in rs)

    def wavg(key):
        xs = [(w, r[key]) for w, r in rs if r.get(key) is not None]
        return round(sum(w * x for w, x in xs) / sum(w for w, _ in xs), 3) if xs else None
    up = sum(w for w, r in rs if r["chg"] > 0) / W
    dn = sum(w for w, r in rs if r["chg"] < 0) / W
    av = sum(w for w, r in rs if r["above_vwap"]) / W
    bv = sum(w for w, r in rs if r["below_vwap"]) / W
    pr, bk, t5 = wavg("press"), wavg("book"), wavg("top5")
    n15 = nifty15_pct if nifty15_pct is not None else 0.0
    side = 0
    if up >= SHARE and av >= SHARE and pr is not None and pr > 0 and n15 >= -0.05:
        side = 1
    elif dn >= SHARE and bv >= SHARE and pr is not None and pr < 0 and n15 <= 0.05:
        side = -1
    miss = []
    if not side:
        lean = 1 if up >= dn else -1
        s_up, s_av = (up, av) if lean > 0 else (dn, bv)
        if s_up < SHARE:
            miss.append(f"{s_up:.0%} of the weight {'up' if lean > 0 else 'down'} on the day (needs 60%)")
        if s_av < SHARE:
            miss.append(f"{s_av:.0%} {'above' if lean > 0 else 'below'} VWAP (needs 60%)")
        if pr is None or lean * pr <= 0:
            miss.append(f"the last hour's trades lean {'to sellers' if (pr or 0) < 0 else 'to buyers' if (pr or 0) > 0 else 'nowhere'}")
        if lean * n15 < -0.05:
            miss.append(f"NIFTY {n15:+.2f}% in 15 minutes")
    verdict = "BUYERS IN CONTROL" if side > 0 else "SELLERS IN CONTROL" if side < 0 else "MIXED"
    strong = bool(side) and (up if side > 0 else dn) >= STRONG_SHARE and (av if side > 0 else bv) >= STRONG_SHARE and side * pr >= STRONG_PRESS
    book_says = None if bk is None else "more waiting to buy" if bk > 0.05 else "more waiting to sell" if bk < -0.05 else "even"
    return {**out, "up_w": round(up, 3), "down_w": round(dn, 3), "vwap_w": round(av, 3), "below_w": round(bv, 3), "press": pr, "book": bk, "top5": t5,
            "nifty15": round(n15, 3), "side": side, "strong": strong, "verdict": verdict, "missing": miss,
            "book_says": book_says,
            "why": (f"{(up if side > 0 else dn):.0%} of the ten heaviest stocks' weight {'up' if side > 0 else 'down'} on the day, "
                    f"{(av if side > 0 else bv):.0%} {'above' if side > 0 else 'below'} VWAP, last hour's trades {pr:+.2f}") if side else
                   ("no side: " + "; ".join(miss) if miss else "no side")}


def read50(rows: list[dict], nifty_prev: float | None = None) -> dict:
    """All 50 NIFTY stocks' order books, weighted (added 18 Dec 2026; the ten-stock read above stays the rule's input). rows: the
    engine's snapshot of every NSE stock (symbol, price, chg_pct, vwap, buy_qty, sell_qty, bid5, ask5). book: (buy - sell) / (buy + sell)
    over the whole book, top5 the same at the best five prices; each weighted by index weight. Recorded every minute so it can be
    tested once there are enough days: there is no history of order books to test it on before that, so it is context, not a signal."""
    by = {r.get("symbol"): r for r in rows or []}
    st = []
    for s, _, _, w, _ in N50.TABLE:
        r = by.get(s)
        if not r or not r.get("price"):
            continue
        px, vw = float(r["price"]), float(r.get("vwap") or 0)
        bk, t5 = _imb(r.get("buy_qty"), r.get("sell_qty")), _imb(r.get("bid5"), r.get("ask5"))
        ch = float(r.get("chg_pct") or 0)
        st.append({"sym": s, "w": w, "chg": round(ch, 2), "pts": round(w / 100 * ch / 100 * nifty_prev, 1) if nifty_prev else None,
                   "book": round(bk, 3) if bk is not None else None, "top5": round(t5, 3) if t5 is not None else None,
                   "vwap": 1 if vw and px > vw else -1 if vw and px < vw else 0})
    if len(st) < 40:
        return {"n": len(st)}
    W = sum(x["w"] for x in st)

    def wavg(k):
        xs = [(x["w"], x[k]) for x in st if x[k] is not None]
        return round(sum(w * v for w, v in xs) / sum(w for w, _ in xs), 3) if xs else None
    share = lambda f: round(sum(x["w"] for x in st if f(x)) / W, 3)
    return {"n": len(st), "book": wavg("book"), "top5": wavg("top5"), "buy_w": share(lambda x: (x["book"] or 0) > 0),
            "up_w": share(lambda x: x["chg"] > 0), "vwap_w": share(lambda x: x["vwap"] > 0),
            "pts_up": round(sum(x["pts"] or 0 for x in st if (x["pts"] or 0) > 0), 1), "pts_down": round(sum(x["pts"] or 0 for x in st if (x["pts"] or 0) < 0), 1),
            "stocks": sorted(st, key=lambda x: -x["w"])}


def log_row(hm: str, R: dict, nifty: float | None) -> dict:
    return {"t": hm, "nifty": nifty, **{k: R.get(k) for k in ("up_w", "down_w", "vwap_w", "below_w", "press", "book", "top5", "side", "strong")},
            "s": {r["sym"]: [r["chg"], r["book"], r["top5"], r["press"], int(r["above_vwap"])] for r in R.get("stocks", [])}}


# ----------------------------------------------------------------------------------------------------------------- the expiry watch
def _charges(buy_value: float, sell_value: float) -> float:
    """Rs 20 a side brokerage, exchange, SEBI, STT on the sale, stamp, GST (as quant/src/backtest/costs.py, two orders)."""
    brok, txn, sebi = 40.0, 0.0003503 * (buy_value + sell_value), 0.000001 * (buy_value + sell_value)
    return round(brok + txn + sebi + 0.0015 * sell_value + 0.00003 * buy_value + 0.18 * (brok + txn + sebi), 2)


def pick(chain: dict, side: int, cap: float = CAP) -> dict | None:
    """The out-of-the-money option on `side` nearest the money with an ask between Rs 0.30 and `cap`, from the live chain."""
    atm, kd = chain.get("atm"), ("ce" if side > 0 else "pe")
    if not atm:
        return None
    best = None
    for r in chain.get("rows") or []:
        o, k = r.get(kd) or {}, float(r["k"])
        if side * (k - float(atm)) < 50:
            continue
        ask = float(o.get("ask") or o.get("ltp") or 0)
        if FLOOR <= ask <= cap and (best is None or side * (k - best["strike"]) < 0):
            best = {"strike": k, "kind": kd.upper(), "key": o.get("key"), "ask": ask}
    return best


def pick_atm(chain: dict, side: int) -> dict | None:
    """The at-the-money option on `side`, from the live chain."""
    atm, kd = chain.get("atm"), ("ce" if side > 0 else "pe")
    r = next((r for r in chain.get("rows") or [] if atm and float(r["k"]) == float(atm)), None)
    o = (r or {}).get(kd) or {}
    ask = float(o.get("ask") or o.get("ltp") or 0)
    return {"strike": float(atm), "kind": kd.upper(), "key": o.get("key"), "ask": ask} if r and ask > 0 and o.get("key") else None


def _follow(leg: dict, bid: float | None, hm: str) -> None:
    if bid is None or not leg.get("paid"):
        return
    leg["last_bid"] = bid
    x = bid / leg["paid"]
    leg["best_x"] = round(max(leg.get("best_x") or 1.0, x), 2)
    for m in MULTS:
        if x >= m and str(m) not in leg["hits"]:
            leg["hits"][str(m)] = hm


def _close(leg: dict, hm: str) -> None:
    v, lot = leg.get("last_bid") or 0.0, leg["lot"]
    x2 = "2" in leg["hits"]
    sold2 = round(leg["paid"] * 2, 2) if x2 else v
    leg["closed"] = {"at": hm, "bid": v, "x": round(v / leg["paid"], 2) if leg["paid"] else 0,
                     "held_rs": round((v - leg["paid"]) * lot - _charges(leg["paid"] * lot, v * lot)),
                     "sold_2x_rs": round((sold2 - leg["paid"]) * lot - _charges(leg["paid"] * lot, sold2 * lot))}


def watch_step(W: dict, now: datetime, R: dict, chain: dict, price, lot: int, nifty: float | None) -> dict:
    """W: the watch's state (kept between minutes and days). price(key) -> (bid, ask) for a noted option. Returns W."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if W.get("day") != day:
        for t in (W.get("tickets") or {}).values():
            if t and t.get("day") != day:
                W.setdefault("record", []).append(t)
        W["record"] = (W.get("record") or [])[-120:]
        W.update({"day": day, "tickets": {}})
    W.setdefault("tickets", {})
    expiry = chain.get("expiry")
    W["expiry_today"] = expiry == day
    W["next_expiry"] = expiry
    if not W["expiry_today"]:
        W["status"] = f"not an expiry day: the watch runs from 12:00 to 15:15 on expiry day ({expiry or 'next expiry'})"
        return W
    five = int(hm[3:]) % 5 == 0
    notes, W["waiting"] = [], {}
    for pid, label, t0, t1, want_strong in PLAYS:
        t = W["tickets"].get(pid)
        if t is None:
            if hm < t0:
                notes.append(f"{label}: starts at {t0}")
            elif hm > t1:
                notes.append(f"{label}: no {'strong ' if want_strong else ''}signal, nothing noted")
            elif five and R.get("side") and (R.get("strong") or not want_strong):
                legs = {}
                for lid, _ in LEGS:
                    o = pick(chain, R["side"]) if lid == "cheap" else pick_atm(chain, R["side"])
                    if o:
                        legs[lid] = {**o, "paid": o["ask"], "lot": lot, "cost_rs": round(o["ask"] * lot), "best_x": 1.0, "hits": {}, "last_bid": None, "closed": None}
                if legs:
                    W["tickets"][pid] = t = {"day": day, "play": pid, "at": hm, "side": R["side"], "strong": bool(R.get("strong")), "why": R.get("why"),
                                             "nifty": nifty, "legs": legs}
            else:
                notes.append(f"{label}: watching")
            if W["tickets"].get(pid) is None and notes:
                W["waiting"][pid] = notes[-1]
        if t is not None:
            for leg in t["legs"].values():
                if leg.get("closed"):
                    continue
                bid, _ask = price(leg["key"]) if leg.get("key") else (None, None)
                _follow(leg, bid, hm)
                if hm >= WATCH_EXIT:
                    _close(leg, hm)
            notes.append(f"{label}: " + "; ".join(f"{lg['strike']:.0f} {lg['kind']} at {lg['paid']:.2f}, best {lg['best_x']:.1f}x"
                                                  + (f", 15:15 {lg['closed']['x']:.1f}x" if lg.get("closed") else "") for lg in t["legs"].values()))
    W["status"] = " · ".join(notes) + ("" if R.get("side") else f" · {R.get('why') or ''}")
    return W


def summary(W: dict) -> dict:
    """The watch's record: per play and option, tickets, how many reached each multiple, and the rupees after charges
    if held to 15:15 or sold at 2x (else 15:15). Paper, 1 lot."""
    done = list(W.get("record") or []) + [t for t in (W.get("tickets") or {}).values() if t]
    out = {}
    for pid, label, *_ in PLAYS:
        for lid, lname in LEGS:
            legs = [t["legs"][lid] for t in done if t.get("play") == pid and lid in t.get("legs", {}) and t["legs"][lid].get("closed")]
            out[f"{pid} {lid}"] = {"play": label, "option": lname, "tickets": len(legs),
                                   **{f"reached_{m}x": sum(1 for g in legs if str(m) in g["hits"]) for m in MULTS},
                                   "held_to_1515_rs": sum(g["closed"]["held_rs"] for g in legs),
                                   "sold_2x_else_1515_rs": sum(g["closed"]["sold_2x_rs"] for g in legs)}
    return out
