"""The swing desk: which way NIFTY is swinging now, the level where that turns, and what a trade on every turn makes. PAPER ONLY.

A swing turns when NIFTY has come back 0.4 of a normal day's move from its last high or low (minute closes). At each turn from 09:30 the desk
buys, on paper, one lot of the at-the-money option of the new direction (nearest expiry after today) and gets out by the day exit
(backend/day_exit.py), at the latest at the next turn. Tested on 2021-2026 (quant/run_day_exit.py, docs/models/day_exit.json) it LOSES
after costs: after a turn NIFTY goes on in the new direction about as often as not. So it sends no BUY: it shows the level to watch,
and keeps an open score."""
from __future__ import annotations

from datetime import datetime

import day_exit as DX

FIRST, LAST = 15, 330                          # minute bars from 09:15: the first and last turn that is traded
KEEP = 120                                     # days of closed trades kept for the live score


def swings(closes: list[float], turn: float) -> list[tuple]:
    """Every turn so far: (minute it was confirmed, +1 up or -1 down, the high or low it turned from, that minute)."""
    out, hi, lo, mh, ml, d = [], closes[0], closes[0], 0, 0, 0
    for m, x in enumerate(closes):
        if x > hi:
            hi, mh = x, m
        if x < lo:
            lo, ml = x, m
        if d >= 0 and hi - x >= turn:
            out.append((m, -1, hi, mh))
        elif d <= 0 and x - lo >= turn:
            out.append((m, 1, lo, ml))
        else:
            continue
        d, hi, lo, mh, ml = out[-1][1], x, x, m, m
    return out


def hm_of(m: int) -> str:
    return f"{(555 + m) // 60:02d}:{(555 + m) % 60:02d}"


def restore(saved: dict | None, today: str) -> dict:
    s = saved or {}
    if s.get("day") == today:
        return s
    rec = (s.get("record") or []) + [{"day": s.get("day"), "side": t["side"], "rs": t["rs"]} for t in s.get("trades") or [] if t.get("rs") is not None]
    days = sorted({r["day"] for r in rec})[-KEEP:]
    return {"day": today, "record": [r for r in rec if r["day"] in days], "trades": [], "active": None, "acted": -1, "now": None}


def step(st: dict, now: datetime, bars: list[tuple], turn: float | None, L: dict, expiry: str | None, quote, lot: int, charge) -> dict:
    """Once a minute. bars: today's minute bars (open, high, low, close); L: trend_call.legs_of the chain; quote(keys) -> {key: (bid, ask)}."""
    if not bars or not turn:
        return st
    c, m, hm = [b[3] for b in bars], len(bars) - 1, now.strftime("%H:%M")
    S = swings(c, turn)
    last = S[-1] if S else None
    since = last[0] if last else 0
    ext = (max if last and last[1] > 0 else min)(c[since:]) if last else None
    st["now"] = {"hm": hm_of(m + 1), "spot": round(c[-1], 1), "turn": turn, "side": last[1] if last else 0, "from": round(last[2], 1) if last else None, "from_hm": hm_of(last[3]) if last else None,
                 "at": hm_of(last[0] + 1) if last else None, "best": round(ext, 1) if last else None, "flip": round(ext - last[1] * turn, 1) if last else None,
                 "up_at": None if last else round(min(c) + turn, 1), "down_at": None if last else round(max(c) - turn, 1), "turns": len(S)}
    a = st.get("active")
    if a:
        bid = ((quote([a["key"]]) or {}).get(a["key"]) or (None, None))[0] or (L.get((a["strike"], a["kind"])) or {}).get("bid")
        side = 1 if a["kind"] == "CE" else -1
        if bid:
            a.update(now=round(bid, 2), best=round(max(a["best"], bid), 2), best_spot=max(a["best_spot"], c[-1]) if side > 0 else min(a["best_spot"], c[-1]))
            a["level"] = round(DX.level(a["entry"], a["best"])[0], 2)
            why = DX.verdict(a["entry"], bid, a["best"], side, c[-1], a["best_spot"], turn, hm) or ("TURN" if last and last[1] != side else None)
            if why:
                q = a["lot"]
                st["trades"].append({**{k: a[k] for k in ("name", "side", "strike", "kind", "expiry", "at", "entry", "best", "lot")}, "exit": round(bid, 2), "exit_at": hm, "why": why,
                                     "rs": round((bid - a["entry"]) * q - charge(a["entry"] * q, bid * q))})
                st["active"] = None
    if last and last[0] > st["acted"] and not st["active"]:
        fresh = m - last[0] <= 3 and FIRST <= last[0] <= LAST
        st["acted"] = last[0]
        if fresh:
            k, kind = int(round(c[-1] / 50) * 50), "CE" if last[1] > 0 else "PE"
            o = L.get((k, kind)) or {}
            ask = ((quote([o["key"]]) or {}).get(o["key"]) or (None, None))[1] if o.get("key") else None
            ask = ask or o.get("ask")
            if ask:
                st["active"] = {"key": o.get("key"), "name": f"{k} {kind}", "side": "CALL" if last[1] > 0 else "PUT", "strike": k, "kind": kind, "expiry": expiry, "at": hm, "entry": round(ask, 2),
                                "best": round(ask, 2), "best_spot": c[-1], "now": o.get("bid"), "level": round(ask * (1 - DX.STOP), 2), "lot": lot}
    return st


def public(st: dict, model: dict, held: dict | None = None) -> dict:
    """swing_desk.json for Desk TV: the swing, its paper trades today and since it began, and the tested record; plus your own open positions' day exit."""
    rs = [t["rs"] for t in st.get("trades") or []]
    old = [r["rs"] for r in st.get("record") or []] + rs
    live = [p for p in list(((held or {}).get("pos") or {}).values()) if p.get("open")]
    return {"day": st["day"], "now": st.get("now"), "active": st.get("active"), "trades": st.get("trades") or [], "today_rs": sum(rs),
            "live": {"n": len(old), "won": sum(x > 0 for x in old), "total_rs": sum(old), "avg_rs": round(sum(old) / len(old)) if old else None},
            "model": {k: model.get(k) for k in ("swing", "neutral", "hold", "expiry_day", "from", "to")} if model else None,
            "yours": [{k: p.get(k) for k in ("name", "from", "avg", "px", "best", "level", "level_why", "turn_at", "gain_rs", "sell")} for p in live] if (held or {}).get("day") == st["day"] else []}
