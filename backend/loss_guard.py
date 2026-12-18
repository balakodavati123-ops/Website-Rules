"""Your daily loss STOP for the INDmoney account (CEO's limit: ₹5,000 a day).

Today's P&L = money booked today (INDmoney realized P&L) - today's estimated charges + how much the open positions moved today
(INDmoney unrealized P&L now, minus what it was at yesterday's close). Positions carried overnight count only for today's move, and a
carried position sold today counts only what it lost or made since yesterday's close.

At 70% of the limit: one warning. At the limit, read on two reads in a row (one bad read never fires it): one STOP alert, "sell
everything you hold and make no new trades today", and every BUY alert from the desks is held back for the rest of the day. A BUY
order filled in INDmoney after the STOP gets its own alert. Alerts only: it never places or cancels an order. Resets the next day.

Your recovery, watched (added 18 Dec 2026, after a morning when the book got back to its cost at the low and then gave it all back):
  BACK NEAR COST: your open positions were at least ₹5,000 under what you paid and are now within ₹1,000 of it. One alert, again only
                  after they sink ₹5,000 under once more (two a day at most).
  LOCK IT:        today's P&L reached at least ₹2,000 and has given back half of its best. Again only after a new best ₹2,000 higher
                  (three a day at most).
Both need two reads in a row and run on live option prices every 15 seconds (fast()), on top of INDmoney's minute reads. They watch your
own P&L against your own goal: they do not forecast the market, and the tests said holding winners did better on average.
"""
from __future__ import annotations

import re
from datetime import datetime

LIMIT_RS = 5000.0
WARN_AT = 0.7
OPEN_HM, CLOSE_HM = "09:15", "15:30"
LOCK_MIN_RS, GIVE_BACK, LOCK_CAP = 2000.0, 0.5, 3              # LOCK IT: best today at least ₹2,000, half of it given back
DEEP_RS, NEAR_COST_RS, COST_CAP = 5000.0, 1000.0, 2            # BACK NEAR COST: from ₹5,000 under cost to within ₹1,000 of it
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
              "worst": 0.0, "seen_orders": [], "held": [], "peak": 0.0, "peak_at": None, "lock_peak": 0.0, "lock_n": 0, "rc_lock": 0,
              "cost_n": 0, "rc_cost": 0, "book_low": None, "book_low_at": None, "fast_ref": None, "fast_sig": None}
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
    st["unreal"], st["fast_ref"], st["fast_sig"] = round(unreal, 2), None, None   # live option prices count from this read (fast())
    if st.get("base") is not None and st.get("book_low") is None:
        st["book_low"], st["book_low_at"] = round(st["base"], 2), "yesterday's close"
    st.setdefault("cost_armed", (st.get("book_low") or 0.0) <= -DEEP_RS)   # deep under cost at yesterday's close counts too
    pushes = []
    held_names = ", ".join(r.get("name") or "?" for r in broker.get("open") or [] if r.get("qty")) or "nothing"
    pushes += _recover(st, hm, pnl, unreal, held_names)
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


def fast(st: dict, now: datetime, legs: list[dict]) -> tuple[dict, list]:
    """Between INDmoney's minute reads: the recovery alerts on live option prices (about every 15 seconds). legs: the NIFTY options you
    hold, [{"key", "name", "qty", "avg", "px"}] with px the price you could sell at now. Moves today's P&L and your positions' P&L by
    how much the legs moved since the first live read after the last INDmoney read, so holdings outside these legs are still counted."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    st = dict(st or {})
    if st.get("day") != today or st.get("pnl") is None or st.get("unreal") is None or not legs:
        return st, []
    if any(not l.get("px") for l in legs):
        return st, []
    sig = sorted(f"{l['key']}:{float(l['qty']):g}" for l in legs)
    book = round(sum((float(l["px"]) - float(l.get("avg") or 0)) * float(l["qty"]) for l in legs), 2)
    if st.get("fast_ref") is None or st.get("fast_sig") != sig:      # first live read since INDmoney's, or your positions changed
        st["fast_ref"], st["fast_sig"] = book, sig
        return st, []
    d = book - st["fast_ref"]
    pnl, unreal = round(st["pnl"] + d, 2), round(st["unreal"] + d, 2)
    st["fast"] = {"pnl": pnl, "unreal": unreal, "at": now.isoformat(timespec="seconds")}
    return st, _recover(st, hm, pnl, unreal, ", ".join(l.get("name") or l["key"] for l in legs))


def _recover(st: dict, hm: str, pnl: float, unreal: float, held: str) -> list:
    """LOCK IT and BACK NEAR COST (see the top of this file). Updates st; market hours only."""
    if not (OPEN_HM <= hm <= CLOSE_HM):
        return []
    out = []
    if pnl > (st.get("peak") or 0.0):
        st["peak"], st["peak_at"] = round(pnl, 2), hm
    if st.get("book_low") is None or unreal < st["book_low"]:
        st["book_low"], st["book_low_at"] = round(unreal, 2), hm
    pk = st.get("peak") or 0.0
    give = pk >= (st.get("lock_peak") or 0.0) + LOCK_MIN_RS and pnl <= pk * (1 - GIVE_BACK)
    st["rc_lock"] = (st.get("rc_lock") or 0) + 1 if give else 0
    if st["rc_lock"] >= 2 and (st.get("lock_n") or 0) < LOCK_CAP:
        st.update(lock_peak=pk, lock_n=(st.get("lock_n") or 0) + 1, rc_lock=0, locked=hm)
        out.append((f"LOCK IT: you were up ₹{pk:,.0f} today, now {_rs(pnl)}",
                    f"Best today {_rs(pk)} at {st.get('peak_at')}; half of it is gone. Selling now keeps {_rs(pnl)} of today.\n"
                    f"Open now: {held}.\nYour recovery rule, not a market forecast. Alert only: you place the orders.", 5, "lock"))
    if unreal <= -DEEP_RS:
        st["cost_armed"] = True
    near = bool(st.get("cost_armed")) and unreal >= -NEAR_COST_RS
    st["rc_cost"] = (st.get("rc_cost") or 0) + 1 if near else 0
    if st["rc_cost"] >= 2 and (st.get("cost_n") or 0) < COST_CAP:
        st.update(cost_armed=False, cost_n=(st.get("cost_n") or 0) + 1, rc_cost=0, near_cost=hm)
        out.append((f"BACK NEAR COST: your positions are {_rs(unreal)} vs what you paid",
                    f"They were {_rs(st.get('book_low') or 0)} at their worst ({st.get('book_low_at')}). Selling here gets you out about flat, "
                    f"before charges. Today {_rs(pnl)}.\nOpen now: {held}.\nYour exit goal, not a forecast: the market can keep going either way. "
                    "Alert only: you place the orders.", 5, "dart"))
    return out


def stopped(st: dict, today: str) -> bool:
    return bool(st and st.get("day") == today and st.get("stopped"))

