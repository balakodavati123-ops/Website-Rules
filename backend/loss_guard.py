"""Your daily loss STOP for the INDmoney account (CEO's limit: ₹5,000 a day).

Today's P&L = money booked today (INDmoney realized P&L) - today's estimated charges + how much the open positions moved today
(INDmoney unrealized P&L now, minus what it was at yesterday's close). Positions carried overnight count only for today's move, and a
carried position sold today counts only what it lost or made since yesterday's close.

At 70% of the limit: one warning. At the limit, read on two reads in a row (one bad read never fires it): one STOP alert, "sell
everything you hold and make no new trades today", and every BUY alert from the desks is held back for the rest of the day. A BUY
order filled in INDmoney after the STOP gets its own alert. Alerts only: it never places or cancels an order. Resets the next day.
"""
from __future__ import annotations

import re
from datetime import datetime

LIMIT_RS = 5000.0
WARN_AT = 0.7
OPEN_HM, CLOSE_HM = "09:15", "15:30"
_BUY = re.compile(r"\bbuy\b|\bswitch\b", re.I)
_EXIT = re.compile(r"^\s*(sell|exit|stop|hold|loss)\b", re.I)


def is_buy(title: str) -> bool:
    """A phone alert that asks you to buy something new (a SELL / EXIT / HOLD / STOP alert is never one)."""
    t = str(title or "")
    return bool(_BUY.search(t)) and not _EXIT.search(t)


def _f(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _rs(x: float) -> str:
    return f"{'-' if x < 0 else '+'}₹{abs(x):,.0f}"


def step(st: dict, now: datetime, broker: dict, charges_today: float | None = None, limit: float = LIMIT_RS) -> tuple[dict, list]:
    """One read of your account (about once a minute). st: the saved state ({} the first time). broker: broker.json as the engine
    saves it. charges_today: today's estimated charges from the audit trail. Returns (state, pushes)."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    st = dict(st or {})
    if not broker.get("ok"):
        st["note"] = "INDmoney not read: " + str(broker.get("reason") or "not connected")[:80]
        return st, []
    f = broker.get("funds") or {}
    real, unreal = _f(f.get("realized_pnl")), _f(f.get("unrealized_pnl"))
    if real is None or unreal is None:
        st["note"] = "INDmoney gave no P&L on this read"
        return st, []
    live = OPEN_HM <= hm <= CLOSE_HM
    if st.get("day") != today:                                       # a new day: the last read in yesterday's market is today's starting point
        st = {"day": today, "limit": float(limit), "base": st.get("mkt_unreal"), "base_from": st.get("mkt_at"),
              "mkt_unreal": st.get("mkt_unreal"), "mkt_at": st.get("mkt_at"), "warned": False, "stopped": None, "over": 0,
              "worst": 0.0, "seen_orders": [], "held": []}
    if st.get("base") is None:                                       # no earlier read: counted from this one
        st["base"], st["base_from"] = unreal, now.isoformat(timespec="seconds")
    ch = max(_f(charges_today) or 0.0, _f(f.get("fno_charges")) or 0.0)
    pnl = round(real - ch + (unreal - st["base"]), 2)
    lim = float(st.get("limit") or limit)
    st.update(pnl=pnl, realized=round(real, 2), moved=round(unreal - st["base"], 2), charges=round(ch, 2), at=now.isoformat(timespec="seconds"),
              left=round(lim + pnl, 2), worst=round(min(st.get("worst") or 0.0, pnl), 2))
    if hm >= OPEN_HM:                                               # the day's last read after the open is tomorrow's starting point
        st["mkt_unreal"], st["mkt_at"] = unreal, now.isoformat(timespec="seconds")
    st.pop("note", None)
    pushes = []
    held_names = ", ".join(r.get("name") or "?" for r in broker.get("open") or [] if r.get("qty")) or "nothing"
    if not st.get("stopped") and live:
        st["over"] = st.get("over", 0) + 1 if pnl <= -lim else 0
        if st["over"] >= 2:
            st["stopped"] = hm
            pushes.append((f"STOP: down {_rs(pnl)[1:]} today, your ₹{lim:,.0f} limit",
                           f"Sell everything you hold and make no new trades today.\nOpen now: {held_names}.\n"
                           f"Booked {_rs(real)}, open positions {_rs(unreal - st['base'])} today, charges about ₹{ch:,.0f}.\n"
                           "Every BUY alert is off until tomorrow. Alert only: you place the orders.", 5, "octagonal_sign"))
        elif not st.get("warned") and pnl <= -WARN_AT * lim:
            st["warned"] = hm
            pushes.append((f"Loss today {_rs(pnl)[1:]} of your ₹{lim:,.0f} limit",
                           f"₹{lim + pnl:,.0f} left before the STOP. No new trades unless they were planned; the exit stops still stand.\n"
                           f"Open now: {held_names}.", 4, "warning"))
    seen = set(st.get("seen_orders") or [])
    for o in broker.get("orders") or []:                             # a BUY filled after the STOP
        oid = o.get("id")
        if not oid or oid in seen:
            continue
        seen.add(oid)
        done = str(o.get("status") or "").upper() in ("SUCCESS", "COMPLETE", "EXECUTED", "FILLED") and (_f(o.get("filled")) or 0) > 0
        if st.get("stopped") and done and str(o.get("side") or "").upper() == "BUY" and str(o.get("time") or "") >= st["stopped"]:
            pushes.append((f"STOP is on: a new BUY filled ({o.get('name')})",
                           f"Bought {o.get('filled')} at ₹{o.get('price')} at {o.get('time')}, after today's STOP at {st['stopped']}.\n"
                           f"Today {_rs(pnl)} against your ₹{lim:,.0f} limit. Alert only.", 5, "octagonal_sign"))
    st["seen_orders"] = sorted(seen)[-300:]
    return st, pushes


def stopped(st: dict, today: str) -> bool:
    return bool(st and st.get("day") == today and st.get("stopped"))

