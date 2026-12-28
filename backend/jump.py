"""The jump alert: one phone message in the minute NIFTY starts a big move, so a jump never passes in silence again (28 Dec 2026: +120 points
in ten minutes from 10:10, seen by two paper desks and told to nobody). A jump is 0.35 of a normal day's move within 10 minutes, to beyond
the range of the 30 minutes before it.

It is a heads-up, never a BUY. Tested in quant/run_jump.py on 2020-2026 (docs/models/jump.json): nothing the desk reads knew the side of a
jump beforehand, and once one has started NIFTY goes on about as often as it comes back. Each message carries that record, and every jump is
followed on paper with the exit rule of the 2-hour call, so its live record builds up."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import day_exit as DX
import trend_call as TC

LOOK, NEED, BEFORE, GAP, FIRST, LAST = 10, 0.35, 30, 20, 15, 315          # minutes from 09:15: jumps are told from 09:30 to 14:30
LATE = 3                                                                   # a jump older than this many minutes is not sent


def found(bars: list[tuple], m: int, vol_pts: float) -> int:
    """+1 / -1 when minute m completes a jump, else 0. bars: (open, high, low, close) from 09:15; vol_pts: a normal day's move in points."""
    if m < FIRST or m > LAST or m >= len(bars) or not vol_pts:
        return 0
    mv, h = bars[m][3] - bars[m - LOOK][3], bars[max(0, m - BEFORE - LOOK):m - LOOK + 1]
    if abs(mv) < NEED * vol_pts:
        return 0
    return 1 if mv > 0 and bars[m][3] > max(b[1] for b in h) else -1 if mv < 0 and bars[m][3] < min(b[2] for b in h) else 0


def load_model(path: Path | str) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def record_line(model: dict, rule: int) -> str:
    """rule: your rule against the jump's side, +1 with it, 0 silent, -1 against it."""
    r = (model.get("trades") or {}).get("rule_agrees" if rule > 0 else "rule_silent") or {}
    if not r.get("n"):
        return "Not tested yet"
    rs = lambda v: f"{'+' if v >= 0 else '-'}₹{abs(v):,.0f}"                                                              # noqa: E731
    if rule > 0:
        return f"Tested: {r['n']} like this, {r['win_pct']:.0f}% won, {rs(r['avg_rs'])} a lot, but only {rs(r['without_best_10_rs'])} without the 10 best: not proven"
    return f"Tested: buying these lost, {rs(r['avg_rs'])} a lot over {r['n']}"


def message(j: dict, model: dict, held: list[dict]) -> tuple:
    up = j["side"] > 0
    mine = [l["name"] for l in held if l.get("qty") and l.get("kind") == ("PE" if up else "CE")]
    lines = [f"NIFTY {j['pts']:+.0f} points in {LOOK} minutes, {j['from']:,.0f} to {j['to']:,.0f}.",
             {1: f"Your rule agrees: {'calls' if up else 'puts'}.", 0: "Your rule has not turned this way yet.", -1: "Your rule still points the other way."}[j["rule"]]]
    if mine:
        lines.append(f"It runs against your {', '.join(mine)}: the coach says when to sell.")
    if j.get("entry"):
        lines.append(f"{j['name']} is ₹{j['entry']:.2f} now.")
    return (f"JUMP {'UP ▲' if up else 'DOWN ▼'} NIFTY {j['to']:,.0f} · heads-up, not a BUY", "\n".join(lines + [record_line(model, j["rule"]) + "."]), 5,
            "chart_with_upwards_trend" if up else "chart_with_downwards_trend")


def step(st: dict | None, now: datetime, bars: list[tuple], vol_pts: float | None, rule: int, L: dict, expiry: str | None, quote, lot: int, charge, held: list[dict], model: dict) -> tuple[dict, list]:
    """Once a minute. rule: +1 / -1 while your rule fires that way, else 0. L: trend_call.legs_of the chain; quote(keys) -> {key: (bid, ask)}."""
    day, m = now.strftime("%Y-%m-%d"), len(bars) - 1
    st = st if (st or {}).get("day") == day else {"day": day, "seen": -1, "list": [], "record": ((st or {}).get("record") or []) +
                                                  [{"day": st["day"], "rs": j["rs"], "rule": j["rule"]} for j in (st or {}).get("list") or [] if j.get("rs") is not None]}
    for j in st["list"]:                                                   # the paper trade of each jump, on the 2-hour call's exit rule
        if not j.get("entry") or j.get("rs") is not None:
            continue
        bid = ((quote([j["key"]]) or {}).get(j["key"]) or (None, None))[0] if j.get("key") else None
        bid = bid or (L.get((j["strike"], j["kind"])) or {}).get("bid")
        if bid:
            ret, late = bid / j["entry"] - 1, now.strftime("%H:%M") >= "15:15"
            j["now"], j["best"] = round(bid, 2), max(j.get("best") or 0.0, round(ret, 4))
            why = TC.exit_why(ret, j["best"], m - j["m"]) or ("TIME" if late else None)
            if why:
                j.update(why=why, exit=round(bid, 2), exit_at=now.strftime("%H:%M"), rs=round((bid - j["entry"]) * j["lot"] - charge(j["entry"] * j["lot"], bid * j["lot"])))
    out = []
    for i in range(max(st["seen"] + 1, m - LATE), m + 1):
        if st["list"] and i - st["list"][-1]["m"] < GAP:
            continue
        s = found(bars, i, vol_pts or 0)
        if not s:
            continue
        spot = bars[m][3]
        k, kind = int(round(spot / 50) * 50), "CE" if s > 0 else "PE"
        o = L.get((k, kind)) or {}
        ask = ((quote([o["key"]]) or {}).get(o["key"]) or (None, None))[1] if o.get("key") else None
        ask = ask or o.get("ask")
        j = {"m": i, "at": now.strftime("%H:%M"), "side": s, "from": round(bars[i - LOOK][3], 1), "to": round(bars[i][3], 1), "pts": round(bars[i][3] - bars[i - LOOK][3], 1), "rule": rule * s,
             "name": f"{k} {kind}", "strike": k, "kind": kind, "expiry": expiry, "key": o.get("key"), "entry": round(ask, 2) if ask else None, "lot": lot}
        st["list"].append(j)
        out.append(message(j, model, held))
    st["seen"] = max(st["seen"], m)
    return st, out


def public(st: dict | None, model: dict) -> dict | None:
    if not st:
        return None
    old = [r["rs"] for r in st.get("record") or []] + [j["rs"] for j in st["list"] if j.get("rs") is not None]
    T = model.get("trades") or {}
    return {"day": st["day"], "list": st["list"], "live": {"n": len(old), "won": sum(x > 0 for x in old), "total_rs": sum(old)},
            "tested": {"rule_agrees": T.get("rule_agrees"), "rule_silent": T.get("rule_silent"), "beforehand": model.get("beforehand")} if model else None}


def vol_points(turn: float | None) -> float | None:
    """A normal day's move in points, from the desk's turn level (day_exit.turn_points)."""
    return turn / DX.TURN if turn else None
