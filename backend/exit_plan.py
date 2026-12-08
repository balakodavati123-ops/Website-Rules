"""Exit plans for the NIFTY options you hold in INDmoney: where to get out, and the odds of each price. Alerts only.

The plan (tested whole on 22,977 option entries, every weekly expiry Oct 2024 - Dec 2026, real 1-minute option prices; see
quant/run_exit_plan.py and docs/models/exit_model.json):
  - stop 40% below the plan price; no fixed target while 2 or more sessions are left
  - at 15:15 on the session before expiry day, sell if the option is out of the money then; an in-the-money one is kept with its stop
  - an option first seen on expiry day itself: stop 30% below, sell at +30%, out by 15:15
The plan price is your buy price when the option is within 15% of it; otherwise the price when the desk first saw the position
(what you paid is gone either way: from here on, the option only knows today's price).

The odds come from the study's table for the option's state now (sessions left, morning or afternoon, how far in or out of the money):
the chance it trades at a price before the stop, the chance it expires worthless, what holding to expiry returned.

Nothing here places, changes or cancels an order. It writes docs/data/exit_plan.json and returns alert texts for the engine to push.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

STOP, STOP_0DTE, TARGET_0DTE, FRESH = 0.40, 0.30, 0.30, 0.15
OPEN_HM, CLOSE_HM = "09:15", "15:30"
PLAN_TXT = ("Stop 40% below the plan price. No fixed target. At 15:15 on the session before expiry day, sell if the option is out of "
            "the money then; keep an in-the-money one with its stop. First seen on expiry day: stop 30% below, sell at +30%, out by 15:15.")


def load_model(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def pos_key(p: dict) -> str:
    return f"{p.get('symbol')}|{p.get('expiry')}|{int(float(p.get('strike') or 0))}|{p.get('kind')}"


def long_options(broker: dict) -> list[dict]:
    """Open long NIFTY option rows from broker.json (INDmoney snapshot)."""
    rows = broker.get("open") if broker.get("open") is not None else broker.get("positions") or []
    out = []
    for r in rows or []:
        try:
            if (r.get("symbol") == "NIFTY" and r.get("kind") in ("CE", "PE") and float(r.get("qty") or 0) > 0 and r.get("expiry")
                    and r.get("strike") and r.get("ltp") is not None and float(r["ltp"]) > 0):
                out.append(r)
        except (TypeError, ValueError):
            continue
    return out


def money_bucket(otm: float) -> str:
    """Same buckets as the study: otm is points out of the money (negative: in the money)."""
    return ("ITM 150+" if otm <= -150 else "ITM 50-150" if otm <= -50 else "ATM" if otm < 50 else "OTM 50-150" if otm < 150 else
            "OTM 150-250" if otm < 250 else "OTM 250-350" if otm < 350 else "OTM 350+")


def _trading(d: date, holidays: set) -> bool:
    return d.weekday() < 5 and d.isoformat() not in holidays


def sessions_left(day: date, expiry: date, holidays: set) -> int:
    """Trading sessions from day to expiry, both included."""
    n, d = 0, day
    while d <= expiry and n < 40:
        n += _trading(d, holidays)
        d += timedelta(days=1)
    return n


def session_before(expiry: date, holidays: set) -> date:
    d = expiry - timedelta(days=1)
    while not _trading(d, holidays):
        d -= timedelta(days=1)
    return d


def state(now: datetime, p: dict, spot: float, holidays: set) -> dict:
    k, ex = float(p["strike"]), date.fromisoformat(p["expiry"])
    otm = (k - spot) if p["kind"] == "CE" else (spot - k)
    left = sessions_left(now.date(), ex, holidays)
    return {"left": left, "time": "morning" if now.strftime("%H:%M") < "12:00" else "afternoon", "otm": round(otm), "money": money_bucket(otm),
            "expiry_day": left == 1 and _trading(now.date(), holidays), "itm": otm < 0}


def odds_row(model: dict, st: dict) -> tuple[dict | None, str]:
    """The study's odds for this state. More than 5 sessions left reads the 5-session row (the study covers the last 5)."""
    tab = model.get("odds") or {}
    nl = max(1, min(st["left"], 5))
    for tm in (st["time"], "morning" if st["time"] == "afternoon" else "afternoon"):
        row = tab.get(f"{nl}|{tm}|{st['money']}")
        if row:
            note = "" if st["left"] <= 5 else f"{st['left']} sessions left; the study covers the last 5, so these are the 5-session odds"
            return row, note
    return None, "no tested state like this one"


def _interp(xs: list[float], ys: list[float], x: float) -> float | None:
    if x > xs[-1] + 1e-9:
        return None
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i]:
            w = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
            return ys[i - 1] + w * (ys[i] - ys[i - 1])
    return ys[-1]


def p_touch(row: dict, up: float) -> float | None:
    """Chance (%) it trades `up` (0.5 = 50%) above the price now before expiry; at or below the price now: 100."""
    if up <= 0:
        return 100.0
    tu = row.get("touch_up_pct") or {}
    xs = [0.0] + [int(k) / 100 for k in tu]
    ys = [100.0] + [float(v) for v in tu.values()]
    v = _interp(xs, ys, up)
    return None if v is None else round(v, 1)


def p_before(row: dict, up: float, down: float) -> float | None:
    """Chance (%) it trades `up` above the price now before it trades `down` below it (same minute counts as down)."""
    ub = row.get("up_before_down_pct") or {}
    if not ub:
        return None
    if up <= 0:
        return 100.0
    ds = sorted(int(d) for d in ub[next(iter(ub))])
    if not ds[0] / 100 - 0.05 <= down <= ds[-1] / 100 + 0.05:       # outside the tested stops: no number rather than a wrong one
        return None
    xs = [0.0] + [int(u) / 100 for u in ub]
    by_d = []
    for d in ds:
        v = _interp(xs, [100.0] + [float(ub[u][str(d)]) for u in ub], up)
        if v is None:
            return None
        by_d.append(v)
    return round(_interp([d / 100 for d in ds], by_d, min(max(down, ds[0] / 100), ds[-1] / 100)), 1)


def make_plan(p: dict, now: datetime, spot: float, model: dict, holidays: set, prev: dict | None = None) -> dict:
    """The plan for one position. prev: last plan for the same position (kept while the buy price and quantity are unchanged)."""
    ltp, avg, qty = float(p["ltp"]), float(p.get("avg") or 0), float(p["qty"])
    st = state(now, p, spot, holidays)
    ex = date.fromisoformat(p["expiry"])
    if prev and prev.get("avg") == round(avg, 2) and prev.get("qty") == qty and prev.get("ref"):
        ref, basis, mode, made = prev["ref"], prev["basis"], prev["mode"], prev["made"]
    else:
        fresh = avg > 0 and abs(ltp / avg - 1) <= FRESH
        ref = round(avg if fresh else ltp, 2)
        basis = "your buy price" if fresh else "the price when the desk first saw it"
        mode = "expiry_day" if st["expiry_day"] else "desk"
        made = now.isoformat(timespec="minutes")
    stop = round(ref * (1 - (STOP_0DTE if mode == "expiry_day" else STOP)), 2)
    target = round(ref * (1 + TARGET_0DTE), 2) if mode == "expiry_day" else None
    tday = now.date() if mode == "expiry_day" else session_before(ex, holidays)
    row, note = odds_row(model, st)
    ladder = []
    if row and ltp > 0:
        dn = max(0.0, 1 - stop / ltp)
        lv = [("stop", stop)] + ([("target", target)] if target else []) + ([("your buy price", round(avg, 2))] if avg > ltp * 1.02 else [])
        lv += [(f"+{int(u * 100)}% from now", round(ltp * (1 + u), 2)) for u in (0.3, 0.5, 1.0, 2.0)]
        for nm, px in lv:
            if nm == "stop":
                ladder.append({"name": nm, "price": px, "pct": round((px / ltp - 1) * 100, 1), "touch": p_touch_down(row, dn)})
                continue
            up = px / ltp - 1
            ladder.append({"name": nm, "price": px, "pct": round(up * 100, 1), "touch": p_touch(row, up), "before_stop": p_before(row, up, dn) if dn > 0 else None})
    return {"key": pos_key(p), "name": p.get("name") or pos_key(p), "security_id": p.get("security_id"), "kind": p["kind"], "strike": float(p["strike"]),
            "expiry": p["expiry"], "qty": qty, "avg": round(avg, 2), "ltp": round(ltp, 2), "spot": round(spot, 1), "ref": ref, "basis": basis, "mode": mode,
            "made": made, "stop": stop, "target": target, "time_stop": {"date": tday.isoformat(), "at": "15:15",
                                                                         "rule": "sell if still out of the money" if mode == "desk" else "sell whatever it is"},
            "state": st, "odds_note": note, "ladder": ladder,
            "odds": {k: row.get(k) for k in ("n", "expires_worthless_pct", "settles_above_now_pct", "hold_avg_pct", "hold_median_pct", "median_best_pct",
                                              "halves_before_up50_pct")} if row else None}


def p_touch_down(row: dict, down: float) -> float | None:
    """Chance (%) it trades `down` (0.4 = 40%) below the price now before expiry."""
    if down <= 0:
        return 100.0
    td = row.get("touch_down_pct") or {}
    if not td:
        return None
    xs = [0.0] + [int(k) / 100 for k in td]
    ys = [100.0] + [float(v) for v in td.values()]
    v = _interp(xs, ys, down)
    return None if v is None else round(v, 1)


def _r(x: float) -> str:
    return f"Rs {x:,.2f}".rstrip("0").rstrip(".") if x < 100 else f"Rs {x:,.0f}"


def _d(s: str) -> str:
    return date.fromisoformat(s).strftime("%a %d %b")


def plan_text(pl: dict) -> str:
    st, lines = pl["state"], []
    pos = f"{abs(st['otm'])} pts {'in' if st['itm'] else 'out of'} the money"
    lines.append(f"Now {_r(pl['ltp'])} (you paid {_r(pl['avg'])}). {st['left']} session{'s' if st['left'] != 1 else ''} left, {pos}.")
    if pl["mode"] == "expiry_day":
        lines.append(f"Plan (expiry day): stop {_r(pl['stop'])}, sell at {_r(pl['target'])}, out by 15:15 whatever it is.")
    else:
        lines.append(f"Plan: stop {_r(pl['stop'])} (40% below {_r(pl['ref'])}, {pl['basis']}). No fixed target. "
                     f"If still out of the money at 15:15 on {_d(pl['time_stop']['date'])}, sell.")
    od = pl.get("odds")
    if od:
        lines.append(f"Odds from here ({od['n']} tested cases like it, 2024-26):")
        for x in pl["ladder"]:
            if x["name"] == "stop":
                if x.get("touch") is not None:
                    lines.append(f"  trades down to the stop {_r(x['price'])}: {x['touch']:.0f}%")
            elif x["name"] in ("your buy price", "target", "+50% from now", "+100% from now") and x.get("touch") is not None:
                b = f", before the stop {x['before_stop']:.0f}%" if x.get("before_stop") is not None else ""
                lines.append(f"  {x['name']} {_r(x['price'])} ({x['pct']:+.0f}%): {x['touch']:.0f}%{b}")
        lines.append(f"  expires worthless {od['expires_worthless_pct']:.0f}%; settles above {_r(pl['ltp'])} {od['settles_above_now_pct']:.0f}%")
    if pl.get("odds_note"):
        lines.append(f"({pl['odds_note']})")
    lines.append("Alert only, no order placed.")
    return "\n".join(lines)


def alerts(pl: dict, now: datetime, sent: list[str], holidays: set) -> list[tuple[str, str, str, int, str]]:
    """(id, title, body, priority, tags) for alerts not yet sent. Market hours on trading days only."""
    hm, today = now.strftime("%H:%M"), now.date().isoformat()
    if not _trading(now.date(), holidays) or not (OPEN_HM <= hm <= CLOSE_HM):
        return []
    out, ltp, st, nm = [], pl["ltp"], pl["state"], pl["name"]
    short = nm.replace("NIFTY ", "").replace(f"{pl['expiry']} ", date.fromisoformat(pl["expiry"]).strftime("%d %b "))

    def add(i, title, body, pr, tag):
        if i not in sent:
            out.append((i, title, body, pr, tag))
    add(f"plan:{pl['made']}", f"Exit plan: {short}", plan_text(pl), 3, "dart")
    if ltp <= pl["stop"]:
        add(f"stop:{pl['made']}", f"Stop hit: {short} at {_r(ltp)}",
            f"The plan's stop {_r(pl['stop'])} has traded. Tested plan: sell here; holding losers to expiry cost the most in every situation "
            f"tested (hold avg {((pl.get('odds') or {}).get('hold_avg_pct') or 0):+.0f}% from a state like this).\n"
            f"Expires worthless from here: {((pl.get('odds') or {}).get('expires_worthless_pct') or 0):.0f}%. Alert only, no order placed.", 5, "rotating_light")
    if pl["target"] and ltp >= pl["target"]:
        add(f"target:{pl['made']}", f"Target hit: {short} at {_r(ltp)}", f"Expiry-day plan: sell at {_r(pl['target'])} (+30%). Alert only, no order placed.", 4, "moneybag")
    if pl["time_stop"]["date"] == today and hm >= "15:05" and (pl["mode"] == "expiry_day" or not st["itm"]):
        add(f"time:{today}", f"Time stop: {short}, sell by 15:15",
            (f"Still {st['otm']} pts out of the money with expiry tomorrow. Carrying an out-of-the-money option into expiry day lost the most "
             f"in the tests. " if pl["mode"] == "desk" else "Expiry-day plan: out by 15:15. ") + "Alert only, no order placed.", 5, "alarm_clock")
    if st["expiry_day"] and not st["itm"] and hm >= "12:30" and pl["mode"] == "desk":
        od = pl.get("odds") or {}
        add(f"noon:{today}", f"Expiry day: {short} still out of the money",
            f"{st['otm']} pts out of the money at {hm}. From here {od.get('expires_worthless_pct', 0):.0f}% of cases like it expired worthless. "
            f"Plan stop {_r(pl['stop'])}. Alert only, no order placed.", 4, "hourglass")
    if pl["avg"] > pl["ref"] * 1.02 and ltp >= pl["avg"]:
        add(f"cost:{pl['made']}", f"Back at your buy price: {short}", f"{_r(ltp)} vs your {_r(pl['avg'])}. The plan keeps its stop {_r(pl['stop'])}; "
            f"the price you paid is not a reason to sell or to hold. Alert only, no order placed.", 3, "leftwards_arrow_with_hook")
    return out


def step(now: datetime, broker: dict, spot: float | None, model: dict, book: dict, holidays: set) -> tuple[dict, list]:
    """One pass: plans for every open long NIFTY option, the alerts to push. book: the last exit_plan.json."""
    if not spot or not broker.get("ok"):
        return book, []
    prev = {p["key"]: p for p in book.get("positions") or []}
    sent = book.get("sent") or {}
    plans, pushes = [], []
    for p in long_options(broker):
        if p["expiry"] < now.date().isoformat() or (p["expiry"] == now.date().isoformat() and now.strftime("%H:%M") > CLOSE_HM):
            continue                                                  # expired: settled at the close, nothing left to plan
        pl = make_plan(p, now, float(spot), model, holidays, prev.get(pos_key(p)))
        plans.append(pl)
        s = sent.setdefault(pl["key"], [])
        for i, ti, bo, pr, tg in alerts(pl, now, s, holidays):
            s.append(i)
            pushes.append((ti, bo, pr, tg))
    keys = {p["key"] for p in plans}
    book = {"at": now.isoformat(timespec="seconds"), "spot": round(float(spot), 1), "rule": PLAN_TXT, "positions": plans,
            "sent": {k: v[-30:] for k, v in sent.items() if k in keys},
            "tested": {nm: v for nm, v in ((model.get("plans") or {}).get("overall") or {}).items() if nm in ("desk plan", "hold to expiry")},
            "status": "plan from VERIFIED_HISTORICAL option prices; positions from INDmoney; alerts only"}
    return book, pushes
