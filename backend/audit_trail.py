"""Your INDmoney audit trail: every recorded order, matched buy-to-sell (first in, first out) per contract, with the P&L each sale
booked, options left to expire settled at NIFTY's closing price, estimated charges, and the net P&L of each day. Published as
docs/data/audit_trail.json for the Audit page, which groups it by day (collapsible) and filters by day, side and contract.

Inputs are only what the desk recorded (docs/data/real_trades.json, filled orders seen while the engine ran), your live positions
(broker.json) and NIFTY's daily closes. Charges are estimates (Rs 20 an order, STT, exchange and SEBI fees, stamp duty, GST);
your INDmoney contract note is the final word. Reads only: nothing here places or changes an order.
"""
from __future__ import annotations

import glob
import gzip
import os
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
NAME_RE = re.compile(r"(\d{1,2})\s*([A-Za-z]{3})\w*\s+₹?\s*([\d,]+(?:\.\d+)?)\s*(CE|PE|CALL|PUT)", re.I)


def order_charges(side: str, value: float) -> float:
    """One order's charges, the same formula as the exit plan's round trip: Rs 20, exchange 0.03503%, SEBI, STT 0.15% on a sale (since 1 Apr 2026),
    stamp 0.003% on a buy, GST 18% on brokerage and fees."""
    brok, txn, sebi = 20.0, 0.0003503 * value, 0.000001 * value
    return round(brok + txn + sebi + (0.0015 * value if side == "SELL" else 0.00003 * value) + 0.18 * (brok + txn + sebi), 2)


def parse_name(name: str, day: str) -> dict:
    """'NIFTY 15 DEC 25900 PE', 'NIFTY 08 Dec ₹26200 Call' -> expiry (the first such date on or after the order day), strike, kind."""
    m = NAME_RE.search(str(name or ""))
    if not m:
        return {}
    dd, mon, k, kind = int(m.group(1)), MON.get(m.group(2).upper()[:3]), float(m.group(3).replace(",", "")), m.group(4).upper()
    kind = "CE" if kind in ("CE", "CALL") else "PE"
    try:
        d0 = date.fromisoformat(day)
        exp = date(d0.year, mon, dd)
        if exp < d0 - timedelta(days=3):
            exp = date(d0.year + 1, mon, dd)
    except Exception:
        return {"strike": k, "kind": kind}
    return {"expiry": exp.isoformat(), "strike": k, "kind": kind}


def closes_from_db(db_dir: str) -> dict:
    """NIFTY's close for every day in the 1-minute database (the last candle of the day, which is NSE's official close when the
    post-close candle is there)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(db_dir, "nifty50_1m_*.bin.gz"))):
        try:
            import numpy as np
            a = np.frombuffer(gzip.open(f).read(), dtype="<i4").reshape(-1, 5)
        except Exception:
            continue
        loc = (a[:, 0].astype("int64") + 19800) // 86400
        last = np.r_[loc[1:] != loc[:-1], True]
        for d, c in zip(loc[last], a[last, 4]):
            out[datetime.fromtimestamp(int(d) * 86400, timezone.utc).strftime("%Y-%m-%d")] = c / 100.0
    return out


def _idn(o: dict) -> int:
    d = re.sub(r"\D", "", str(o.get("id") or ""))
    return int(d) if d else 0


def _f(x) -> float:
    try:
        return float(str(x).replace(",", ""))
    except Exception:
        return 0.0


def short_name(c: dict, fallback: str) -> str:
    if c.get("strike") is None:
        return fallback
    e = c.get("expiry") or ""
    return f"NIFTY {int(c['strike']):,} {c['kind']}" + (f" · {int(e[8:10])} {'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(e[5:7]) - 1]}" if len(e) == 10 else "")


def build(trades: list, broker: dict | None, exitb: dict | None, closes: dict, now: datetime) -> dict:
    broker, exitb = broker or {}, exitb or {}
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    known = {}                                                           # contract facts by security id: broker, then exit plan
    for p in (exitb.get("positions") or []):
        known.setdefault(str(p.get("security_id")), {"expiry": p.get("expiry"), "strike": p.get("strike"), "kind": p.get("kind"), "ltp": p.get("ltp")})
    live = {}
    for p in (broker.get("open") or []) if broker.get("ok") else []:
        sid = str(p.get("security_id"))
        known[sid] = {"expiry": p.get("expiry"), "strike": p.get("strike"), "kind": p.get("kind"), "ltp": p.get("ltp") if p.get("ltp") is not None else (known.get(sid) or {}).get("ltp")}
        live[sid] = p
    rows = sorted((o for o in trades if _f(o.get("filled") or o.get("qty")) > 0), key=_idn)   # placement order: ids only go up
    lots = defaultdict(list)                                             # sid -> [[signed qty, price]] still open, oldest first
    con = {}
    days = defaultdict(lambda: {"orders": [], "settled": []})
    for o in rows:
        sid, side, q, px, day = str(o.get("security_id") or o.get("name")), str(o.get("side")).upper(), _f(o.get("filled") or o.get("qty")), _f(o.get("price")), o.get("day") or today
        c = con.get(sid)
        if not c:
            k = {**parse_name(o.get("name"), day), **{x: y for x, y in (known.get(sid) or {}).items() if y is not None and x != "ltp"}}
            c = con[sid] = {"sid": sid, "name": short_name(k, o.get("name") or sid), "expiry": k.get("expiry"), "strike": k.get("strike"), "kind": k.get("kind"),
                            "bought": 0, "sold": 0, "buy_rs": 0.0, "sell_rs": 0.0, "pnl_rs": 0.0, "charges_rs": 0.0, "orders": 0}
        sign = 1 if side == "BUY" else -1
        left, pnl, matched = q, 0.0, []
        book = lots[sid]
        while left > 0 and book and (book[0][0] > 0) != (sign > 0):         # this order closes earlier lots on the other side
            lq, lp = book[0]
            m = min(left, abs(lq))
            pnl += (px - lp) * m if lq > 0 else (lp - px) * m
            matched.append({"qty": int(m), "px": lp})
            left -= m
            book[0][0] = lq - m if lq > 0 else lq + m
            if book[0][0] == 0:
                book.pop(0)
        if left > 0:
            book.append([sign * left, px])
        ch = order_charges(side, q * px)
        c["orders"] += 1
        c["charges_rs"] += ch
        c["bought" if side == "BUY" else "sold"] += int(q)
        c["buy_rs" if side == "BUY" else "sell_rs"] += q * px
        c["pnl_rs"] += pnl
        note = ""
        if str(o.get("time") or "") > "15:30":
            note = f"recorded at {str(o.get('time'))[:5]}, after the 15:30 close: possibly an after-market order filled at the next open; check the contract note"
        days[day]["orders"].append({"n": _idn(o), "id": o.get("id"), "time": o.get("time"), "name": c["name"], "sid": sid, "side": side, "qty": int(q), "price": px,
                                    "value_rs": round(q * px), "charges_rs": round(ch, 2), "pnl_rs": round(pnl, 2) if matched else None,
                                    "against": [f"{m['qty']} @ {m['px']:g}" for m in matched], "type": o.get("type"), "note": note})
    # what is left: settled at expiry, or still open
    open_pos = []
    for sid, book in lots.items():
        c = con[sid]
        q = sum(x[0] for x in book)
        if not book or q == 0:
            continue
        exp, K, kind = c.get("expiry"), c.get("strike"), c.get("kind")
        done = exp and (exp < today or (exp == today and hm >= "15:31"))
        if done:
            close = closes.get(exp)
            if close is None or K is None:
                days[exp]["settled"].append({"name": c["name"], "sid": sid, "qty": int(q), "avg": round(sum(abs(x[0]) * x[1] for x in book) / abs(q), 2),
                                             "settle_px": None, "pnl_rs": None, "note": "expired; NIFTY's closing price for that day is not in the database yet"})
                c["status"] = "EXPIRED"
                continue
            iv = max(0.0, close - K) if kind == "CE" else max(0.0, K - close)
            pnl = sum((iv - x[1]) * x[0] for x in book)
            stt = round(0.0015 * iv * abs(q), 2) if iv > 0 and q > 0 else 0.0     # STT on an option exercised in the money
            c["pnl_rs"] += pnl
            c["charges_rs"] += stt
            days[exp]["settled"].append({"name": c["name"], "sid": sid, "qty": int(q), "avg": round(sum(abs(x[0]) * x[1] for x in book) / abs(q), 2),
                                         "settle_px": round(iv, 2), "pnl_rs": round(pnl, 2), "charges_rs": stt, "nifty_close": float(close),
                                         "note": (f"expired worthless: NIFTY closed {close:,.2f}, " + ("below" if kind == "CE" else "above") + f" the {int(K):,} strike")
                                         if iv == 0 else f"settled in the money at {iv:,.2f} (NIFTY closed {close:,.2f}); STT 0.15% on exercise"})
            c["status"] = "EXPIRED"
        else:
            lp = live.get(sid, {})
            ltp = (known.get(sid) or {}).get("ltp")
            avg = sum(abs(x[0]) * x[1] for x in book) / abs(q)
            upnl = (float(ltp) - avg) * q if ltp is not None else None
            open_pos.append({"name": c["name"], "sid": sid, "qty": int(q), "avg": round(avg, 2), "ltp": ltp, "open_pnl_rs": round(upnl, 2) if upnl is not None else None,
                             "in_broker": bool(lp), "expiry": exp})
            c["status"] = "OPEN"
            c["open_qty"], c["open_pnl_rs"] = int(q), round(upnl, 2) if upnl is not None else None
    for c in con.values():
        c.setdefault("status", "CLOSED")
        c["net_rs"] = round(c["pnl_rs"] - c["charges_rs"], 2)
        c["pnl_rs"], c["charges_rs"] = round(c["pnl_rs"], 2), round(c["charges_rs"], 2)
        c["avg_buy"] = round(c["buy_rs"] / c["bought"], 2) if c["bought"] else None
        c["avg_sell"] = round(c["sell_rs"] / c["sold"], 2) if c["sold"] else None
        del c["buy_rs"], c["sell_rs"]
    out_days = []
    for d in sorted(days, reverse=True):
        D = days[d]
        D["orders"].sort(key=lambda x: x.pop("n"))                    # placement order
        gross = sum(x["pnl_rs"] or 0 for x in D["orders"]) + sum(x["pnl_rs"] or 0 for x in D["settled"])
        chg = sum(x["charges_rs"] for x in D["orders"]) + sum(x.get("charges_rs") or 0 for x in D["settled"])
        closing = [x for x in D["orders"] if x["pnl_rs"] is not None] + [x for x in D["settled"] if x["pnl_rs"] is not None]
        out_days.append({"day": d, "orders": D["orders"], "settled": D["settled"], "gross_rs": round(gross, 2), "charges_rs": round(chg, 2),
                         "net_rs": round(gross - chg, 2), "closed": len(closing), "won": sum(1 for x in closing if x["pnl_rs"] > 0),
                         "lost": sum(1 for x in closing if x["pnl_rs"] <= 0)})
    nets = [x["net_rs"] for x in out_days]
    F = broker.get("funds") or {}
    return {"at": now.isoformat(timespec="seconds"), "since": rows[0].get("day") if rows else None, "orders": len(rows), "days": out_days,
            "contracts": sorted(con.values(), key=lambda c: (c["status"] != "OPEN", c.get("expiry") or "", c["name"])), "open": open_pos,
            "totals": {"gross_rs": round(sum(x["gross_rs"] for x in out_days), 2), "charges_rs": round(sum(x["charges_rs"] for x in out_days), 2),
                       "net_rs": round(sum(nets), 2), "open_pnl_rs": round(sum(p["open_pnl_rs"] or 0 for p in open_pos), 2), "days": len(out_days),
                       "green_days": sum(1 for x in nets if x > 0), "red_days": sum(1 for x in nets if x < 0)},
            "broker_today": {"day": today, "realized_rs": F.get("realized_pnl"), "unrealized_rs": F.get("unrealized_pnl"), "charges_rs": F.get("fno_charges")} if broker.get("ok") else None,
            "notes": ["Matched first in, first out per contract. A day's P&L is what that day's sales booked, plus options that expired that day "
                      "(settled at NIFTY's closing price), less that day's estimated charges.",
                      "Only orders the desk saw while it was running are here; a day it was off can be missing. Your INDmoney contract note is the final word."]}
