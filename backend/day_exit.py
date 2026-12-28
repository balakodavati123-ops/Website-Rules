"""The day exit: when to get out of a NIFTY option you bought today. One rule, watched on live prices, one SELL on your phone.

SELL at the first of:
  STOP   30% below what you paid
  LOCK   once it has been up 15%, half of its best gain is gone
  TURN   NIFTY has come back 0.4 of a normal day's move from its best level for you since you bought (about 60 points on a 0.6% day)
  TIME   15:12, so it is out by 15:15 and not carried overnight

Tested with this code on real one-minute option prices 2021-2026 (quant/run_day_exit.py, docs/models/day_exit.json): the at-the-money call and
put bought every 15 minutes, so no skill in the entry. No exit makes such buys profitable; this one loses less than holding, cuts the bad
days by almost half, and 1 in 100 options that were up 15% ends in a loss instead of 1 in 3. Options held from an earlier day, a call and a put bought as a pair, and the Quantum
desk's own open call keep their own plans. Alerts only: nothing here places an order."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

STOP, LOCK_AT, LOCK_KEEP, TURN = 0.30, 0.15, 0.50, 0.40
OUT, OPEN, CLOSE = "15:12", "09:15", "15:30"
REMIND_MIN, REMIND_N = 10, 3
WORDS = {"STOP": "down 30%", "LOCK": "half its best gain is gone", "TURN": "NIFTY has turned against it", "TIME": "out by 15:15, not overnight"}


def turn_points(vol_pct: float | None, prev_close: float | None) -> float | None:
    """0.4 of a normal day's move, in NIFTY points. vol_pct: trend_call.day_vol of the last 21 closes."""
    return round(TURN * vol_pct / 100 * prev_close, 1) if vol_pct and prev_close else None


def level(avg: float, best: float) -> tuple[float, str]:
    """The price that sells it now, and why. best: the highest price seen since you bought."""
    top = best / avg - 1
    return (round(avg * (1 + top * LOCK_KEEP), 4), "LOCK") if top >= LOCK_AT - 1e-9 else (round(avg * (1 - STOP), 4), "STOP")


def verdict(avg: float, px: float, best: float, side: int, spot: float | None, best_spot: float | None, turn: float | None, hm: str = "") -> str | None:
    """STOP, LOCK, TURN, TIME or None (hold). side: +1 a call, -1 a put; best and best_spot already include this reading."""
    lv, why = level(avg, best)
    if px <= lv:
        return why
    if spot and best_spot and turn and side * (best_spot - spot) >= turn:
        return "TURN"
    return "TIME" if hm >= OUT else None


def load_model(path: Path | str) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def _mins(a: str, b: str) -> int:
    return (int(b[:2]) * 60 + int(b[3:5])) - (int(a[:2]) * 60 + int(a[3:5]))


def _why(p: dict) -> str:
    s = p["sell"]
    if s["why"] == "TURN":
        return f"NIFTY has come back {abs(s['best_spot'] - s['spot']):.0f} points from {s['best_spot']:,.0f}, its best level for this {'call' if p['kind'] == 'CE' else 'put'} since {p['from']}"
    if s["why"] == "LOCK":
        return f"it was up {100 * (s['best'] / p['avg'] - 1):.0f}% at ₹{s['best']:.2f} and half of that gain is gone"
    return "it is 30% below what you paid" if s["why"] == "STOP" else "same-day options are sold by 15:15: carried overnight they lost the most"


def step(st: dict | None, now: datetime, legs: list[dict], spot: float | None, turn: float | None, skip: set | None = None) -> tuple[dict, list]:
    """One pass. legs: your open NIFTY options [{key, name, kind, qty, avg, px, today}] (px: the bid, or the last price; today: True when your
    orders say all of it was bought today, False when not, None when unknown: then what was held at the last pass of yesterday is carried). skip: position keys that follow
    another plan. Returns the state (day_exit.json) and the phone messages. A SELL stays a SELL until the position is gone."""
    today, hm, skip = now.date().isoformat(), now.strftime("%H:%M"), skip or set()
    st = st or {}
    if st.get("day") != today:                                          # what you still hold from yesterday is carried: not today's trade
        st = {"day": today, "pos": {}, "carried": sorted(k for k, p in (st.get("pos") or {}).items() if p.get("open")), "sold": []}
    st.update(at=now.isoformat(timespec="seconds"), turn=turn or st.get("turn"))
    if not OPEN <= hm <= CLOSE:
        return st, []
    out, pos, seen = [], st["pos"], set()
    for l in legs:
        k, avg, px = l["key"], float(l.get("avg") or 0), float(l.get("px") or 0)
        if l.get("today") is True and k in st["carried"]:
            st["carried"].remove(k)
        if k in skip or k in st["carried"] or l.get("today") is False or avg <= 0 or px <= 0 or float(l.get("qty") or 0) <= 0:
            continue
        seen.add(k)
        side, p = (1 if l["kind"] == "CE" else -1), pos.get(k)
        if p and not p.get("open") and abs(p["avg"] - avg) < 0.05 and p.get("qty") == float(l["qty"]) and p.get("bought") and p["bought"] == l.get("bought"):
            p["open"] = True                                             # the same holding, out of sight for a while: what it was told stands
        if p is None or not p.get("open"):                               # new today, or bought again after it was sold
            p = pos[k] = {"key": k, "name": l["name"], "kind": l["kind"], "from": hm, "best": px, "best_spot": spot, "sell": None, "told_lock": None, "open": True}
        p["bought"] = l.get("bought") or p.get("bought")
        p.update(qty=float(l["qty"]), avg=round(avg, 2), px=round(px, 2), best=round(max(p["best"], px), 2), spot=spot)
        if spot:
            p["best_spot"] = spot if p.get("best_spot") is None else max(p["best_spot"], spot) if side > 0 else min(p["best_spot"], spot)
        lv, kind = level(p["avg"], p["best"])
        p.update(level=round(lv, 2), level_why=kind, turn_at=round(p["best_spot"] - side * st["turn"], 1) if p.get("best_spot") and st.get("turn") else None,
                 gain_rs=round((px - avg) * p["qty"]))
        why = None if p["sell"] else verdict(p["avg"], px, p["best"], side, spot, p.get("best_spot"), st.get("turn"), hm)
        money = f"₹{px:.2f} against your ₹{p['avg']:.2f}: {'+' if p['gain_rs'] >= 0 else '−'}₹{abs(p['gain_rs']):,} on {p['qty']:.0f}"
        if why:
            p["sell"] = {"why": why, "hm": hm, "px": round(px, 2), "best": p["best"], "spot": spot, "best_spot": p.get("best_spot"), "n": 1, "last": hm}
            p["sell"]["text"] = _why(p)
            out.append((f"SELL {p['name']} @ ₹{px:.2f} · {WORDS[why]}", f"{p['sell']['text'][0].upper() + p['sell']['text'][1:]}.\n{money}.\nA suggestion: you place it on INDmoney.", 5, "rotating_light"))
        elif p["sell"] and p["sell"]["n"] < REMIND_N and _mins(p["sell"]["last"], hm) >= REMIND_MIN:
            p["sell"].update(n=p["sell"]["n"] + 1, last=hm)
            out.append((f"STILL SELL {p['name']} @ ₹{px:.2f} · since {p['sell']['hm']}", f"{p['sell']['text'][0].upper() + p['sell']['text'][1:]}.\n{money}.", 5, "rotating_light"))
        elif not p["sell"] and kind == "LOCK" and (p["told_lock"] is None or p["level"] >= p["told_lock"] + 0.10 * p["avg"]):
            p["told_lock"] = p["level"]
            out.append((f"MOVE STOP to ₹{p['level']:.2f} · {p['name']}", f"Up {100 * (p['best'] / p['avg'] - 1):.0f}% at its best (₹{p['best']:.2f}). Sell if it falls back to ₹{p['level']:.2f}: that keeps half the gain.\n{money}.", 4, "lock"))
    for k, p in pos.items():
        if p.get("open") and k not in seen and k not in skip:            # gone from your account (or now part of a pair)
            p["open"] = False
            st["sold"] = (st["sold"] + [{x: p.get(x) for x in ("name", "from", "avg", "px", "best", "qty", "gain_rs", "sell")} | {"to": hm}])[-20:]
        elif k in skip:
            p["open"] = False
    return st, out


def plan_of(st: dict | None, key: str, today: str) -> dict | None:
    """The day exit's record for a position you hold now, or None when it follows another plan."""
    p = ((st or {}).get("pos") or {}).get(key) if (st or {}).get("day") == today else None
    return p if p and p.get("open") else None


def overlay(book: dict | None, st: dict | None, today: str) -> dict:
    """exit_plan.json with the day exit's word on top, so every desk that reads it says the same thing at once."""
    book = dict(book or {})
    rows = []
    for x in book.get("positions") or []:
        p = plan_of(st, x.get("key"), today)
        rows.append({**x, "stop": p["level"], "advice": advice(p, x.get("advice"))} if p else x)
    have = {x.get("key") for x in rows}
    rows += [{"key": k, "name": p["name"], "open": True, "stop": p["level"], "target": None, "advice": advice(p, None)} for k, p in ((st or {}).get("pos") or {}).items()
             if k not in have and plan_of(st, k, today)]
    book["positions"] = rows
    return book


def advice(p: dict, base: dict | None) -> dict:
    """The exit plan's advice, with a SELL or the live levels of the day exit in it. A SELL of the plan itself (expiry-day target) stays."""
    a = dict(base or {"conditions": [], "for": 0, "against": 0, "risks": []})
    if p.get("sell"):
        return {**a, "action": "SELL", "why": f"{p['sell']['text']} (since {p['sell']['hm']})", "note": "The day exit has sold: buying more does not reset it."}
    if a.get("action") == "SELL":
        return a
    t = f", or if NIFTY {'falls' if p['kind'] == 'CE' else 'rises'} to {p['turn_at']:,.0f}" if p.get("turn_at") else ""
    return {**a, "action": a.get("action") or "HOLD", "note": "", "why": f"sell at ₹{p['level']:.2f} ({'half the gain' if p['level_why'] == 'LOCK' else '30% below your price'}){t}; out by 15:15"}
