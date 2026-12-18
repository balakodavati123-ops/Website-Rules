"""Way out: the NIFTY options you hold at a loss, followed to their last useful exit (added 18 Dec 2026).

Once the options you hold are at least ₹5,000 under what you paid, the desk watches them as one book, on live sell prices (the bid)
every 15 seconds, until you sell them or until the final call on the day before their expiry:

  SELL NOW, loss down to ...   each step the loss shrinks to (₹15,000 / ₹10,000 / ₹5,000 under, then no loss after charges): one
                               alert with what selling now gets you. Two reads in a row. A step is ready again only after the book
                               sinks ₹5,000 under it once more (six a day at most).
  SELL NOW, bounce fading      the book won back at least ₹4,000 from its low and has given back 40% of that: one alert (two a day
                               at most). This is the call that was missing on the morning of 18 Dec 2026.
  TODAY'S EXIT LEVELS          at the first read of each day: where NIFTY has to be for no loss / ₹5,000 / ₹10,000 under.
  FINAL CALL                   the day before expiry at 14:30, and LAST CALL at 15:10 if still held: sell by 15:15.
  CLOSE PLAN                   15:20 each day: what you carry and the levels for the next session.

Levels and chances come from the options' own prices: each option's implied volatility, read from its live price, priced forward
with Black-Scholes on a trading clock (09:15 to 15:30, weekends and holidays count as no time, each night's gap as 75 minutes).
They assume volatility stays where it is. They are not a forecast of direction. Alerts only: nothing here places an order.
"""
from __future__ import annotations

import math
from datetime import date, datetime, time as dtime, timedelta

import numpy as np

DEEP_RS = 5000.0                                   # the watch starts once the book is this far under what you paid
STEPS = (15000.0, 10000.0, 5000.0, 0.0)            # SELL NOW steps: loss shrinks to this (0 = no loss after charges)
ARM_GAP_RS, REARM_RS, LADDER_CAP = 2000.0, 5000.0, 6
FADE_MIN_RS, FADE_GIVE, FADE_CAP = 4000.0, 0.4, 2
FINAL_HM, LAST_HM, OUT_HM, PLAN_HM = "14:30", "15:10", "15:15", "15:20"
OPEN_T, CLOSE_T = dtime(9, 15), dtime(15, 30)
SESSION_MIN, GAP_MIN = 375.0, 75.0                 # a session's minutes; one night's gap counted as 75 more
YEAR_MIN = (SESSION_MIN + GAP_MIN) * 252
LEVELS_EVERY, ODDS_EVERY, PATHS = 60.0, 300.0, 4000
ORDER_RS, CHG_PCT = 20.0, 0.002                    # charges: ₹20 an order each way, about 0.2% of premium for taxes and fees


def _rs(x: float) -> str:
    return f"{'-' if x < 0 else '+'}₹{abs(x):,.0f}"


def _Rs(x: float) -> str:                           # phone titles drop ₹ (ASCII only)
    return f"Rs {abs(x):,.0f}"


def _f(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- trading clock and prices
def _tday(d: date, hol: set) -> bool:
    return d.weekday() < 5 and d.isoformat() not in hol


def vmin(a: datetime, b: datetime, hol: set | None = None) -> float:
    """Trading minutes from a to b on the variance clock: session minutes, plus GAP_MIN for every session open crossed."""
    hol = hol or set()
    if b <= a:
        return 0.0
    tot, d = 0.0, a.date()
    while d <= b.date():
        if _tday(d, hol):
            o, c = datetime.combine(d, OPEN_T, a.tzinfo), datetime.combine(d, CLOSE_T, a.tzinfo)
            lo, hi = max(a, o), min(b, c)
            if hi > lo:
                tot += (hi - lo).total_seconds() / 60
            if a < o <= b:
                tot += GAP_MIN
        d += timedelta(days=1)
    return tot


def _ncdf(x):
    x = np.asarray(x, float)
    t = 1.0 / (1.0 + 0.2316419 * np.abs(x))
    p = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    up = 1.0 - np.exp(-x * x / 2.0) / math.sqrt(2 * math.pi) * p
    return np.where(x >= 0, up, 1.0 - up)


def price(kind: str, S, K: float, T: float, iv: float):
    """Black-Scholes (no rates) for a call or put; S may be an array. T in years on the trading clock."""
    S = np.asarray(S, float)
    if T <= 0 or iv <= 0:
        return np.maximum(S - K, 0.0) if kind == "CE" else np.maximum(K - S, 0.0)
    sd = iv * math.sqrt(T)
    d1 = (np.log(S / K) + 0.5 * sd * sd) / sd
    d2 = d1 - sd
    if kind == "CE":
        return S * _ncdf(d1) - K * _ncdf(d2)
    return K * _ncdf(-d2) - S * _ncdf(-d1)


def implied(kind: str, px: float, S: float, K: float, T: float) -> float | None:
    """The volatility at which the model price equals px (bisection), or None when px is at or under intrinsic value."""
    intr = max(S - K, 0.0) if kind == "CE" else max(K - S, 0.0)
    if T <= 0 or px <= intr + 0.05:
        return None
    lo, hi = 0.01, 3.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if float(price(kind, S, K, T, mid)) < px:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 5)


def _exp_dt(leg: dict, tz) -> datetime:
    return datetime.combine(date.fromisoformat(leg["expiry"]), CLOSE_T, tz)


def _value(legs: list, S, at: datetime, hol: set):
    """What the book is worth (₹) at NIFTY S at time `at`, volatility unchanged."""
    tot = 0.0
    for l in legs:
        T = vmin(at, _exp_dt(l, at.tzinfo), hol) / YEAR_MIN
        tot = tot + l["qty"] * price(l["kind"], S, l["strike"], T, l["iv"])
    return tot


def charges(cost: float, value: float, n_legs: int) -> float:
    """Round-trip charges, estimated: an order fee in and out per leg, plus about 0.2% of premium for taxes and exchange fees."""
    return round(2 * ORDER_RS * n_legs + CHG_PCT * (cost + value), 2)


def _prev_tday(d: date, hol: set) -> date:
    d -= timedelta(days=1)
    while not _tday(d, hol):
        d -= timedelta(days=1)
    return d


def _next_tday(d: date, hol: set) -> date:
    d += timedelta(days=1)
    while not _tday(d, hol):
        d += timedelta(days=1)
    return d


def final_day(legs: list, hol: set) -> date:
    """The day of the final call: the trading day before the nearest expiry (the expiry day itself only if nothing comes before)."""
    exp = min(date.fromisoformat(l["expiry"]) for l in legs)
    return _prev_tday(exp, hol)


def checkpoints(now: datetime, fday: date, hol: set) -> list:
    """(label, time) at which the levels are shown: now, today's 15:15, then each session to the final call at 09:30 and 15:15."""
    tz, out = now.tzinfo, []
    out.append(("now", now))
    d = now.date()
    if _tday(d, hol) and now.time() < dtime(15, 15):
        out.append((f"{d:%a} 15:15", datetime.combine(d, dtime(15, 15), tz)))
    d = _next_tday(d, hol) if (not _tday(d, hol) or now.time() >= dtime(9, 30)) else d
    while d <= fday:
        for hm in (dtime(9, 30), dtime(15, 15)):
            t = datetime.combine(d, hm, tz)
            if t > now and all(t != x[1] for x in out):
                out.append((f"{d:%a} {hm:%H:%M}", t))
        d = _next_tday(d, hol)
    return out


def level_for(legs: list, target: float, at: datetime, spot: float, hol: set) -> float | None:
    """The NIFTY level at which the book is worth `target` at time `at`. Puts only or calls only (else no single level)."""
    kinds = {l["kind"] for l in legs}
    if len(kinds) != 1:
        return None
    down = kinds == {"PE"}
    lo, hi = (spot * 0.85, spot * 1.0001) if down else (spot * 0.9999, spot * 1.15)
    v = lambda s: float(_value(legs, s, at, hol))
    if (v(lo) if down else v(hi)) < target:
        return None
    if v(spot) >= target:                                              # already there at today's NIFTY
        return round(spot, 1)
    for _ in range(50):
        mid = (lo + hi) / 2
        if (v(mid) >= target) == down:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 1)


def odds(legs: list, targets: list, now: datetime, until: datetime, spot: float, hol: set, seed: int = 7) -> dict:
    """Chance the book reaches each target value before `until`, and where it ends at `until`: NIFTY simulated on the trading
    clock with the book's own implied volatility (average of the legs), no drift. Returns {"touch": [...], "end_up": p}."""
    total = vmin(now, until, hol)
    if total <= 0:
        return {}
    n = max(1, int(round(total / 5)))
    dt = total / n
    iv = float(np.mean([l["iv"] for l in legs]))
    rng = np.random.default_rng(seed)
    z = rng.standard_normal((n, PATHS))
    step_sd = iv * math.sqrt(dt / YEAR_MIN)
    logS = np.log(spot) + np.cumsum(-0.5 * step_sd ** 2 + step_sd * z, axis=0)
    exp_v = [vmin(now, _exp_dt(l, now.tzinfo), hol) for l in legs]
    best = np.full(PATHS, -np.inf)
    val = None
    for i in range(n):
        S = np.exp(logS[i])
        el = (i + 1) * dt
        val = sum(l["qty"] * price(l["kind"], S, l["strike"], max(0.0, (ev - el)) / YEAR_MIN, l["iv"]) for l, ev in zip(legs, exp_v))
        best = np.maximum(best, val)
    v0 = float(_value(legs, spot, now, hol))
    return {"touch": [round(float(np.mean(best >= t)) * 100, 1) for t in targets], "end_up": round(float(np.mean(val >= v0)) * 100, 1),
            "end_mid": round(float(np.median(val)), 0), "paths": PATHS, "iv": round(iv * 100, 2)}


# ---------------------------------------------------------------- the watch
def _legs(raw: list, spot: float, now: datetime, hol: set) -> list:
    out = []
    for r in raw or []:
        q, avg = _f(r.get("qty")), _f(r.get("avg"))
        if not q or q <= 0 or avg is None:
            continue
        try:
            _, exp, k, kind = str(r["key"]).split("|")
        except (KeyError, ValueError):
            continue
        bid, ask, ltp = _f(r.get("bid")), _f(r.get("ask")), _f(r.get("ltp"))
        sell = bid or ltp
        mid = (bid + ask) / 2 if bid and ask and ask >= bid else (ltp or bid)
        l = {"key": r["key"], "name": r.get("name") or f"{float(k):.0f} {kind}", "qty": q, "avg": avg, "kind": kind, "strike": float(k),
             "expiry": exp, "sell": sell, "mid": mid}
        if spot and mid:
            T = vmin(now, _exp_dt(l, now.tzinfo), hol) / YEAR_MIN
            l["iv"] = implied(kind, mid, spot, float(k), T)
        out.append(l)
    return out


def _names(legs: list) -> str:
    return " + ".join(l["name"] for l in legs)


def _lvl_line(st: dict, which: str = "next") -> str:
    """The levels for the next useful checkpoint, as one line."""
    L = st.get("levels") or {}
    rows = L.get("rows") or []
    if not rows:
        return ""
    r = rows[0] if which == "now" else next((x for x in rows if x["at"] != "now"), rows[0])
    pnl = st.get("pnl") or 0.0                                        # steps the book has already reached are left out
    parts = [f"{'no loss' if s == 0 else f'-Rs {s / 1000:.0f}k'} at NIFTY {v:,.0f}" for s, v in zip(STEPS[::-1], r["nifty"][::-1]) if v and pnl < -s]
    return f"{r['at']}: " + ", ".join(parts) if parts else ""


def step(st: dict, now: datetime, raw_legs: list, spot: float | None, hol: set | None = None) -> tuple[dict, list]:
    """One live read (about every 15 seconds in market hours). raw_legs: the options you hold, [{"key": "NIFTY|exp|strike|PE",
    "name", "qty", "avg", "bid", "ask", "ltp"}]. Returns (state, pushes as (title, body, priority, tags))."""
    hol = hol or set()
    st = dict(st or {})
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    legs = _legs(raw_legs, spot, now, hol)
    if not legs:
        if st.get("on"):
            st.update(on=False, ended=now.isoformat(timespec="seconds"), why_end="nothing held any more")
        return st, []
    sig = sorted(f"{l['key']}:{l['qty']:g}:{l['avg']:g}" for l in legs)
    if st.get("sig") != sig:                                          # new positions (or more bought): start again from them
        st = {"sig": sig, "on": False, "since": now.isoformat(timespec="seconds"), "fired": [], "n_ladder": 0, "n_fade": 0, "day": today,
              "sent": {}, "worst": None, "best": None}
    if st.get("day") != today:
        st.update(day=today, n_ladder=0, n_fade=0, sent={}, lo=None, hi=None, day_worst=None, day_best=None, rc={})
    if any(not l["sell"] for l in legs):
        st["note"] = "no live price for every leg on this read"
        return st, []
    cost = sum(l["qty"] * l["avg"] for l in legs)
    value = sum(l["qty"] * l["sell"] for l in legs)
    chg = charges(cost, value, len(legs))
    pnl = round(value - cost - chg, 2)
    st.update(at=now.isoformat(timespec="seconds"), spot=spot, cost=round(cost, 2), value=round(value, 2), charges=chg, pnl=pnl,
              legs=[{k: l.get(k) for k in ("key", "name", "qty", "avg", "sell", "iv", "expiry")} for l in legs], note=None)
    if st.get("worst") is None or pnl < st["worst"]:
        st["worst"], st["worst_at"] = pnl, f"{now:%a %H:%M}"
    if st.get("best") is None or pnl > st["best"]:
        st["best"], st["best_at"] = pnl, f"{now:%a %H:%M}"
    if not st.get("on") and pnl <= -DEEP_RS:
        st["on"], st["on_at"] = True, now.isoformat(timespec="seconds")
    if not st.get("on"):
        return st, []
    fday = final_day(legs, hol)
    st["final_day"] = fday.isoformat()
    priced = spot and all(l.get("iv") for l in legs)
    if priced and now.timestamp() - (st.get("lv_ts") or 0) >= LEVELS_EVERY:
        st["lv_ts"] = now.timestamp()
        tgts = [cost + chg - s for s in STEPS]                        # book values for each step
        st["levels"] = {"steps": list(STEPS), "rows": [{"at": lab, "nifty": [level_for(legs, t, at, spot, hol) for t in tgts]}
                                                      for lab, at in checkpoints(now, fday, hol)]}
        until = datetime.combine(fday, dtime(15, 15), now.tzinfo)
        if now.timestamp() - (st.get("od_ts") or 0) >= ODDS_EVERY and until > now:
            st["od_ts"] = now.timestamp()
            o = odds(legs, tgts, now, until, spot, hol)
            if o:
                st["odds"] = {**o, "until": f"{fday:%a %d %b} 15:15", "steps": list(STEPS), "at": hm}
        exp_at = datetime.combine(min(date.fromisoformat(l["expiry"]) for l in legs), CLOSE_T, now.tzinfo)
        st["if_flat"] = {"final": round(float(_value(legs, spot, datetime.combine(fday, dtime(15, 15), now.tzinfo), hol)) - cost - chg, 0),
                         "expiry": round(float(_value(legs, spot, exp_at, hol)) - cost - chg, 0),
                         "no_loss_nifty": level_for(legs, cost + chg, exp_at, spot, hol)}
    live = OPEN_T <= now.time() <= CLOSE_T and _tday(now.date(), hol)
    if not live:
        return st, []
    return st, _alerts(st, now, hm, legs, pnl, value, fday)


def _alerts(st: dict, now: datetime, hm: str, legs: list, pnl: float, value: float, fday: date) -> list:
    out, sent, rc = [], st.setdefault("sent", {}), st.setdefault("rc", {})
    names = _names(legs)
    px = ", ".join(f"{l['name']} Rs {l['sell']:.2f}" for l in legs)
    tail = "Alert only: you place the orders."
    if st.get("day_worst") is None or pnl < st["day_worst"]:
        st["day_worst"], st["day_worst_at"] = pnl, hm
    if st.get("day_best") is None or pnl > st["day_best"]:
        st["day_best"], st["day_best_at"] = pnl, hm
    if not sent.get("morning"):                                       # first read of the day: today's levels
        sent["morning"] = hm
        line = _lvl_line(st, "now")
        out.append((f"TODAY'S EXIT LEVELS: {names}", f"Now {_rs(pnl)} after charges ({px}).\n" + (line + "\n" if line else "") +
                    f"Final call {fday:%a %d %b} 14:30. The desk sends SELL NOW as the loss shrinks to each step and if a bounce fades. {tail}",
                    4, "compass"))
    fired = set(st.get("fired") or [])
    for s in STEPS:                                                   # a fired step is ready again once the book sinks ₹5,000 under it
        if s in fired and pnl <= -s - REARM_RS:
            fired.discard(s)
    hit = [s for s in STEPS if s not in fired and pnl >= -s and (st.get("worst") or 0) <= -s - ARM_GAP_RS]
    rc["ladder"] = rc.get("ladder", 0) + 1 if hit else 0
    if rc["ladder"] >= 2 and st.get("n_ladder", 0) < LADDER_CAP:
        s = min(hit)
        fired.update(x for x in STEPS if x >= s)
        st["n_ladder"], rc["ladder"] = st.get("n_ladder", 0) + 1, 0
        st.setdefault("log", []).append({"at": f"{now:%a %H:%M}", "kind": "step", "step": s, "pnl": pnl})
        head = "SELL NOW: no loss" if s == 0 else f"SELL NOW: loss down to {_Rs(pnl)}"
        nxt = [x for x in STEPS if x < s]
        line = _lvl_line(st, "now")
        out.append((f"{head} ({names})",
                    f"Selling both now: {_rs(pnl)} after charges, from {_rs(st['worst'])} at the worst ({st.get('worst_at')}).\nBids: {px}.\n" +
                    (f"Next step {('no loss' if nxt[0] == 0 else _rs(-nxt[0]))}; {line}.\n" if nxt and line else "") +
                    f"Your exit goal, not a forecast: the market can turn back. {tail}", 5, "rotating_light"))
    st["fired"] = sorted(fired)
    if st.get("lo") is None or pnl < st["lo"]:                        # the bounce: low, best since the low, and what is given back
        st["lo"], st["hi"], st["lo_at"] = pnl, pnl, hm
    if pnl > st["hi"]:
        st["hi"], st["hi_at"] = pnl, hm
    won = st["hi"] - st["lo"]
    fade = won >= FADE_MIN_RS and st["hi"] - pnl >= FADE_GIVE * won
    rc["fade"] = rc.get("fade", 0) + 1 if fade else 0
    if rc["fade"] >= 2 and st.get("n_fade", 0) < FADE_CAP:
        st["n_fade"], rc["fade"] = st.get("n_fade", 0) + 1, 0
        st.setdefault("log", []).append({"at": f"{now:%a %H:%M}", "kind": "fade", "pnl": pnl, "best": st["hi"]})
        out.append((f"SELL NOW: bounce fading, {_Rs(pnl)} {'under cost' if pnl < 0 else 'over cost'} ({names})",
                    f"From {_rs(st['lo'])} ({st['lo_at']}) back to {_rs(st['hi'])} ({st['hi_at']}), now {_rs(pnl)}: {FADE_GIVE:.0%} of the bounce "
                    f"is gone.\nBids: {px}.\nYour exit rule, not a forecast. {tail}", 5, "chart_with_downwards_trend"))
        st["lo"], st["hi"], st["lo_at"], st["hi_at"] = pnl, pnl, hm, hm
    st["log"] = (st.get("log") or [])[-30:]
    if now.date() >= fday:
        ff = st.get("if_flat") or {}
        if hm >= FINAL_HM and not sent.get("final"):
            sent["final"] = hm
            xl = ff.get("no_loss_nifty")
            out.append((f"FINAL CALL: sell {names} by {OUT_HM} today",
                        f"Now {_rs(pnl)} after charges ({px}).\nTomorrow is expiry: if NIFTY stays at {st.get('spot') or 0:,.0f}, they end "
                        f"at {_rs(ff.get('expiry') or 0)}." + (f" No loss at expiry needs NIFTY at {xl:,.0f} at tomorrow's close." if xl else "") +
                        f"\nThe plan you asked for ends here: out by {OUT_HM}. {tail}", 5, "bell"))
        elif hm >= LAST_HM and sent.get("final") and not sent.get("last"):
            sent["last"] = hm
            out.append((f"LAST CALL: still holding {names}", f"Now {_rs(pnl)} after charges ({px}). Out by {OUT_HM}. {tail}", 5, "bell"))
    if hm >= PLAN_HM and not sent.get("plan") and now.date() < fday:
        sent["plan"] = hm
        line = _lvl_line(st)
        o = st.get("odds") or {}
        ch = ""
        if o.get("touch"):
            ch = "\nChance by the final call (option prices' own volatility): " + ", ".join(
                f"{'no loss' if s == 0 else f'-Rs {s / 1000:.0f}k'} {p:.0f}%" for s, p in zip(o["steps"][::-1], o["touch"][::-1]))
        out.append((f"CLOSE PLAN: carrying {names}, {_Rs(pnl)} {'under' if pnl < 0 else 'over'}",
                    f"Now {_rs(pnl)} after charges ({px}).\n{line}{ch}\nFinal call {fday:%a %d %b} 14:30, out by 15:15. {tail}", 3, "crescent_moon"))
    return out
