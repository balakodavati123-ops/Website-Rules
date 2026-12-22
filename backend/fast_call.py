"""The fast call: the moment NIFTY breaks out of its recent range with the heaviest stocks pushing the same way, one short phone alert with
the trade (the at-the-money option, target, stop, exit time), then one alert when that trade should be sold. Read on every engine pass
(about every 5 seconds). Paper-tracked: every call and its result is kept, so the live record (with the order books the history cannot
show) builds up. Alerts only: nothing is ordered.

Tested in quant/run_fast_call.py (docs/models/fast_call.json): the parameters are the ones picked on the older half of Sep 2024 to Dec 2026
and their record on the newer half is quoted in every alert, whatever it is."""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

DEFAULT = {"look": 10, "mom": 0.18, "target": 0.4, "stop": 0.15, "hold_min": 40}
FLOW = {"agree": 0.7, "vol": 1.5, "press": 0.2}
FIRST_HM, LAST_HM, OUT_HM = "09:30", "14:30", "15:15"
GAP_S, MAX_DAY, CONFIRM = 20 * 60, 3, 2                   # 20 minutes between calls, 3 a day, the break seen on 2 passes in a row


def load_params(path: Path | str) -> dict:
    try:
        r = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        r = {}
    return {"live": {**DEFAULT, **(r.get("live") or {})}, "expiry_day": {**DEFAULT, **(r.get("expiry_day") or r.get("live") or {})},
            "flow": {**FLOW, **(r.get("flow") or {})}, "record": r.get("record") or {}}


def _hm(now: datetime) -> str:
    return now.strftime("%H:%M")


def _mins(hm: str) -> int:
    return int(hm[:2]) * 60 + int(hm[3:5])


def _hm_of(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _ago(ticks: list, t: float, sec: float):
    """The value in ticks [(t, value...)] closest to sec seconds before t (None if the history is shorter)."""
    old = [x for x in ticks if x[0] <= t - sec]
    return old[-1] if old else None


def record_line(rec: dict | None) -> str:
    if not rec or not rec.get("n"):
        return "Record: none yet"
    return f"Tested on fresh days: {'+' if rec['avg_rs'] >= 0 else '-'}₹{abs(rec['avg_rs']):,.0f} a call, {rec['win_pct']:.0f}% won ({rec['n']} calls)"


def flow_read(st: dict, t: float, heavy: list, bars: dict) -> dict | None:
    """The heaviest stocks over the last 3 minutes: share of weight up and down, volume against each stock's pace today, and the
    volume-weighted close location of their last 3 finished minutes (+1 all at the highs, -1 all at the lows)."""
    W = up = dn = vr = pn = pd = 0.0
    n = 0
    t0 = st.get("t0") or t
    for sym, w in heavy:
        h = st["stocks"].get(sym) or []
        if not h:
            continue
        old = _ago(h, t, 170)
        if not old:
            continue
        n += 1
        W += w
        px, vol = h[-1][1], h[-1][2]
        up += w if px > old[1] else 0.0
        dn += w if px < old[1] else 0.0
        mins = max(1.0, (h[-1][0] - (st.get("open_t") or t0)) / 60)
        pace = vol / mins if vol else 0.0
        v3 = (vol - old[2]) / max(1.0, (h[-1][0] - old[0]) / 60)
        vr += w * (v3 / pace if pace else 1.0)
        for b in (bars.get(sym) or [])[-3:]:
            try:
                _, o, hi, lo, c, v = b[:6]
            except ValueError:
                continue
            if hi > lo and v:
                pn += w * v * ((c - lo) - (hi - c)) / (hi - lo)
                pd += w * v
    if n < 8:
        return None
    return {"up": up / W, "down": dn / W, "vol": vr / W, "press": (pn / pd) if pd else None, "n": n}


def _book(books: dict | None, heavy: list) -> float | None:
    """Weighted best-five imbalance of the heaviest stocks: +1 all bids, -1 all offers (live only: not in the history)."""
    if not books:
        return None
    W = s = 0.0
    for sym, w in heavy:
        b = books.get(sym)
        if b and b[0] is not None and b[1] is not None and (b[0] + b[1]) > 0:
            s += w * (b[0] - b[1]) / (b[0] + b[1])
            W += w
    return s / W if W else None


def _option(chain: dict, spot: float, side: int):
    rows = [r for r in chain.get("rows") or [] if r.get("k") or r.get("strike")]
    if not rows:
        return None
    r = min(rows, key=lambda r: abs(float(r.get("k") or r.get("strike")) - spot))
    o = r.get("ce" if side > 0 else "pe") or {}
    px = o.get("ask") or o.get("ltp")
    if not px or float(px) < 5 or not o.get("key"):
        return None
    k = int(float(r.get("k") or r.get("strike")))
    return {"key": o["key"], "strike": k, "kind": "CE" if side > 0 else "PE", "name": f"{k} {'CE' if side > 0 else 'PE'}", "px": float(px),
            "expiry": chain.get("expiry")}


def tick(st: dict, now: datetime, nifty: float | None, stocks: dict, heavy: list, bars: dict, chain: dict, rule_dir: str,
         params: dict, expiry_today: bool, quote, books: dict | None = None, t: float | None = None) -> tuple[dict, list]:
    """One pass. stocks: {sym: (price, volume today)} for the heaviest stocks. bars: {sym or 'NIFTY': [[HH:MM, o, h, l, c, v], ...]} finished
    minutes. chain: fno_chain.json. rule_dir: your rule's side now (CALL / PUT / NONE). quote(key) -> (bid, ask, last).
    books: {sym: (best-five bid qty, best-five offer qty)}. Returns (state, pushes [(title, body, priority, tags)])."""
    t = time.time() if t is None else t
    day, hm = now.strftime("%Y-%m-%d"), _hm(now)
    if st.get("day") != day:
        st = {"day": day, "bars": {}, "ticks": [], "stocks": {}, "calls": [], "active": None, "pending": [0, 0], "seen": None, "t0": t}
    if "09:15" <= hm and not st.get("open_t"):
        st["open_t"] = t - (_mins(hm) - 555) * 60 - now.second
    P = params["expiry_day" if expiry_today else "live"]
    F = params.get("flow") or FLOW
    pushes: list = []
    if nifty:
        b = st["bars"].get(hm)
        st["bars"][hm] = [b[0], max(b[1], nifty), min(b[2], nifty), nifty] if b else [nifty, nifty, nifty, nifty]
        st["ticks"] = [x for x in st["ticks"] if x[0] >= t - 600] + [[t, nifty]]
    for r in bars.get("NIFTY") or []:                         # minutes from before this run started (the engine restarts)
        if r[0] < hm and r[0] not in st["bars"]:
            st["bars"][r[0]] = [r[1], r[2], r[3], r[4]]
    for sym, v in stocks.items():
        if v and v[0]:
            h = st["stocks"].setdefault(sym, [])
            h.append([t, float(v[0]), float(v[1] or 0)])
            st["stocks"][sym] = [x for x in h if x[0] >= t - 600]
    a = st.get("active")
    if a:                                                     # the open call: sell at the target, the stop, the time, or 15:15
        bid, ask, last = quote(a["key"])
        px = bid or last
        if px:
            px = float(px)
            a["now"] = px
            a["best"] = max(a.get("best", px), px)
            why = ("TARGET" if px >= a["target"] else "STOP" if px <= a["stop"] else "TIME" if hm >= a["until"] else None)
            if why:
                a.update({"status": "CLOSED", "exit": px, "exit_at": hm, "why_out": why,
                          "rs": round((px - a["entry"]) * a["lot"] - 60, 2)})
                st["active"] = None
                pushes.append((f"SELL {a['name']} @ ₹{px:.2f} · {why}",
                               f"Bought ₹{a['entry']:.2f} at {a['at']} → ₹{px:.2f}: {'+' if a['rs'] >= 0 else '-'}₹{abs(a['rs']):,.0f} a lot after charges.\n"
                               f"Fast call closed. Alert only: you place the order.", 5, "rotating_light"))
        return st, pushes
    if not nifty or not (FIRST_HM <= hm <= LAST_HM) or len(st["calls"]) >= MAX_DAY:
        return st, pushes
    if st["calls"] and t - st["calls"][-1]["t"] < GAP_S:
        return st, pushes
    prev = [st["bars"][_hm_of(m)] for m in range(_mins(hm) - P["look"], _mins(hm)) if _hm_of(m) in st["bars"]]
    old = _ago(st["ticks"], t, 175) or ([0, st["bars"][_hm_of(_mins(hm) - 3)][3]] if _hm_of(_mins(hm) - 3) in st["bars"] else None)
    if len(prev) < max(5, P["look"] * 0.7) or not old:
        return st, pushes
    lo, hi = min(b[2] for b in prev), max(b[1] for b in prev)
    mv = (nifty / old[1] - 1) * 100
    side = -1 if nifty < lo and mv <= -P["mom"] else 1 if nifty > hi and mv >= P["mom"] else 0
    pend = st.setdefault("pending", [0, 0])
    pend[:] = [side, pend[1] + 1] if side and pend[0] == side else [side, 1 if side else 0]
    if not side or pend[1] < CONFIRM:
        return st, pushes
    f = flow_read(st, t, heavy, bars)
    bk = _book(books, heavy)
    ok = f is not None and (f["down"] if side < 0 else f["up"]) >= F["agree"] and f["vol"] >= F["vol"] and \
        (f["press"] is None or f["press"] * side >= F["press"])
    word = "DOWN" if side < 0 else "UP"
    seen = {"at": hm, "side": word, "nifty": round(nifty, 2), "level": round(lo if side < 0 else hi, 2), "move_pct": round(mv, 3), "flow": f, "book": bk}
    against = (side < 0 and rule_dir == "CALL") or (side > 0 and rule_dir == "PUT")
    if not ok or against:
        st["seen"] = {**seen, "fired": False, "why": "against your rule" if against and ok else "the heaviest stocks are not behind it"}
        return st, pushes
    o = _option(chain, nifty, side)
    if not o:
        st["seen"] = {**seen, "fired": False, "why": "no option price"}
        return st, pushes
    until = min(_hm_of(_mins(hm) + P["hold_min"]), OUT_HM)
    lot = int(chain.get("lot") or 65)
    call = {**o, "t": t, "at": hm, "side": word, "entry": o["px"], "lot": lot, "target": round(o["px"] * (1 + P["target"]), 2),
            "stop": round(o["px"] * (1 - P["stop"]), 2), "until": until, "status": "OPEN", "nifty": round(nifty, 2), "flow": f, "book": bk,
            "params": P}
    st["calls"].append(call)
    st["active"] = call
    st["seen"] = {**seen, "fired": True}
    pts = nifty - old[1]
    lines = [f"Target ₹{call['target']:.2f} · Stop ₹{call['stop']:.2f} · Exit by {until}",
             f"NIFTY {nifty:,.0f} broke its {P['look']}-min {'low' if side < 0 else 'high'} {seen['level']:,.0f}, {pts:+.0f} pts in 3 min",
             f"Heaviest stocks: {(f['down'] if side < 0 else f['up']) * 100:.0f}% of weight {'falling' if side < 0 else 'rising'}, volume {f['vol']:.1f}x pace"
             + (f", books {'sellers' if bk < 0 else 'buyers'} {bk:+.2f}" if bk is not None else ""),
             record_line((params.get("record") or {}).get("expiry day" if expiry_today else "not expiry day")) + ". Paper-tracked.",
             "Alert only: you place the order."]
    pushes.append((f"NIFTY {word} {'▼' if side < 0 else '▲'} BUY {o['name']} @ ₹{o['px']:.2f}", "\n".join(lines), 5, "rotating_light"))
    return st, pushes


def restore(pub: dict, today: str) -> dict:
    """After an engine restart: today's calls and the open one from the published file."""
    if pub.get("day") != today:
        return {}
    calls = pub.get("calls") or []
    return {"day": today, "bars": {}, "ticks": [], "stocks": {}, "calls": calls, "active": next((c for c in calls if c.get("status") == "OPEN"), None),
            "pending": [0, 0], "seen": pub.get("seen")}


def lock_why(params: dict, expiry_today: bool, min_n: int = 10) -> str | None:
    """Why its alerts stay off the phone, or None when they may go out: only if this kind of call made money on real option prices."""
    r = (params.get("record") or {}).get("expiry day" if expiry_today else "not expiry day") or {}
    if r.get("n", 0) >= min_n and (r.get("avg_rs") or 0) > 0:
        return None
    return f"it lost on real option prices: {r['n']} calls, average -₹{abs(r['avg_rs']):,.0f} a lot, {r['win_pct']:.0f}% won" if r.get("n") else "not tested on real option prices yet"


def public(st: dict, params: dict, expiry_today: bool) -> dict:
    """What the page shows (fast_call.json): the open call, today's calls, the last break seen, the record."""
    calls = [{k: v for k, v in c.items() if k != "params"} for c in st.get("calls") or []]
    done = [c for c in calls if c.get("status") == "CLOSED"]
    return {"day": st.get("day"), "active": next((c for c in calls if c["status"] == "OPEN"), None), "calls": calls, "seen": st.get("seen"),
            "today_rs": round(sum(c["rs"] for c in done), 2), "locked": lock_why(params, expiry_today), "params": params["expiry_day" if expiry_today else "live"],
            "record": params.get("record"), "record_line": record_line((params.get("record") or {}).get("expiry day" if expiry_today else "not expiry day"))}
