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

A position bought today follows the day exit instead (backend/day_exit.py, added 23 Dec 2026): its stop and its SELL replace the 40% stop here, and
a SELL it gave stays a SELL if you carry the position.

Position coach (added 9 Dec 2026): the P&L after charges with a green/red alert when it crosses over (a small band and a 10-minute
gap stop it from flickering; at most 6 a day for each position), a HOLD / HOLD, CAUTION / SELL recommendation, and position checks at
09:30, 13:00 and 14:45. SELL comes only from the tested plan (stop, time stop, expiry-day rules). The live market signs (NIFTY's move,
the desk's live call and pre-open lean, India VIX, caution mode, the desk's own trade setups) are shown with their tested records and can
turn HOLD into HOLD, CAUTION, never into SELL or BUY MORE: none of them has a tested edge on direction after 09:15.

Nothing here places, changes or cancels an order. It writes docs/data/exit_plan.json and returns alert texts for the engine to push.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import day_exit as DX

STOP, STOP_0DTE, TARGET_0DTE, FRESH = 0.40, 0.30, 0.30, 0.15
OPEN_HM, CLOSE_HM = "09:15", "15:30"
OPEN_REMIND_HM = "10:00"                                               # "Still SELL at the open" goes out between 09:15 and this
BAND_RS, BAND_PCT, FLIP_GAP_MIN, FLIP_CAP = 100.0, 0.005, 10, 6       # green/red: band around zero, minutes between alerts, alerts a day
CHECKS = ("09:30", "13:00", "14:45")                                  # position checks, each sent within 30 minutes of its time
ADVICE_GAP_MIN, ADVICE_CAP = 30, 4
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


def make_plan(p: dict, now: datetime, spot: float, model: dict, holidays: set, prev: dict | None = None, stopped: bool = False,
              day: dict | None = None) -> dict:
    """The plan for one position. prev: last plan for the same position (kept while the buy price and quantity are unchanged).
    stopped: the plan's stop has already traded. Then buying more (or selling part) keeps the plan and its SELL: a new buy price
    never resets a stop that has traded (on 18 Dec 2026 averaging down turned a SELL into a fresh HOLD). day: its day exit, if it was bought today."""
    ltp, avg, qty = float(p["ltp"]), float(p.get("avg") or 0), float(p["qty"])
    st = state(now, p, spot, holidays)
    ex = date.fromisoformat(p["expiry"])
    same = bool(prev and prev.get("ref") and prev.get("avg") == round(avg, 2) and prev.get("qty") == qty)
    added = bool(prev and prev.get("ref") and stopped and not same)
    after = ({"at": now.isoformat(timespec="minutes"), "qty_was": prev.get("qty"), "avg_was": prev.get("avg")} if added else
             (prev or {}).get("after_stop") if same or stopped else None)
    if same or added:
        ref, basis, mode, made = prev["ref"], prev["basis"], prev["mode"], prev["made"]
    else:
        fresh = avg > 0 and abs(ltp / avg - 1) <= FRESH
        ref = round(avg if fresh else ltp, 2)
        basis = "your buy price" if fresh else "the price when the desk first saw it"
        mode = "expiry_day" if st["expiry_day"] else "desk"
        made = now.isoformat(timespec="minutes")
    stop = round(ref * (1 - (STOP_0DTE if mode == "expiry_day" else STOP)), 2)
    stop = day["level"] if day else stop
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
            "made": made, "after_stop": after, "stop_at": (prev or {}).get("stop_at") if same or added else None, "stop": stop, "target": target, "time_stop": {"date": tday.isoformat(), "at": "15:15",
                                                                         "rule": "sell if still out of the money" if mode == "desk" else "sell whatever it is"},
            "state": st, "odds_note": note, "ladder": ladder, "open": True, "day_exit": day, "seen": now.isoformat(timespec="minutes"),
            "cost_rs": round(avg * qty, 2), "pnl_rs": round((ltp - avg) * qty, 2), "charges_rs": charges(avg, ltp, qty),
            "pnl_net_rs": round((ltp - avg) * qty - charges(avg, ltp, qty), 2),
            "odds": {k: row.get(k) for k in ("n", "expires_worthless_pct", "settles_above_now_pct", "hold_avg_pct", "hold_median_pct", "median_best_pct",
                                              "halves_before_up50_pct")} if row else None}


def charges(avg: float, ltp: float, qty: float) -> float:
    """Round-trip charges if sold at ltp: Rs 20 an order, STT 0.15% of the sale, exchange and SEBI fees, stamp duty, GST."""
    b, s_ = avg * qty, ltp * qty
    brok, txn, sebi = 40.0, 0.0003503 * (b + s_), 0.000001 * (b + s_)
    return round(brok + txn + sebi + 0.0015 * s_ + 0.00003 * b + 0.18 * (brok + txn + sebi), 2)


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
    dx = pl.get("day_exit")
    if dx:
        turn = f", or when NIFTY {'falls' if pl['kind'] == 'CE' else 'rises'} to {dx['turn_at']:,.0f}" if dx.get("turn_at") else ""
        lines.append(f"Plan for today: sell at {_r(dx['level'])} (30% below your price; once up 15%, half the best gain is kept){turn}" +
                     (f", or at {_r(pl['target'])} (+30%, expiry day)" if pl["target"] else "") + ". Out by 15:15, not overnight.")
    elif pl["mode"] == "expiry_day":
        lines.append(f"Plan (expiry day): stop {_r(pl['stop'])}, sell at {_r(pl['target'])}, out by 15:15 whatever it is.")
    else:
        lines.append(f"Plan: stop {_r(pl['stop'])} (40% below {_r(pl['ref'])}, {pl['basis']}). No fixed target. "
                     f"If still out of the money at 15:15 on {_d(pl['time_stop']['date'])}, sell.")
    risk = pl["qty"] * max(0.0, pl["avg"] - pl["stop"])
    if risk > 0:
        t = f"At the stop you lose Rs {risk:,.0f} on this position ({pl['qty']:.0f} x {_r(pl['avg'])} down to {_r(pl['stop'])})."
        if pl.get("limit_left") is not None and risk > pl["limit_left"]:
            t += f" That is more than the Rs {max(0.0, pl['limit_left']):,.0f} left of today's loss limit: a smaller size keeps the stop inside it."
        lines.append(t)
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


# ---------------- position coach: green / red, and what to do ----------------

def colour(pl: dict, prev_state: str | None) -> tuple[str, float]:
    """green / red after charges, with a band around zero so a position at cost does not flicker."""
    band = max(BAND_RS, BAND_PCT * pl["cost_rs"])
    net = pl["pnl_net_rs"]
    if net >= band:
        return "green", band
    if net <= -band:
        return "red", band
    return prev_state or ("green" if net >= 0 else "red"), band


def conditions(pl: dict, mkt: dict) -> list[dict]:
    """Live market signs for this option (vote +1 helps it, -1 hurts it, 0 neutral), each with what is known about it."""
    d, out = (1 if pl["kind"] == "CE" else -1), []
    n = mkt.get("nifty") or {}
    last, prev, opn = n.get("last"), n.get("prev"), n.get("open")
    if last and prev:
        c = (last / prev - 1) * 100
        out.append({"sign": "NIFTY today", "reading": f"{c:+.2f}% ({last - prev:+.0f} pts)", "vote": d * (1 if c >= 0.2 else -1 if c <= -0.2 else 0),
                    "record": "what has happened, not a forecast"})
    if last and opn:
        c = (last / opn - 1) * 100
        out.append({"sign": "Since the open", "reading": f"{c:+.2f}% ({last - opn:+.0f} pts)", "vote": d * (1 if c >= 0.15 else -1 if c <= -0.15 else 0),
                    "record": "a strong first hour carried on barely better than a coin toss (2022-26)"})
    call = mkt.get("call") or {}
    if call.get("direction"):
        v = d * (1 if call["direction"] == "UP" else -1 if call["direction"] == "DOWN" else 0)
        out.append({"sign": "Desk's live call", "reading": call.get("headline") or call["direction"], "vote": v, "record": call.get("measured") or "no tested record"})
    lean = mkt.get("lean") or {}
    if lean.get("direction") in ("UP", "DOWN"):
        out.append({"sign": "Pre-open lean for the day", "reading": f"{lean['direction']} ({lean.get('for')} signs to {lean.get('against')})",
                    "vote": d * (1 if lean["direction"] == "UP" else -1),
                    "record": f"right {lean.get('tested_right_pct')}% of {lean.get('tested_days')} tested days (up days: {lean.get('base_up_pct')}%)"})
    vx = mkt.get("vix") or {}
    if vx.get("last") and vx.get("prev"):
        c = (vx["last"] / vx["prev"] - 1) * 100
        out.append({"sign": "India VIX today", "reading": f"{vx['last']:.2f} ({c:+.1f}%)", "vote": 1 if c >= 3 else -1 if c <= -3 else 0,
                    "record": "rising VIX lifts the price of every bought option, falling VIX cheapens it"})
    cau = mkt.get("caution") or {}
    if cau.get("level") and cau.get("side") in ("UP", "DOWN"):
        out.append({"sign": "Caution mode", "reading": f"{cau['level']}: a shock building {'down' if cau['side'] == 'DOWN' else 'up'}",
                    "vote": d * (1 if cau["side"] == "UP" else -1), "record": "headline and price alarm, no tested hit rate"})
    st_ = [x for x in mkt.get("setups") or [] if x.get("directional_bias") in ("BULLISH", "BEARISH")]
    if st_:
        x = st_[-1]
        nm = (x.get("strategy_structure") or {}).get("name") if isinstance(x.get("strategy_structure"), dict) else x.get("strategy_structure")
        out.append({"sign": "Desk's trade setup today", "reading": f"{x['directional_bias'].lower()} {nm or ''} at {x.get('time', '')} (paper)".replace("  ", " "),
                    "vote": d * (1 if x["directional_bias"] == "BULLISH" else -1), "record": "new combined rule, scored live since 6 Dec"})
    return out


def _event_risks(now: datetime, mkt: dict, ev_model: dict | None) -> list[str]:
    out, nv = [], now.replace(tzinfo=None)
    norm = (ev_model or {}).get("normal_day") or {}
    for e in mkt.get("events") or []:
        try:
            at = datetime.fromisoformat(str(e.get("at"))[:16])
        except ValueError:
            continue
        if not (nv - timedelta(hours=2) <= at <= nv + timedelta(hours=30)):
            continue
        t = str(e.get("title") or "event")
        k = "fed_next_session" if "Fed" in t else "rbi_day" if "RBI" in t else None
        s = (ev_model or {}).get(k) or {} if k else {}
        when = at.strftime("%a %H:%M")
        if s.get("vix_fell_pct") is not None:
            out.append(f"{t}, {when} IST: afterwards India VIX fell on {s['vix_fell_pct']:.0f}% of {s.get('days')} such sessions "
                       f"(normal days {norm.get('vix_fell_pct', 52):.0f}%), which cheapens bought options; NIFTY moved {s.get('avg_abs_move_pct')}% on average, "
                       f"up on {s.get('up_pct'):.0f}%.")
        else:
            out.append(f"{t}, {when} IST: expect a bigger move than usual, direction unknown before the release.")
    return out


def advise(pl: dict, mkt: dict | None, now: datetime, ev_model: dict | None = None) -> dict:
    """HOLD / HOLD, CAUTION / SELL for one position. SELL only from the tested plan."""
    mkt, hm, today = mkt or {}, now.strftime("%H:%M"), now.date().isoformat()
    st, ltp, od = pl["state"], pl["ltp"], pl.get("odds") or {}
    if ltp <= pl["stop"] or pl.get("stopped"):
        action, why = "SELL", (f"the plan's stop {_r(pl['stop'])} has traded (tested rule)" if ltp <= pl["stop"] else
                               f"the plan's stop {_r(pl['stop'])} traded earlier; the tested plan is out of this trade even though the price came back")
        if pl.get("day_sold"):
            why = f"the day exit said SELL ({pl['day_sold']}); carrying it does not undo that"
        if pl.get("after_stop"):
            why += "; buying more after the stop does not reset it"
        elif pl.get("stopped") and pl.get("stop_earlier") and ltp > pl["stop"]:
            why = (f"this position's stop traded on {_d(pl['stop_earlier'])}, before you bought more; the tested plan is out of this trade "
                   "and a new buy price does not reset it")
    elif pl["target"] and ltp >= pl["target"]:
        action, why = "SELL", f"the expiry-day target {_r(pl['target'])} (+30%) has traded (tested rule)"
    elif pl["time_stop"]["date"] == today and hm >= "15:00" and (pl["mode"] == "expiry_day" or not st["itm"]):
        action, why = "SELL", "time stop: out by 15:15; an out-of-the-money option carried into expiry day lost the most in the tests"
    elif st["expiry_day"] and not st["itm"] and hm >= "14:30":
        action, why = "SELL", (f"out of the money on expiry afternoon: {od.get('expires_worthless_pct', 0):.0f}% of cases like it expired worthless "
                               "(tested: holding these to the close lost the most)")
    else:
        action = "HOLD"
        why = (f"the tested plan: keep it with the stop {_r(pl['stop'])}" +
               (f", sell at 15:15 on {_d(pl['time_stop']['date'])} if still out of the money" if pl["mode"] == "desk" else f", target {_r(pl['target'])}, out by 15:15"))
    cond = conditions(pl, mkt)
    f, a = sum(c["vote"] > 0 for c in cond), sum(c["vote"] < 0 for c in cond)
    note = ""
    if action == "HOLD" and a >= 3 and f == 0:
        action = "HOLD, CAUTION"
        note = ("The market signs are against this position. Booking part of the profit now is a reasonable judgment call, but it is not a tested "
                "rule; the stop is." if pl["pnl_net_rs"] > 0 else
                "The market signs are against this position. The tested exit is still the stop: selling early on these signs has no tested edge.")
    elif action == "HOLD" and f >= 3 and a == 0:
        note = "The market signs are with this position. That is not a reason to buy more: adding was not tested, and the stop stays."
    elif action == "HOLD" and pl["pnl_net_rs"] < 0:
        note = "Do not buy more to average down: holding and adding to losers was the costliest choice in the tests."
    elif action == "HOLD":
        note = ("In profit: selling now is your call, but in the tests selling winners early (a fixed target) did worse than holding with the stop, "
                "because the few big winners pay for the many losers.")
    risks = _event_risks(now, mkt, ev_model)
    if action.startswith("HOLD") and not st["itm"] and st["left"] <= 3:
        risks.append(f"{st['left']} session{'s' if st['left'] != 1 else ''} to expiry and out of the money: every quiet hour costs time value.")
    back = next((x for x in pl.get("ladder") or [] if x["name"] == "your buy price"), None)
    return {"action": action, "why": why, "note": note, "conditions": cond, "for": f, "against": a, "risks": risks, "at": hm,
            "back_to_cost": {"price": back["price"], "touch": back.get("touch"), "before_stop": back.get("before_stop")} if back else None}


def _rs(x: float) -> str:
    return ("+" if x > 0 else "-" if x < 0 else "") + f"Rs {abs(x):,.0f}"


def pnl_line(pl: dict) -> str:
    return (f"P&L {_rs(pl['pnl_rs'])} ({_r(pl['ltp'])} vs your {_r(pl['avg'])}, {pl['qty']:.0f} qty); after charges to sell now "
            f"{_rs(pl['pnl_net_rs'])}.")


def advice_text(pl: dict, adv: dict) -> str:
    lines = [f"Recommendation: {adv['action']}. {adv['why'][0].upper() + adv['why'][1:]}."]
    if adv.get("note"):
        lines.append(adv["note"])
    if adv["conditions"]:
        lines.append(f"Market now: {adv['for']} sign{'s' if adv['for'] != 1 else ''} for this {pl['kind']}, {adv['against']} against.")
        for c in adv["conditions"]:
            lines.append(f"  {'+' if c['vote'] > 0 else '-' if c['vote'] < 0 else '.'} {c['sign']}: {c['reading']} [{c['record']}]")
    for r in adv["risks"]:
        lines.append(f"Risk: {r}")
    b = adv.get("back_to_cost")
    if b and b.get("before_stop") is not None:
        lines.append(f"Back to your buy price {_r(b['price'])} before the stop: {b['before_stop']:.0f}% of tested cases.")
    lines.append("Directions from market signs are not tested edges; only the stop and time stop are. Alert only, no order placed.")
    return "\n".join(lines)


def _mins(a: str, b: datetime) -> float:
    try:
        return (b - datetime.fromisoformat(a)).total_seconds() / 60
    except (TypeError, ValueError):
        return 1e9


def coach(pl: dict, prev: dict | None, now: datetime, mkt: dict | None, ev_model: dict | None, live: bool) -> list[tuple[str, str, int, str]]:
    """Green/red, recommendation changes and position checks for one plan (updates pl['flip'] / pl['coach']). live: market hours."""
    today, hm, out = now.date().isoformat(), now.strftime("%H:%M"), []
    short = _short(pl)
    adv = advise(pl, mkt, now, ev_model)
    if pl.get("day_exit"):
        adv = DX.advice(pl["day_exit"], adv)
    pl["advice"] = adv
    fl = dict((prev or {}).get("flip") or {})
    state, band = colour(pl, fl.get("state"))
    if fl.get("day") != today:
        fl.update(day=today, n=0)
    fl.update(state=state, band_rs=round(band))
    if fl.get("told") is None:
        fl["told"] = state                                            # first sight: the plan alert carries the P&L
    if live and state != fl["told"] and fl["n"] < FLIP_CAP and _mins(fl.get("last"), now) >= FLIP_GAP_MIN:
        fl.update(told=state, n=fl["n"] + 1, last=now.isoformat(timespec="minutes"))
        word = "green" if state == "green" else "red"
        out.append((f"Turned {word}: {short} {_rs(pl['pnl_net_rs'])}", pnl_line(pl) + "\n" + advice_text(pl, adv), 4,
                    "green_circle" if state == "green" else "red_circle"))
    pl["flip"] = fl
    co = dict((prev or {}).get("coach") or {})
    if co.get("day") != today:
        co.update(day=today, n=0, checks=[])
    if co.get("told") is None:
        co["told"] = adv["action"]
    if live and adv["action"] != co["told"] and adv["action"] != "SELL" and co["n"] < ADVICE_CAP and _mins(co.get("last"), now) >= ADVICE_GAP_MIN:
        co.update(told=adv["action"], n=co["n"] + 1, last=now.isoformat(timespec="minutes"))
        out.append((f"Now {adv['action']}: {short}", pnl_line(pl) + "\n" + advice_text(pl, adv), 4 if adv["action"] == "HOLD, CAUTION" else 3, "compass"))
    elif adv["action"] == "SELL":
        co["told"] = "SELL"                                           # the stop / time-stop alerts say it
    for t in CHECKS:
        if live and t <= hm and _mins(f"{today}T{t}", now.replace(tzinfo=None)) < 30 and t not in co["checks"]:
            co["checks"].append(t)
            out.append((f"Position check {t}: {short} {adv['action']}", pnl_line(pl) + "\n" + advice_text(pl, adv), 3, "clipboard"))
    pl["coach"] = co
    return out


def _short(pl: dict) -> str:
    return pl["name"].replace("NIFTY ", "").replace(f"{pl['expiry']} ", date.fromisoformat(pl["expiry"]).strftime("%d %b "))


def alerts(pl: dict, now: datetime, sent: list[str], holidays: set) -> list[tuple[str, str, str, int, str]]:
    """(id, title, body, priority, tags) for alerts not yet sent. Market hours on trading days only."""
    hm, today = now.strftime("%H:%M"), now.date().isoformat()
    if not _trading(now.date(), holidays) or not (OPEN_HM <= hm <= CLOSE_HM):
        return []
    out, ltp, st = [], pl["ltp"], pl["state"]
    short = _short(pl)

    def add(i, title, body, pr, tag):
        if i not in sent:
            out.append((i, title, body, pr, tag))
    add(f"plan:{pl['made']}", f"Exit plan: {short}", pnl_line(pl) + "\n" + plan_text(pl), 3, "dart")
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
    if st["expiry_day"] and not st["itm"] and hm >= "14:30" and pl["mode"] == "desk" and ltp > pl["stop"]:
        od = pl.get("odds") or {}
        add(f"late:{today}", f"Sell: {short}, out of the money on expiry afternoon",
            f"{st['otm']} pts out of the money at {hm}; {od.get('expires_worthless_pct', 0):.0f}% of cases like it expired worthless. "
            f"Tested: holding these into the close lost the most. Alert only, no order placed.", 5, "hourglass")
    if pl["avg"] > pl["ref"] * 1.02 and ltp >= pl["avg"]:
        add(f"cost:{pl['made']}", f"Back at your buy price: {short}", f"{_r(ltp)} vs your {_r(pl['avg'])}. The plan keeps its stop {_r(pl['stop'])}; "
            f"the price you paid is not a reason to sell or to hold. Alert only, no order placed.", 3, "leftwards_arrow_with_hook")
    return out


def step(now: datetime, broker: dict, spot: float | None, model: dict, book: dict, holidays: set,
         mkt: dict | None = None, ev_model: dict | None = None, quiet: set | None = None, day: dict | None = None) -> tuple[dict, list]:
    """One pass: plans for every open long NIFTY option, the alerts to push. book: the last exit_plan.json; mkt: live market signs
    (nifty, vix, call, lean, events, caution, setups); ev_model: docs/models/event_study.json. quiet: position keys the position coach runs
    as one leg of a pair (backend/leg_coach.py): planned here, but their alerts come from the coach only, so the phone hears one voice.
    day: the day exit's state (backend/day_exit.py); it sends the SELL for the positions it follows."""
    if not spot or not broker.get("ok"):
        return book, []
    prev = {p["key"]: p for p in book.get("positions") or []}
    sent = book.get("sent") or {}
    today, hm = now.date().isoformat(), now.strftime("%H:%M")
    live = _trading(now.date(), holidays) and OPEN_HM <= hm <= CLOSE_HM
    plans, pushes = [], []
    for p in long_options(broker):
        if p["expiry"] < today or (p["expiry"] == today and hm > CLOSE_HM):
            continue                                                  # expired: settled at the close, nothing left to plan
        k = pos_key(p)
        pv = prev.get(k)
        s = sent.setdefault(k, [])
        held_on = bool(pv and (pv.get("open", True) or (pv.get("avg") == round(float(p.get("avg") or 0), 2) and pv.get("qty") == float(p["qty"]))))
        was = held_on and bool(pv.get("stopped") or any(str(i).startswith("stop:") for i in s))   # held all along and its stop traded
        dx = DX.plan_of(day, k, today)
        pl = make_plan(p, now, float(spot), model, holidays, pv, stopped=was, day=dx)
        pl["day_sold"] = dx["sell"]["text"] if dx and dx.get("sell") else pv.get("day_sold") if was else None
        if (mkt or {}).get("loss_left") is not None:
            pl["limit_left"] = round(float(mkt["loss_left"]), 2)
        plans.append(pl)
        hush = pl["key"] in (quiet or set())
        for i, ti, bo, pr, tg in alerts(pl, now, s, holidays):
            s.append(i)
            if not hush and not (dx and i.startswith(("stop:", "time:"))):
                pushes.append((ti, bo, pr, tg))
        if pl["day_sold"] and f"stop:{pl['made']}" not in s:
            s.append(f"stop:{pl['made']}")
        pl["stopped"] = f"stop:{pl['made']}" in s or was
        if was and f"stop:{pl['made']}" not in s and not pl.get("after_stop"):   # the stop traded under an earlier plan for this position
            pl["stop_earlier"] = max((str(i)[5:15] for i in s if str(i).startswith("stop:")), default=None)
        if pl["stopped"] and not pl.get("stop_at"):
            pl["stop_at"] = now.isoformat(timespec="minutes")         # when the desk first saw the stop traded
        short, ad = _short(pl), pl.get("after_stop")
        if live and ad and not hush and f"added:{ad['at']}" not in s and pl["qty"] > float(ad.get("qty_was") or 0):   # bought more after the stop
            s.append(f"added:{ad['at']}")
            pushes.append((f"Still SELL: {short}, buying more did not reset its stop",
                           f"The plan's stop {_r(pl['stop'])} had traded before you bought more. Now {pl['qty']:.0f} at an average {_r(pl['avg'])} "
                           f"(was {float(ad.get('qty_was') or 0):.0f} at {_r(float(ad.get('avg_was') or 0))}).\n{pnl_line(pl)}\n"
                           "Tested: adding to losers was the costliest choice. Alert only, no order placed.", 5, "rotating_light"))
        if live and pl["stopped"] and not hush and pl["stop_at"][:10] < today and hm <= OPEN_REMIND_HM and f"open:{today}" not in s:
            s.append(f"open:{today}")                                 # its stop traded on an earlier day and you still hold it
            pushes.append((f"Still SELL at the open: {short}",
                           f"{'The day exit said SELL' if pl.get('day_sold') else 'The plan' + chr(39) + 's stop ' + _r(pl['stop']) + ' traded'} on {_d(pl['stop_at'][:10])} and you still hold it. Now {_r(pl['ltp'])}.\n{pnl_line(pl)}\n"
                           "Alert only, no order placed.", 5, "rotating_light"))
        cp = coach(pl, pv if pv and pv.get("made") == pl["made"] else None, now, mkt, ev_model, live)
        if not hush:
            pushes += cp
    keys = {p["key"] for p in plans}
    for k, old in prev.items():                                       # not in this snapshot (sold, or the broker briefly listed nothing):
        if k not in keys and old.get("expiry", "") >= today:          # keep the plan quietly until expiry, so a blip cannot reset it
            plans.append(dict(old, open=False))
            keys.add(k)
    book = {"at": now.isoformat(timespec="seconds"), "spot": round(float(spot), 1), "rule": PLAN_TXT, "positions": plans,
            "sent": {k: v[-30:] for k, v in sent.items() if k in keys},
            "tested": {nm: v for nm, v in ((model.get("plans") or {}).get("overall") or {}).items() if nm in ("desk plan", "hold to expiry")},
            "status": "plan from VERIFIED_HISTORICAL option prices; positions from INDmoney; alerts only"}
    return book, pushes
