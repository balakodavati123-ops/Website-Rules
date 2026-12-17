"""Quantum calls: every Buy Call or Buy Put the quantum desk finds during the day, pushed to your phone with its stop, target and exit
time, then a SELL alert when one of them is reached. Run on the desk's own paper money: it does not look at your INDmoney wallet or
positions. Alerts only: nothing is ordered.

A call needs the plan to buy now (not on a later dip) to be worth it on the similar past days AND on the half of them it was not picked
from (the desk's honest check), and not to be against your breadth-and-flow rule. One open call at a time, 15 minutes between calls,
at most 4 a day, 09:20 to 14:30. Out by 15:40 (15:15 on the option's own expiry day: it stops trading at 15:30). Each alert carries the
desk's tested record, whatever it is."""
from __future__ import annotations

from datetime import datetime

FIRST_HM, LAST_HM, OUT_HM = "09:20", "14:30", "15:15"
GAP_MIN, MAX_DAY = 15, 4


def _m(hm: str) -> int:
    return int(hm[:2]) * 60 + int(hm[3:5])


def _hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def pick(out: dict, rule_side: int) -> dict | None:
    """The best single call or put to buy now: positive on the similar days and on the days it was not picked from, on your rule's side.
    None while the desk is locked (its BUY lost on real option prices: quantum.lock_why)."""
    if out.get("locked"):
        return None
    ok = [p for p in out.get("plans") or [] if p.get("side") in (1, -1) and len(p.get("legs") or []) == 1 and not p.get("dip")
          and (p.get("ev") or 0) > 0 and (p.get("ev_check") or 0) > 0 and (rule_side == 0 or p["side"] == rule_side)
          and (p["legs"][0].get("ask") or 0) >= 2]
    return max(ok, key=lambda p: p["ev"]) if ok else None


def record_line(rec: dict | None) -> str:
    b = (rec or {}).get("buy_signal") or {}
    if not b.get("n"):
        return "Record: none yet"
    return (f"Tested {str((rec.get('period') or ['?'])[0])[:4]}-{str((rec.get('period') or ['', '?'])[1])[:4]}: its BUY days "
            f"{'+' if b['avg_rs'] >= 0 else '-'}₹{abs(b['avg_rs']):,.0f} a day, {b['win_pct']:.0f}% won ({b['n']} days)")


def step(st: dict, now: datetime, out: dict | None, rule_side: int, rule_word: str, quote, lot: int, record: dict | None) -> tuple[dict, list]:
    """Once a minute, after the quantum desk's read. quote(keys) -> {key: (bid, ask)}. Returns (state, pushes)."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if st.get("day") != day:
        st = {"day": day, "calls": [], "active": None}
    pushes: list = []
    a = st.get("active")
    if a:
        b = (quote([a["key"]]) or {}).get(a["key"]) or (None, None)
        px = b[0]
        if px:
            px = float(px)
            a["now"] = px
            why = ("TARGET" if a.get("target") and px >= a["target"] else "STOP" if a.get("stop") and px <= a["stop"] else
                   "TIME" if hm >= a["until"] else None)
            if why:
                a.update({"status": "CLOSED", "exit": px, "exit_at": hm, "why_out": why, "rs": round((px - a["entry"]) * a["lot"] - 60, 2)})
                st["active"] = None
                pushes.append((f"SELL {a['name']} @ ₹{px:.2f} · {why} (quantum)",
                               f"Bought ₹{a['entry']:.2f} at {a['at']} → ₹{px:.2f}: {'+' if a['rs'] >= 0 else '-'}₹{abs(a['rs']):,.0f} a lot after charges.\n"
                               "Quantum call closed. Alert only: you place the order.", 5, "atom_symbol"))
        return st, pushes
    if not out or not out.get("ok") or not (FIRST_HM <= hm <= LAST_HM) or len(st["calls"]) >= MAX_DAY:
        return st, pushes
    last = st["calls"][-1] if st["calls"] else None
    if last and _m(hm) - _m(last.get("exit_at") or last["at"]) < GAP_MIN:
        return st, pushes
    p = pick(out, rule_side)
    if not p:
        return st, pushes
    g = p["legs"][0]
    e = float(g["ask"])
    stop = round(e * (1 - p["stop"]), 2) if p.get("stop") else None
    target = round(e * (1 + p["target"]), 2) if p.get("target") else None
    ex_ = out.get("exit_by") or OUT_HM                                  # 15:40, or 15:15 on the option's expiry day
    until = min(_hm(_m(hm) + int(p["hold"])), ex_) if p.get("hold") else ex_
    tk = p.get("ticket") or {}
    nl = lambda x: f" (≈ NIFTY {x:,.0f})" if x else ""
    call = {"at": hm, "name": p["name"], "key": g["key"], "strike": int(float(g["strike"])), "kind": g["kind"], "expiry": out.get("expiry"),
            "side": "CALL" if p["side"] > 0 else "PUT", "entry": e, "stop": stop, "target": target, "until": until, "lot": lot, "status": "OPEN",
            "ev": round(p["ev"]), "check": round(p["ev_check"]), "p_profit": p["p_profit"], "spot": out.get("spot"), "words": p.get("words")}
    st["calls"].append(call)
    st["active"] = call
    lo, mid, hi = (out.get("close") or [None, None, None])[:3]
    lines = [(f"Target ₹{target:.2f}{nl((tk.get('target') or {}).get('nifty'))} · " if target else "No target · ") +
             (f"Stop ₹{stop:.2f}{nl((tk.get('stop') or {}).get('nifty'))} · " if stop else "No stop · ") + f"Exit by {until}",
             f"{out.get('days_used', 0)} similar past days: {p['p_profit'] * 100:.0f}% chance of profit, average {'+' if p['ev'] >= 0 else '-'}₹{abs(p['ev']):,.0f} a lot "
             f"(+₹{p['ev_check']:,.0f} on the days it was not picked from)",
             f"NIFTY {out.get('spot', 0):,.0f}" + (f" · close 8 in 10: {lo:,.0f}–{hi:,.0f}" if lo and hi else "") +
             (f" · your rule: {rule_word} ✓" if rule_side else " · your rule: no side"),
             record_line(record) + ". Paper-tracked.",
             "Alert only: you place the order."]
    pushes.append((f"BUY {call['side']} · NIFTY {p['name']} @ ₹{e:.2f} (quantum)", "\n".join(lines), 5, "atom_symbol"))
    return st, pushes


def open_preopen(st: dict, now: datetime, p: dict, R: dict, key: str, bid_ask: tuple, lot: int, rule_word: str, rec_line: str) -> tuple[dict, list]:
    """At 09:20: the pre-open plan confirmed (backend/preopen_q.py confirm) becomes the day's first quantum call, bought at the live ask,
    its target and stop the plan's percentages of that price, out at the plan's time. Returns (state, pushes)."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if st.get("day") != day:
        st = {"day": day, "calls": [], "active": None}
    if st.get("active") or not bid_ask or not bid_ask[1]:
        return st, []
    g = p["legs"][0]
    e = float(bid_ask[1])
    stop = round(e * (1 - p["stop"]), 2) if p.get("stop") else None
    target = round(e * (1 + p["target"]), 2) if p.get("target") else None
    until = min(_hm(_m(hm) + int(p["hold"])), R["exit_by"]) if p.get("hold") else R["exit_by"]
    call = {"at": hm, "name": p["name"], "key": key, "strike": int(float(g["strike"])), "kind": g["kind"], "expiry": g.get("expiry") or R.get("expiry"),
            "side": "CALL" if p["side"] > 0 else "PUT", "entry": e, "stop": stop, "target": target, "until": until, "lot": lot, "status": "OPEN",
            "ev": round(p["ev"]), "check": round(p["ev_check"]), "p_profit": p["p_profit"], "spot": None, "source": "pre-open plan", "words": None}
    st["calls"].append(call)
    st["active"] = call
    lines = [(f"Target ₹{target:.2f} · " if target else "No target · ") + (f"Stop ₹{stop:.2f} · " if stop else "No stop · ") + f"Exit by {until}",
             f"The plan made before the open: {p['p_profit'] * 100:.0f}% chance of profit on {R.get('days_used', 0)} similar past days, average "
             f"{'+' if p['ev'] >= 0 else '-'}₹{abs(p['ev']):,.0f} a lot ({'+' if p['ev_check'] >= 0 else '-'}₹{abs(p['ev_check']):,.0f} on the days it was not picked from)",
             f"NIFTY inside the {R['band_920'][0]:,}–{R['band_920'][1]:,} it needed at 09:20" + (f" · your rule: {rule_word}" if rule_word else ""),
             rec_line + ". Paper-tracked.",
             "Alert only: you place the order."]
    return st, [(f"BUY {call['side']} · NIFTY {p['name']} @ ₹{e:.2f} (quantum pre-open plan, confirmed)", "\n".join(lines), 5, "atom_symbol")]


def restore(pub: dict, today: str) -> dict:
    if pub.get("day") != today:
        return {}
    calls = pub.get("calls") or []
    return {"day": today, "calls": calls, "active": next((c for c in calls if c.get("status") == "OPEN"), None)}


def public(st: dict, record: dict | None) -> dict:
    calls = st.get("calls") or []
    done = [c for c in calls if c.get("status") == "CLOSED"]
    return {"day": st.get("day"), "active": st.get("active"), "calls": calls, "today_rs": round(sum(c["rs"] for c in done), 2),
            "record_line": record_line(record)}
