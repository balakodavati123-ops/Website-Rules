"""The desk's ONE trade call: one market view and one options plan, published as docs/data/trade_call.json and shown on Desk TV.

Every desk agent that forecasts NIFTY is a voter; each vote counts by its MEASURED record (tested days and hit rate), so an agent with no
record, or a record no better than a coin, is shown but carries no weight. The combined view feeds one plan for your INDmoney account:
  BUY     a call or put, sized from your F&O buying power (at most 2 lots), with the EPM target and stop,
  SWITCH  sell what you hold against the call and buy the better strike with the money it frees plus your buying power,
  EXIT    sell what the tested exit plan says to sell,
  HOLD    keep what you hold with its exit plan,
  WAIT    no tested edge now; the card still shows the one trade to take if you trade anyway.
The predicted path is not a straight line: it is the most typical of the 40 past days (since 2022) whose path so far looks most like
today's, tilted to end at the desk's predicted close; the other 39 are drawn faintly behind it. Measured facts behind the rules are in
quant/results/open_close.json (quant/run_open_close.py). A suggestion only: nothing here places an order.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import audit_trail as AT
import flow_agent as FA

IST = timezone(timedelta(hours=5, minutes=30))
OPEN_MIN = 555                                   # 09:15 as minutes of the day
GRID = [559 + 5 * k for k in range(75)]          # 5-minute marks: the closes of 09:19, 09:24, ... 15:29
EDGE, LEAN = 0.05, 0.03                          # a measured 55% (or 45%) is an edge worth a trade; 53% is a lean
MAX_LOTS = 2
ENTRY_FROM, ENTRY_TO = "09:45", "14:45"         # the first 30 minutes reverse the gap 56% of the time; no fresh buys late in the day
CARRY_FROM = "15:00"                             # from here an option held against the day's direction is a SELL, not an overnight hold
COOL_MIN = 30                                    # after a stop on calls (or puts), no new call (or put) for 30 minutes: no buying the same bet straight back
STUDY_PATH = Path(__file__).resolve().parents[1] / "quant" / "results" / "open_close.json"


def _study() -> dict:
    try:
        return json.loads(STUDY_PATH.read_text())
    except Exception:
        return {}


STUDY = _study()


def _f(x, d=0) -> str:
    return f"{x:,.{d}f}" if x is not None else "—"


# ---------------------------------------------------------------- history: the shape of every NIFTY session since 2022
def load_hist(db_dir: str) -> dict | None:
    """Every complete session's 5-minute closes as % from the previous close (S, days x 75) and its opening gap % (O)."""
    files = sorted(glob.glob(os.path.join(db_dir, "nifty50_1m_*.bin.gz")))
    if not files:
        return None
    a = np.concatenate([np.frombuffer(gzip.open(f).read(), dtype="<i4").reshape(-1, 5) for f in files])
    loc = a[:, 0].astype(np.int64) + 19800
    day, minute = loc // 86400, (loc % 86400) // 60 - OPEN_MIN
    keep = (minute >= 0) & (minute < 375)
    day, minute, op, cl = day[keep], minute[keep], a[keep, 1] / 100.0, a[keep, 4] / 100.0
    days, S, O, names = np.unique(day), [], [], []
    start = np.searchsorted(day, days)
    end = np.r_[start[1:], len(day)]
    prev = None
    for d, s, e in zip(days, start, end):
        if e - s < 360:
            continue
        c = np.full(375, np.nan)
        c[minute[s:e]] = cl[s:e]
        for i in range(375):
            if np.isnan(c[i]):
                c[i] = c[i - 1] if i else op[s]
        o = op[s] if minute[s] == 0 else c[0]
        if prev is not None:
            S.append((c[4::5] / prev - 1) * 100)
            O.append((o / prev - 1) * 100)
            names.append(datetime.fromtimestamp(int(d) * 86400, timezone.utc).strftime("%Y-%m-%d"))
        prev = c[374]
    return {"days": names[-750:], "S": np.array(S[-750:]), "O": np.array(O[-750:])}


# ---------------------------------------------------------------- the path: analog days, not a straight line
def analog(H: dict, now_min: float, prev_close: float, base: float, today: dict | None, p_up: float, k: int = 40) -> dict | None:
    """Paths to 15:30 from the k past sessions most like today. today: {minute of day: NIFTY close} for this session (None before the
    open; then base is the predicted open). Each path is scaled to today's volatility and tilted by the combined view's measured edge."""
    if not H or len(H["days"]) < k or not prev_close or not base:
        return None
    S, O = H["S"], H["O"]
    pts = sorted((m, v) for m, v in (today or {}).items() if m >= OPEN_MIN) if today else []
    live = bool(pts)
    gap = ((pts[0][1] if live else base) / prev_close - 1) * 100
    marks = [i for i, g in enumerate(GRID) if live and g <= now_min and g <= pts[-1][0]]
    c = marks[-1] if marks else -1
    if c >= 0:
        lookup = dict(pts)
        x = np.array([(_at(lookup, GRID[i]) / prev_close - 1) * 100 for i in range(c + 1)])
        dist = ((S[:, :c + 1] - x) ** 2).sum(1) + 2 * (O - gap) ** 2
    else:
        dist = (O - gap) ** 2
    idx = np.argsort(dist)[:k]
    if c >= 0:
        cont = (1 + S[idx, c + 1:] / 100) / (1 + S[idx, c:c + 1] / 100) - 1
        times = [float(now_min)] + GRID[c + 1:]
        v = 1.0
        if c >= 3:
            mine = np.abs(np.diff(x)).mean()
            theirs = np.abs(np.diff(S[idx, :c + 1], axis=1)).mean()
            v = float(min(1.8, max(0.6, mine / theirs))) if theirs > 0 else 1.0
    else:
        cont = (1 + S[idx] / 100) / (1 + O[idx, None] / 100) - 1
        times = [float(now_min) if live else float(OPEN_MIN)] + GRID
        v = 1.0
    if cont.shape[1] == 0:
        return None
    paths = base * (1 + v * cont)
    paths = np.c_[np.full(len(idx), base), paths]
    ramp = (np.array(times) - times[0]) / max(1.0, times[-1] - times[0])
    edge = 2 * p_up - 1
    move = float(np.median(np.abs(paths[:, -1] - base)))
    paths = paths + edge * move * ramp
    ends = paths[:, -1]
    p10, p50, p90 = (float(np.percentile(ends, q)) for q in (10, 50, 90))
    med = np.median(paths, axis=0)
    se = float(np.std(ends)) or 1.0
    sp = float(np.sqrt(np.mean((paths - med) ** 2))) or 1.0
    score = np.abs(ends - p50) / se + np.sqrt(np.mean((paths - med) ** 2, axis=1)) / sp
    b = int(np.argmin(score))
    glow = paths[b] + (p50 - ends[b]) * ramp
    return {"t": [round(t, 2) for t in times], "glow": [round(float(p), 1) for p in glow], "cloud": [[round(float(p), 1) for p in row] for row in paths],
            "p10": round(p10, 1), "p50": round(p50, 1), "p90": round(p90, 1), "like": H["days"][idx[b]], "analogs": [H["days"][i] for i in idx[:5]],
            "k": len(idx), "vol_scale": round(v, 2), "drift_pts": round(edge * move, 1), "up_share": round(float((ends > base).mean()), 2),
            "from": "live" if live else "open"}


def _at(lookup: dict, m: int) -> float:
    if m in lookup:
        return lookup[m]
    ks = [x for x in lookup if x <= m]
    return lookup[max(ks)] if ks else lookup[min(lookup)]


# ---------------------------------------------------------------- the agents' votes, weighted by what they have proven
def voter(name: str, direction: str | None, hit: float | None, days: int | None, note: str = "") -> dict:
    d = (direction or "").upper()
    d = "UP" if d in ("UP", "BULLISH", "RISE") else "DOWN" if d in ("DOWN", "BEARISH", "FALL") else "SIDEWAYS"
    proven = bool(hit and days and days >= 20 and hit > 50 and d != "SIDEWAYS")
    w = math.sqrt(min(int(days or 0), 500)) if proven else 0.0
    p = (hit / 100 if d == "UP" else 1 - hit / 100) if proven else 0.5
    why = ("" if proven else "no tested record yet" if not days or days < 20 else "its record is no better than a coin" if hit and hit <= 50 else "no direction")
    return {"name": name, "direction": d, "hit": hit, "days": days, "weight": round(w, 1), "p_up": round(p, 3), "note": note, "unweighted": why}


def consensus(voters: list[dict]) -> dict:
    """The combined chance NIFTY rises over the horizon: an average of the proven voters (they share inputs, so their edges are not added up)."""
    tw = sum(v["weight"] for v in voters)
    p = 0.5 + (sum(v["weight"] * (v["p_up"] - 0.5) for v in voters) / tw if tw else 0.0)
    e = abs(p - 0.5)
    return {"p_up": round(p, 3), "direction": "UP" if p >= 0.5 + LEAN else "DOWN" if p <= 0.5 - LEAN else "SIDEWAYS",
            "strength": "edge" if e >= EDGE else "lean" if e >= LEAN else "none", "voters": voters,
            "right_in_100": round(100 * max(p, 1 - p)), "proven": sum(1 for v in voters if v["weight"] > 0)}


# ---------------------------------------------------------------- the one plan for your account
def _row(chain: dict, k: float) -> dict | None:
    return next((r for r in chain.get("rows") or [] if abs(float(r["k"]) - k) < 0.01), None)


def candidate(chain: dict, direction: str, horizon: str) -> dict | None:
    """The one option to buy for the view: at the money (our tests: ATM or one strike in the money beat out-of-the-money), this week's expiry."""
    if direction not in ("UP", "DOWN") or not chain.get("rows"):
        return None
    side = "ce" if direction == "UP" else "pe"
    r = _row(chain, float(chain.get("atm") or 0))
    o = (r or {}).get(side) or {}
    px = o.get("ask") or o.get("ltp")
    if not px:
        return None
    e = (o.get("epm") or {}).get(horizon) or {}
    return {"strike": float(r["k"]), "kind": side.upper(), "expiry": chain.get("expiry"), "px": round(float(px), 2), "key": o.get("key"),
            "target": e.get("target"), "stop": e.get("stop"), "gain_rs": e.get("gain_rs"), "loss_rs": e.get("loss_rs"), "horizon": horizon}


def trend_gates(trend: dict, side: int, hm: str, session: str, days_left: int | None) -> list[dict]:
    """The 2-hour call (backend/trend_call.py) as checks on a BUY: since 23 Dec 2026 your rule and that call must agree at the moment it
    fires. Your rule alone, bought at 09:45-11:45, lost on 2023-2026 option prices; the two together made money."""
    a, b = trend.get("window") or ("11:46", "13:59")
    sc, word = trend.get("score"), {1: "up", -1: "down"}
    if trend.get("buy") and trend.get("side") == side and hm > trend.get("late", "99:99"):
        now, ok = f"{word[side]} since {trend['at']}: too late to chase, wait for the next one", False
    elif trend.get("buy") and trend.get("side") == side:
        now, ok = f"{word[side]} since {trend['at']}, to {trend['until']}", True
    elif trend.get("side"):
        now, ok = f"{word[trend['side']]} since {trend['at']}" + (f", paper only: {trend['why_paper']}" if trend.get("why_paper") else ""), False
    elif trend.get("fired"):
        now, ok = f"today's BUY ({trend.get('at')}) is done; the next trades run on paper", False
    else:
        now, ok = ("not read yet" if sc is None else f"reads {sc:+.2f}, fires at ±0.50") + (f", from {a}" if session == "live" and hm < a else ""), False
    if trend.get("flip") and trend.get("side") == side:
        now = f"your rule turned {word[side]} at {trend['at']}" + ("" if ok else ": too late to chase, wait for the next one")
    g = [{"id": "trend", "label": f"The 2-hour call fires the same way ({a}–{b}), or your rule turns round", "ok": ok, "now": now}]
    if days_left is not None:
        g.append({"id": "days", "label": "3 or more days to expiry", "ok": days_left >= 3, "now": f"{days_left} left"})
    return g


def buy_gates(cs: dict, cand: dict | None, capital: float | None, hm: str, session: str, expiry_today: bool, same_side: bool,
              rebuy: str | None = None) -> list[dict]:
    """The checks a BUY must pass, each with where it stands now, so the card can say exactly why there is no BUY.
    ok is True (passes), False (blocks) or None (unknown, e.g. INDmoney not connected)."""
    need = round(50 + 100 * EDGE)
    side = "up" if cs["p_up"] >= 0.5 else "down"
    g = [{"id": "edge", "label": f"Agents at {need} in 100 or better", "ok": cs["strength"] == "edge",
          "now": f"{cs['right_in_100']} in 100 {side}" + (" (a lean)" if cs["strength"] == "lean" else " (a coin is 50)" if cs["strength"] == "none" else "")},
         {"id": "time", "label": f"Between {ENTRY_FROM} and {ENTRY_TO} IST", "ok": session == "live" and ENTRY_FROM <= hm <= ENTRY_TO,
          "now": hm if session == "live" else "market closed"},
         {"id": "expiry", "label": "Not on expiry day", "ok": not expiry_today, "now": "options expire today" if expiry_today else "ok"}]
    if cand:
        per_lot = cand["px"] * cand.get("lot", 65)
        needed = math.ceil(per_lot / 0.9)
        g.append({"id": "money", "label": "Money for 1 lot", "ok": None if capital is None else capital >= needed,
                  "now": "INDmoney not connected" if capital is None else f"Rs {_f(capital)} of Rs {_f(needed)} needed", "needed_rs": needed})
        g.append({"id": "side", "label": "Not already holding that side", "ok": not same_side, "now": f"you hold a {cand['kind']}" if same_side else "ok"})
        g.append({"id": "rebuy", "label": "Not a rebuy right after a stop", "ok": not rebuy, "now": rebuy or "ok"})
    return g


def _stopped_side(exitb: dict, kind: str, now: datetime) -> str | None:
    """When a position of this kind had its stop trade in the last COOL_MIN minutes (today), the time it traded."""
    last = None
    for p in exitb.get("positions") or []:
        if p.get("kind") != kind or not p.get("stop_at"):
            continue
        try:
            t = datetime.fromisoformat(str(p["stop_at"]))
        except ValueError:
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=IST)
        if t.date() == now.date() and timedelta(0) <= now - t < timedelta(minutes=COOL_MIN) and (last is None or t > last):
            last = t
    return last.strftime("%H:%M") if last else None


def rule_view(rule: dict, cs: dict) -> dict:
    """Your breadth-and-flow rule (backend/flow_agent.py) in the shape plan() reads: it alone decides the side and whether to buy."""
    lean = rule.get("direction") if rule.get("fire") else rule.get("lean")
    return {**cs, "direction": rule["direction"] if rule.get("fire") else "SIDEWAYS", "strength": "edge" if rule.get("fire") else "none",
            "p_up": 0.6 if lean == "UP" else 0.4 if lean == "DOWN" else 0.5, "rule": rule}


def carry_why(kind: str, spot: float | None, day_open: float | None, hm: str, session: str) -> str | None:
    """From 15:00: why an option you hold should not be carried overnight, or None. An at-the-money option held to the next morning against
    the day's direction lost Rs 506 a lot on average (964 nights since 2023, quant/run_trend_call.py); with the day's direction +Rs 184."""
    if session != "live" or hm < CARRY_FROM or not spot or not day_open or spot == day_open:
        return None
    if (spot > day_open) == (kind == "CE"):
        return None
    return (f"do not carry it: NIFTY is {'up' if spot > day_open else 'down'} {abs(spot - day_open):,.0f} points from the open, and options held overnight against the day "
            "lost ₹506 a lot on average by the next morning")


def plan(cs: dict, chain: dict | None, broker: dict | None, exitb: dict | None, now: datetime, session: str, rule: dict | None = None,
         trend: dict | None = None, spot: float | None = None, day_open: float | None = None, quiet: set | None = None,
         straddle: dict | None = None, said: set | None = None) -> dict:
    """straddle: {position key: the position coach's leg} for a call and a put held together: the pair rule (backend/leg_coach.py) runs those,
    not the direction, so this card says what the coach says.
    said: the names your phone was told to SELL today because of the 2-hour call: they stay a SELL while you hold them."""
    if rule is not None:
        cs = rule_view(rule, cs)
    R = cs.get("rule")
    chain, broker, exitb = chain or {}, broker or {}, exitb or {}
    hm, today = now.strftime("%H:%M"), now.strftime("%Y-%m-%d")
    lot = int(chain.get("lot") or 65)
    bp = float(broker.get("buying_power") or 0) if broker.get("ok") else None
    advice = {}
    for p in exitb.get("positions") or []:                       # matched by contract; the plan may mark a position closed after hours
        advice[str(p.get("security_id"))] = advice[str(p.get("key"))] = p
    held = [p for p in broker.get("open") or [] if str(p.get("symbol", "NIFTY")).upper().startswith("NIFTY") and p.get("kind") in ("CE", "PE") and float(p.get("qty") or 0) > 0]
    steps, freed, why = [], 0.0, []
    tside = (trend or {}).get("side") or 0
    wrong = (trend or {}).get("against", -tside)                      # +1: calls are against the 2-hour call, -1: puts; for its whole two hours
    d, strength = cs["direction"], cs["strength"]
    # a BUY that went to your phone stands on this card for its ten minutes, also when your rule falls silent for a minute (never when it says the other side)
    stand = bool((trend or {}).get("buy") and tside and hm <= str(trend.get("late") or "") and d not in (("DOWN",) if tside > 0 else ("UP",)))
    if stand:
        d, strength = "UP" if tside > 0 else "DOWN", "edge"
        cs = {**cs, "direction": d, "strength": strength, "p_up": 0.6 if tside > 0 else 0.4}
    for p in held:
        a = advice.get(str(p.get("security_id"))) or advice.get(f"NIFTY|{p.get('expiry')}|{int(float(p.get('strike') or 0))}|{p.get('kind')}") or {}
        qty, ltp = float(p["qty"]), float(p.get("ltp") or a.get("ltp") or 0)
        val = qty * ltp
        ad = (a.get("advice") or {})
        against = (p["kind"] == "CE" and d == "DOWN") or (p["kind"] == "PE" and d == "UP")
        name = f"NIFTY {_f(float(p.get('strike') or 0))} {p['kind']} {str(p.get('expiry') or '')[5:]}"
        base = {"name": name, "qty": int(qty), "lots": int(qty // lot) if lot else None, "px": ltp, "value_rs": round(val), "pnl_rs": p.get("pnl"),
                "stop": a.get("stop"), "target": a.get("target"), "security_id": p.get("security_id"),
                "kind": p["kind"], "strike": float(p.get("strike") or 0), "expiry": str(p.get("expiry") or "")}
        if ad.get("action") == "SELL":
            steps.append({**base, "do": "SELL", "on_stop": True, "why": "exit plan: " + str(ad.get("why") or "")})
            freed += val
        elif f"NIFTY|{p.get('expiry')}|{int(float(p.get('strike') or 0))}|{p.get('kind')}" in (straddle or {}):
            leg = straddle[f"NIFTY|{p.get('expiry')}|{int(float(p.get('strike') or 0))}|{p.get('kind')}"] or {}
            sell = leg.get("action") == "SELL"
            steps.append({**base, "do": "SELL" if sell else "HOLD", "on_coach": True, "stop": leg.get("level_down"), "why": "one leg of your straddle or strangle: " + (leg.get("why") or "both legs are run together")})
            freed += val if sell else 0
        elif wrong and (p["kind"] == "CE") == (wrong > 0):
            steps.append({**base, "do": "SELL", "on_trend": True, "head": trend.get("against_head"), "why": trend.get("against_note") or
                          f"it bets against the 2-hour call ({'up' if wrong < 0 else 'down'} since {trend['at']}, to {trend.get('against_until') or trend['until']}): "
                          "an option on the wrong side of it lost ₹416 a lot on average in the next two hours"})
            freed += val
        elif name in (said or set()):
            steps.append({**base, "do": "SELL", "on_trend": True, "why": "it was a SELL when the 2-hour call fired against it, and you still hold it"})
            freed += val
        elif against and strength == "edge":
            steps.append({**base, "do": "SELL", "why": (f"it bets against your rule: the 50 stocks and the option flow say {'calls' if d == 'UP' else 'puts'}" if R else
                                                        f"it bets against the desk's call ({cs['right_in_100']} in 100 that NIFTY goes {d.lower()})") + "; its money buys the better side"})
            freed += val
        elif f"NIFTY|{p.get('expiry')}|{int(float(p.get('strike') or 0))}|{p.get('kind')}" not in (quiet or set()) and carry_why(p["kind"], spot, day_open, hm, session):
            steps.append({**base, "do": "SELL", "on_carry": True, "why": carry_why(p["kind"], spot, day_open, hm, session)})
            freed += val
        else:
            steps.append({**base, "do": "HOLD", "why": ("exit plan: " + str(ad.get("why") or "keep it with its stop")) + (" · note: it is against the desk's lean" if against and strength == "lean" else "")})
    horizon = "today" if hm < "14:00" and session == "live" else "session"
    side = d if d in ("UP", "DOWN") else "UP" if cs["p_up"] > 0.5 else "DOWN" if cs["p_up"] < 0.5 else None    # the lean side, however small
    cand = candidate(chain, side, horizon) if side else None
    te = (trend or {}).get("entry")
    if te and tside == (1 if side == "UP" else -1):                       # the 2-hour call names the option: the same one here
        same_x = str(chain.get("expiry")) == str(te["expiry"])
        o = ((_row(chain, float(te["strike"])) or {}).get(te["kind"].lower()) or {}) if same_x else {}
        cand = {"strike": float(te["strike"]), "kind": te["kind"], "expiry": te["expiry"], "px": round(float(o.get("ask") or te["entry"]), 2), "key": te.get("key"),
                "target": te.get("target"), "stop": te.get("stop"), "until": te.get("until"), "gain_rs": None, "loss_rs": None, "horizon": horizon}
    capital = (bp or 0) + freed
    if cand:
        per_lot = cand["px"] * lot
        cand["lot"], cand["cost_per_lot"] = lot, round(per_lot)
        cand["lots"] = int(max(0, min(MAX_LOTS, math.floor(0.9 * capital / per_lot)))) if bp is not None and per_lot > 0 else None
        if (trend or {}).get("flip") and cand["lots"]:                     # a small record: one lot, as the phone message says
            cand["lots"] = 1
        cand["max_loss_rs"] = round((cand["px"] - cand["stop"]) * lot * (cand["lots"] or 1)) if cand.get("stop") else None
    expiry_today = (cand or chain).get("expiry") == today
    window = session == "live" and ENTRY_FROM <= hm <= ENTRY_TO
    same_side = any(s["do"] == "HOLD" and cand and s.get("kind") == cand["kind"] for s in steps) if cand else False
    # never sell an option and buy the same one back (the 21 Dec glitch: "switch 25,700 PE to 25,700 PE, cheaper"), and no new option on a
    # side whose stop just traded: buying it back lower is averaging down, which the exit plan rules out
    same = next((s for s in steps if cand and s.get("kind") == cand["kind"] and abs((s.get("strike") or 0) - cand["strike"]) < 0.01
                 and s.get("expiry") == str(cand.get("expiry") or "")), None) if cand else None
    stop_now = next((s for s in steps if cand and s["do"] == "SELL" and s.get("on_stop") and s.get("kind") == cand["kind"]), None) if cand else None
    cool = _stopped_side(exitb, cand["kind"], now) if cand else None
    rebuy = None
    if same and same["do"] == "SELL":
        rebuy = f"{same['name']} is being sold on its stop: the desk does not buy the same option back cheaper"
    elif stop_now:
        rebuy = f"{stop_now['name']} is being sold on its stop: no new {'call' if cand['kind'] == 'CE' else 'put'} in the same move"
    elif cool:
        rebuy = f"a {'call' if cand['kind'] == 'CE' else 'put'} stop traded at {cool}: no new one for {COOL_MIN} minutes"
    tg = []
    if trend is not None and session == "live":
        left = (datetime.fromisoformat(str(cand["expiry"])).date() - now.date()).days if cand and cand.get("expiry") else None
        tg = trend_gates(trend, 1 if side == "UP" else -1, hm, session, left) if side else trend_gates(trend, 0, hm, session, left)
    take = bool(cand and strength == "edge" and d == side and window and not expiry_today and (cand["lots"] or 0) >= 1 and not same_side
                and not same and not rebuy and all(g["ok"] for g in tg))
    if take:
        steps.append({"do": "BUY", "name": f"NIFTY {_f(cand['strike'])} {cand['kind']} {str(cand['expiry'])[5:]}", "qty": cand["lots"] * lot, "lots": cand["lots"],
                      "px": cand["px"], "value_rs": round(cand["lots"] * cand["px"] * lot), "stop": cand.get("stop"), "target": cand.get("target"),
                      "why": (f"your rule turned to {'calls' if tside > 0 else 'puts'} at {trend['at']}: the switch, one lot" if (trend or {}).get("flip") else R.get("why") if R and R.get("fire") else
                              f"the 2-hour call fired {'up' if tside > 0 else 'down'} at {trend['at']}, with your rule" if stand else f"the desk's call: {cs['right_in_100']} in 100 that NIFTY goes {d.lower()}")})
    sells, buys, holds = (any(s["do"] == x for s in steps) for x in ("SELL", "BUY", "HOLD"))
    action = "SWITCH" if sells and buys else "EXIT" if sells else "BUY" if buys else "HOLD" if holds else "WAIT"
    # plain reasons
    if R:
        if not R.get("fire") and not stand:
            why.append(R.get("why") or "Your rule has not fired.")
    elif strength == "none":
        why.append(f"No tested edge right now: the proven agents together say {cs['right_in_100']} in 100, a coin is 50."
                   + (f" If you trade anyway, the lean {'from the open ' if session != 'live' else ''}is {'up: a call' if side == 'UP' else 'down: a put'}." if side else ""))
    elif strength == "lean" and not R:
        why.append(f"A lean, not an edge: {cs['right_in_100']} in 100 that NIFTY goes {d.lower()}. The desk trades at 55 or better.")
    if trend is not None and session == "live" and strength == "edge" and not take and tg and not tg[0]["ok"]:
        why.append(f"Your rule says {'calls' if d == 'UP' else 'puts'}, but no buy yet: the 2-hour call {tg[0]['now']}. Your rule alone before 11:45 lost on 2023–2026 prices; with the 2-hour call it made ₹518 a lot on average.")
    if session != "live":
        why.append("Market closed: this is the plan for the next session. No buying in the first 30 minutes: they reverse the opening gap "
                   f"{(STUDY.get('rest_of_day') or {}).get('first30_fades_gap_pct', 56)}% of the time.")
    elif hm < ENTRY_FROM:
        why.append(f"Opening 30 minutes: no fresh buys before {ENTRY_FROM} (they reverse the gap {(STUDY.get('rest_of_day') or {}).get('first30_fades_gap_pct', 56)}% of the time).")
    elif hm > ENTRY_TO:
        why.append(f"After {ENTRY_TO}: no fresh buys; too little time for an option bought now to pay for its cost.")
    if expiry_today:
        why.append("This week's options expire today: the desk never buys options that expire the same day.")
    if same_side:
        why.append("You already hold this side: no doubling up.")
    elif same and same["do"] == "HOLD":
        why.append("You already hold this option.")
    if rebuy:
        why.append(f"No rebuy: {rebuy}.")
    if cand and cand["lots"] == 0:
        why.append(f"One lot costs Rs {_f(cand['cost_per_lot'])}, more than 90% of the money available (Rs {_f(capital)}).")
    head = {"SWITCH": "Switch to the better side", "EXIT": "Sell what the plan says to sell", "BUY": "Buy now",
            "HOLD": "Hold what you have", "WAIT": "Wait: no trade now"}[action]
    gates = buy_gates(cs, cand, capital if bp is not None else None, hm, session, expiry_today, same_side, rebuy)
    gates[1:1] = tg
    if R:
        b, f = R.get("breadth") or {}, R.get("flow") or {}
        stats = f"{b.get('w_up', 0):.0f}% of weight up, {b.get('top10_up', 0)}/10 heavy up, flow {f.get('score', 0):+.2f}" if b and f else ""
        if R.get("fire"):
            now_ = f"{'calls' if R.get('direction') == 'UP' else 'puts'}: {stats}"
        elif R.get("state") == "closed":
            now_ = "market closed: it reads again from 09:15"
        elif R.get("state") == "waiting" or not stats:
            now_ = "no live data for today yet"
        else:
            now_ = f"no trade: {(R.get('missing') or ['waiting'])[0]} · {stats}"
        gates[0] = {"id": "edge", "label": "Your rule: the 50 stocks and the option flow agree", "ok": bool(R.get("fire")) or stand,
                    "now": now_ if R.get("fire") or not stand else f"{'calls' if tside > 0 else 'puts'} when the BUY went out at {trend['at']}; silent this minute, not against it"}
    return {"action": action, "headline": head, "steps": steps, "candidate": cand, "if_you_trade": None if take or rebuy or same or (R and not R.get("fire")) else cand, "why": why, "gates": gates,
            "capital": {"buying_power": bp, "freed_by_sells": round(freed), "available": round(capital) if bp is not None else None, "lot": lot, "max_lots": MAX_LOTS},
            "entry_window": f"{ENTRY_FROM}-{ENTRY_TO}"}


# ---------------------------------------------------------------- the live record: every prediction is scored at the close
def remember(st: dict, now: datetime, call: dict, ai: dict | None) -> None:
    """Keep today's predictions to score at the close: the predicted open (latest before 09:15) and the 09:45 view of the close."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    rec = st.setdefault("today", {})
    if rec.get("day") != day:
        rec.clear()
        rec["day"] = day
    op = call.get("open") or {}
    if hm < "09:15" and op.get("pts") is not None:
        rec["open_pts"] = op["pts"]
    if hm < "09:15" and ai and ai.get("day") == day and (ai.get("open") or {}).get("pts") is not None:
        rec["ai_open_pts"] = float(ai["open"]["pts"])
    cl = call.get("close") or {}
    if call.get("session") == "live" and hm >= "09:45" and "close_p50" not in rec and cl.get("p50"):
        rec.update(close_from=cl.get("from_px"), close_p50=cl["p50"], close_p10=cl.get("p10"), close_p90=cl.get("p90"), dir=call["view"]["direction"], at=hm)
        if ai and ai.get("day") == day and ai.get("direction"):
            rec["ai_dir"] = str(ai["direction"]).upper()


def score(st: dict, day: str, prev_close: float | None, open_px: float | None, close_px: float | None) -> dict | None:
    """After the close: how today's predictions did. Returns the new record row once per day."""
    rec = st.get("today") or {}
    done = st.setdefault("record", [])
    if rec.get("day") != day or any(r["day"] == day for r in done) or not close_px:
        return None
    row = {"day": day}
    if rec.get("open_pts") is not None and prev_close and open_px:
        act = open_px - prev_close
        row.update(open_pred=rec["open_pts"], open_act=round(act, 1), open_right=bool(abs(act) > 1 and (act > 0) == (rec["open_pts"] > 0)))
    if rec.get("ai_open_pts") is not None and prev_close and open_px:
        act = open_px - prev_close
        row.update(ai_open_pred=rec["ai_open_pts"], ai_open_right=bool(abs(act) > 1 and (act > 0) == (rec["ai_open_pts"] > 0)))
    if rec.get("close_p50") and rec.get("close_from"):
        mv = close_px - rec["close_from"]
        row.update(close_pred=rec["close_p50"], close_act=round(close_px, 1), inside=bool(rec["close_p10"] <= close_px <= rec["close_p90"]))
        if rec.get("dir") in ("UP", "DOWN"):
            row["dir_right"] = (mv > 0) == (rec["dir"] == "UP")
        if rec.get("ai_dir") in ("UP", "DOWN", "BULLISH", "BEARISH"):
            row["ai_right"] = (mv > 0) == (rec["ai_dir"] in ("UP", "BULLISH"))
    if len(row) == 1:
        return None
    done.append(row)
    st["record"] = done[-250:]
    return row


def record_summary(st: dict) -> dict:
    r = st.get("record") or []
    def cnt(k):
        xs = [x[k] for x in r if k in x]
        return {"right": sum(xs), "of": len(xs), "pct": round(100 * sum(xs) / len(xs), 1) if xs else None}
    return {"open": cnt("open_right"), "close_direction": cnt("dir_right"), "close_in_range": cnt("inside"), "ai": cnt("ai_right"), "ai_open": cnt("ai_open_right"), "days": len(r)}


# ---------------------------------------------------------------- everything together
# ---------------------------------------------------------------- your rule, scored live on real option prices
def flow_track(st: dict, now: datetime, rule: dict | None, chain: dict | None, session: str) -> None:
    """Paper-follow every signal of your breadth-and-flow rule on the live chain: buy 1 lot of the at-the-money option at the ask when it
    fires (09:45-14:45, not on expiry day), sell at the bid when the rule turns the other way or at 15:25. Charges included. Never an order."""
    chain = chain or {}
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    rows = {float(r["k"]): r for r in chain.get("rows") or [] if r.get("k") is not None}
    lot = int(chain.get("lot") or 65)
    op = st.get("flow_open")

    def quote(t: dict, side: str) -> float | None:
        o = (rows.get(float(t["strike"])) or {}).get(t["kind"].lower()) or {}
        v = o.get("bid" if side == "S" else "ask") or o.get("ltp")
        return float(v) if v else None

    def close(t: dict, px: float | None, why: str) -> None:
        px = px if px is not None else t.get("last_bid")
        if px is None:
            st["flow_open"] = None
            return
        chg = AT.order_charges("BUY", t["entry"] * lot) + AT.order_charges("SELL", px * lot)
        sp_out = float(chain.get("spot") or t.get("last_spot") or t["spot"])
        row = {"day": t["day"], "at": t["at"], "out": hm if t["day"] == day else "close", "dir": t["dir"], "name": f"NIFTY {_f(t['strike'])} {t['kind']}",
               "entry": t["entry"], "exit": round(px, 2), "why_out": why, "spot_in": t["spot"], "spot_out": round(sp_out, 2),
               "pnl_rs": round((px - t["entry"]) * lot - chg), "right": (sp_out > t["spot"]) == (t["dir"] == "UP")}
        st.setdefault("flow_trades", []).append(row)
        st["flow_trades"] = st["flow_trades"][-250:]
        st["flow_open"] = None

    if op and op.get("day") != day:
        close(op, None, "the session ended")
        op = None
    if op:
        b = quote(op, "S")
        if b:
            op["last_bid"], op["last_spot"] = b, float(chain.get("spot") or op.get("last_spot") or op["spot"])
        flip = bool(rule and rule.get("fire") and rule.get("direction") != op["dir"])
        if flip or hm >= "15:25":
            close(op, b, "the rule turned the other way" if flip else "15:25: out before the close")
            op = None
    if not op and rule and rule.get("fire") and session == "live" and ENTRY_FROM <= hm <= ENTRY_TO and chain.get("expiry") != day and rows and hm < "15:25":
        kind = "CE" if rule["direction"] == "UP" else "PE"
        t = {"day": day, "at": hm, "dir": rule["direction"], "strike": float(chain.get("atm") or 0), "kind": kind, "spot": float(chain.get("spot") or 0)}
        a = quote(t, "B")
        if a and t["strike"]:
            t["entry"] = round(a, 2)
            st["flow_open"] = t


def flow_summary(st: dict) -> dict:
    tr = st.get("flow_trades") or []
    won = [t for t in tr if t["pnl_rs"] > 0]
    return {"trades": len(tr), "won": len(won), "won_pct": round(100 * len(won) / len(tr), 1) if tr else None,
            "net_rs": sum(t["pnl_rs"] for t in tr), "right_pct": round(100 * sum(1 for t in tr if t["right"]) / len(tr), 1) if tr else None,
            "last": tr[-10:][::-1], "open": st.get("flow_open")}


def agents_vs_rule(rule: dict, voters: list[dict], macro: dict | None, ema: dict | None, close: dict | None, spot: float | None) -> dict:
    """Are the agents with your rule? Each agent's lean now, and whether it agrees with what your rule says. Opinions stay opinions:
    only your rule (through the one trade) and the desks it leads buy anything."""
    side = FA.side_of(rule.get("direction")) if rule.get("fire") else 0
    lean_ = FA.side_of((rule.get("last") or {}).get("direction") if rule.get("state") != "live" else rule.get("lean"))
    rows = []

    def add(name: str, lean, says: str, record: str | None = None) -> None:
        s_ = FA.side_of(lean)
        cut = says if len(says) <= 200 else (says[:200].rsplit(". ", 1)[0] + "." if ". " in says[:200] else says[:197] + "...")
        rows.append({"name": name, "lean": "UP" if s_ > 0 else "DOWN" if s_ < 0 else "NONE", "says": cut, "record": record,
                     "agrees": None if not side or not s_ else s_ == side})
    for v in voters:
        rec = (f"right {v['hit']}% of {v['days']} tested days" if v.get("hit") and v.get("days") else v.get("unweighted") or None)
        note = v.get("note") or ""
        if rec and v.get("hit") and f"{v['hit']}%" in note:      # the note already gives the record: say it once
            rec = None
        add(v["name"], v["direction"], note, rec)
    cz = (macro or {}).get("caution") or {}
    if cz.get("level"):
        add("News shock watch", cz.get("side") or "DOWN", str(cz.get("text") or "").split(". ")[0] + ".", "a warning, not a forecast: it does not say how far NIFTY falls")
    if close and close.get("p50") and spot:
        d_ = float(close["p50"]) - float(spot)
        add("Predicted close (similar past days)", "UP" if d_ > 5 else "DOWN" if d_ < -5 else None, f"close near {close['p50']:,.0f} ({d_:+.0f} pts)",
            "right about half the time: a range, not a call")
    en = ((ema or {}).get("today") or {}).get("now") or {}
    desks = [{"name": "The one trade (Desk TV)", "status": "follows your rule only"},
             {"name": "EMA9/VWAP desk", "status": ("buys only when your rule says the same side" if FA.RULE_LEADS else "trades its own crossovers"),
              "lean": "UP" if "above" in str(en.get("side")) else "DOWN" if "below" in str(en.get("side")) else "NONE", "says": en.get("side") or ""},
             {"name": "Setup engine (spreads)", "status": "sets up only when your rule says the same side" if FA.RULE_LEADS else "uses the live call"},
             {"name": "Straddle desk", "status": "on: one paper straddle every trading day (calls and puts together, so not a direction call)"}]
    agree, against = sum(1 for r in rows if r["agrees"] is True), sum(1 for r in rows if r["agrees"] is False)
    return {"side": "UP" if side > 0 else "DOWN" if side < 0 else "NONE", "lean": "UP" if lean_ > 0 else "DOWN" if lean_ < 0 else "NONE",
            "opinions": rows, "agree": agree, "against": against, "desks": desks, "rule_leads": FA.RULE_LEADS}


def build(now: datetime, macro: dict | None, fno_view: dict | None, decisions: dict | None, forecast: dict | None, ai: dict | None, chain: dict | None,
          broker: dict | None, exitb: dict | None, today_px: dict | None, hist: dict | None, st: dict, flow: dict | None = None, ema: dict | None = None,
          trend: dict | None = None, day_open: float | None = None, quiet: set | None = None, straddle: dict | None = None) -> dict:
    macro, fv, ai = macro or {}, (fno_view or {}), ai or {}
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    nifty = macro.get("nifty") or {}
    live = macro.get("session") == "open" or (not macro.get("session") and now.weekday() < 5 and "09:15" <= hm <= "15:30" and bool(today_px))
    session = "live" if live else "closed"
    spot = float(nifty.get("last") or (chain or {}).get("spot") or 0) or None
    prev_close = float(nifty.get("prev") or 0) or None if live else spot          # after the close, today's close is the base for tomorrow
    # the voters
    vs = []
    c = macro.get("call") or {}
    if live and macro.get("day") == day and c.get("direction"):
        vs.append(voter("Live call · all factors", c["direction"], c.get("hit"), c.get("tested_days"), c.get("measured", "")))
    p = fv.get("prediction") or {}
    if live and fv.get("day") == day and p.get("direction") and not (c and abs(float(p.get("hit") or 0) - float(c.get("hit") or 0)) < 1.5 and p.get("basis") == c.get("basis")):
        vs.append(voter("Momentum since the open (NIFTY Today)", p["direction"], p.get("hit"), None, p.get("measured", "")))
    po = macro.get("pre_open") or {}
    if not live and po.get("direction"):
        vs.append(voter("Pre-open model · the day after the open", po["direction"], po.get("open_to_close_hit"), po.get("tested_days"),
                        f"calls the gap right {po.get('hit')}% of {po.get('tested_days')} tested days; after the open only {po.get('open_to_close_hit')}%"))
    fc = ((forecast or {}).get("views") or {}).get("Nifty 50") or {}
    frec = ((forecast or {}).get("record") or {}).get("Nifty 50") or {}
    if (forecast or {}).get("day") == day and fc.get("bias"):
        vs.append(voter("Morning forecast (08:45)", fc["bias"], frec.get("direction"), frec.get("days"), f"right on direction {frec.get('direction')}% of {frec.get('days')} days"))
    rs = record_summary(st)
    if ai.get("direction") and (str(ai.get("day")) == day if live else str(ai.get("day") or "") >= day):        # its call for this session (or the next one)
        a_ = rs["ai"]
        vs.append(voter("AI strategist (Claude, thinks it through each hour)", ai.get("direction"), a_["pct"], a_["of"], str(ai.get("why") or "")[:300]))
    pre = consensus(vs)
    # the analog days vote with their own measured record (about a coin)
    path = None
    if hist and spot:
        today_pts = today_px if live else None
        if live:
            base = spot
        else:
            base = (spot or 0) * (1 + float(po.get("pct") or 0) / 100) if po.get("pct") is not None else spot
        now_min = now.hour * 60 + now.minute + now.second / 60 if live else OPEN_MIN
        path = analog(hist, now_min, prev_close or spot, base, today_pts, pre["p_up"])
        if path:
            cut = "09:30" if now_min < 585 else "09:45" if now_min < 615 else "10:15" if now_min < 675 else "11:15" if now_min < 795 else "13:15"
            ar = (STUDY.get("analog_rest_of_day") or {}).get(cut) or {}
            vs.append(voter("Similar past days (40 most alike since 2022)", "UP" if path["up_share"] > 0.5 else "DOWN" if path["up_share"] < 0.5 else "SIDEWAYS",
                            ar.get("right_pct"), ar.get("days"), f"{round(path['up_share'] * 100)}% of them rose from here; tested right {ar.get('right_pct')}% of {ar.get('days')} days"))
    cs = consensus(vs)
    said = {x.split("|", 2)[2] for x in st.get("told") or [] if x.startswith(f"{day}|on_trend|")}
    pl = plan(cs, chain, broker, exitb, now, session, rule=flow, trend=trend, spot=spot, day_open=day_open, quiet=quiet, straddle=straddle, said=said)
    if flow is not None:
        flow_track(st, now, flow, chain, session)
    gapst = STUDY.get("gap") or {}
    open_ = None
    if not live and po.get("pct") is not None and spot:
        open_ = {"pts": round(spot * float(po["pct"]) / 100, 1), "px": round(spot * (1 + float(po["pct"]) / 100), 1), "pct": po["pct"], "hit": po.get("hit"),
                 "tested_days": po.get("tested_days"), "inputs": [i.get("name") + f" {i.get('chg_pct'):+.2f}%" for i in (po.get("inputs") or [])[:4] if i.get("chg_pct") is not None],
                 "note": f"Tested since 2023 with the US close alone: the gap's direction was right {gapst.get('direction_right_pct', 71)}% of days, "
                         f"{gapst.get('big_expected_right_pct', 84)}% when a gap over 0.25% was expected."}
    close = {"p50": path["p50"], "p10": path["p10"], "p90": path["p90"], "from_px": spot, "like": path["like"]} if path else None
    fh = STUDY.get("first_half_hour") or {}
    out = {"at": now.isoformat(timespec="seconds"), "day": day, "session": session, "spot": spot, "prev_close": prev_close,
           "view": {k: cs[k] for k in ("p_up", "direction", "strength", "right_in_100", "proven")}, "voters": cs["voters"], "open": open_, "close": close,
           "path": path, "plan": pl, "record": rs,
           "facts": {"first30_range_share_pct": fh.get("first30_share_of_day_range_pct"), "high_low_by_0945_pct": fh.get("high_or_low_set_by_0945_pct"),
                     "move_done_by_0945_pct": fh.get("share_of_move_done_by_0945_on_big_days_pct"),
                     "rest_follows_first30_pct": (STUDY.get("rest_of_day") or {}).get("rest_follows_first30_pct"),
                     "gap_right_pct": gapst.get("direction_right_pct"), "gap_big_right_pct": gapst.get("big_expected_right_pct")},
           "ai": {k: ai.get(k) for k in ("day", "time", "direction", "prob_up", "open", "close", "path", "why", "trade", "watch")} if ai.get("direction") and str(ai.get("day") or "") >= day else None}
    if trend is not None:
        out["trend"] = trend
    if flow is not None:
        ok_, why_ = FA.allows(flow, FA.side_of(flow.get("direction")), now, (chain or {}).get("expiry"))
        out["flow"] = {**flow, "record": flow_summary(st), "buy_ok": ok_ and session == "live", "buy_why": why_}
        out["agents"] = agents_vs_rule(flow, cs["voters"], macro, ema, close, spot)
    remember(st, now, out, ai)
    out["state"] = st
    return out


def alert(prev: dict | None, cur: dict) -> tuple | None:
    """A phone message when the plan turns into something to do now (BUY or SWITCH), or when your breadth-and-flow rule fires or turns
    (at most once per direction in 30 minutes, so a rule hovering at its thresholds does not flood the phone). Exit-plan sells are sent
    by the exit desk."""
    a, b = (prev or {}).get("plan", {}).get("action"), cur["plan"]["action"]
    R = cur.get("flow") or {}
    mem = cur["state"] = cur.get("state") or {}
    for flag, head in (("on_trend", "against the 2-hour call"), ("on_carry", "do not carry it overnight")):          # once per option per day
        new = [s for s in cur["plan"]["steps"] if s.get(flag) and f"{cur.get('day')}|{flag}|{s['name']}" not in (mem.get("told") or [])]
        said = set((cur.get("trend") or {}).get("against_told") or []) if flag == "on_trend" else set()      # the SWITCH message named these already
        quiet = [s for s in new if s.get("strike") and f"{int(s['strike'])} {s.get('kind')}" in said and s.get("head") == "your rule turned round"]
        if quiet:
            mem["told"] = ((mem.get("told") or []) + [f"{cur.get('day')}|{flag}|{s['name']}" for s in quiet])[-20:]
            new = [s for s in new if s not in quiet]
        if new:
            head = new[0].get("head") or head
            mem["told"] = ((mem.get("told") or []) + [f"{cur.get('day')}|{flag}|{s['name']}" for s in new])[-20:]
            return (f"SELL {' + '.join(s['name'] for s in new)} · {head}", "\n".join(f"{s['name']} at ₹{s['px']:.2f}: {s['why']}." for s in new) + "\nA suggestion: you place it on INDmoney.",
                    5, "warning")
    tr = cur.get("trend") or {}
    if (b == "SWITCH" and not tr.get("flip") or b == "BUY" and not tr.get("buy")) and a != b:            # a plain BUY of the 2-hour call: the Quantum desk has sent it
        steps = "; ".join(f"{s['do']} {s['name']} x{s.get('lots') or ''} @ {s.get('px')}" for s in cur["plan"]["steps"] if s["do"] in ("BUY", "SELL"))
        c = cur["plan"].get("candidate") or {}
        basis = R.get("why") if R.get("fire") else f"{cur['view']['right_in_100']} in 100 by the desk's tested agents."
        return (f"Desk TV: {cur['plan']['headline']}", f"{steps}. Target {c.get('target')}, stop {c.get('stop')}. {basis} A suggestion: you place it on INDmoney.", 4, "dart")
    if R.get("fire") and R.get("buy_ok", True):
        st = cur.get("state")
        if st is None:
            st = cur["state"] = {}
        last = st.get("flow_alert") or {}
        now = cur.get("at", "")
        fresh = last.get("dir") != R["direction"] or not last.get("at") or (datetime.fromisoformat(now) - datetime.fromisoformat(last["at"])).total_seconds() >= 1800
        if fresh and (prev or {}).get("flow", {}).get("direction") != R["direction"]:
            st["flow_alert"] = {"dir": R["direction"], "at": now}
            if tr.get("against_head") == "your rule turned round" or tr.get("flip"):       # the switch desk has said it, with what to sell and buy
                return None
            blocked = [g["label"].lower() + ": " + str(g["now"]) for g in cur["plan"].get("gates") or [] if g.get("ok") is False and g.get("id") != "edge"]
            c = cur["plan"].get("candidate") or {}
            what = f"NIFTY {_f(c.get('strike'))} {c.get('kind')} near {c.get('px')}" if c else ("calls" if R["direction"] == "UP" else "puts")
            wait = next((g for g in cur["plan"].get("gates") or [] if g.get("id") in ("trend", "days") and g.get("ok") is False), None)
            if wait:                                                    # your rule alone is a lean, not a buy: the 2-hour call decides when
                return (f"Your rule leans {'CALLS' if R['direction'] == 'UP' else 'PUTS'} · no BUY yet", f"{str(R.get('why')).replace('BUY CALLS: ', '').replace('BUY PUTS: ', '')} "
                        f"The BUY comes when the 2-hour call fires the same way (now: {wait['now']}). On its own the day's first signal of your rule won 49 in 100 and lost ₹264 a lot.", 3, "eyes")
            return (f"Your rule: BUY {'CALLS' if R['direction'] == 'UP' else 'PUTS'}", f"{R.get('why')} The one option: {what}."
                    + (f" Not a BUY for your account yet: {'; '.join(blocked)}." if blocked else "") + " A suggestion: you place it on INDmoney.", 4, "rotating_light")
    return None
