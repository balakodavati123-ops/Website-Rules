"""The 2-hour call: where NIFTY is likely to go over the next two hours, and the one option to buy for it. It is the Quantum desk's BUY call
since 23 Dec 2026 (its older look-alike-day call lost on real prices and stays locked: quantum.lock_why).

Two scores between -1 and +1, read every 10 minutes from 11:46 to 14:06 (backtest and live use the functions below, quant/run_trend_call.py):
  price     NIFTY against yesterday's close, today's open and today's average price (each in units of a normal day's move), its place in
            the day's range, and whether it is outside the first 15 minutes' range
  options   put writers against call writers and call against put volume within 300 points, the extra paid for puts 200 points away over
            calls 200 points away (against the last 20 days, and against 09:31 today), and the last 30 minutes' writing
The call is their average. It fires the first time in the day that the average is 0.50 or more with both scores on the same side (0.20 or more
each). After that trade is closed it keeps looking every 10 minutes to 13:59: when it fires again, the next trade is shown with its entry, stop and
target, on paper, because second trades made next to nothing in the tests ("again" in docs/models/trend_call.json).

A phone BUY goes out only when your breadth-and-flow rule fires the same way at that moment and the option has 3 or more days left: those
are the trades that made money. The rest are followed on paper. Exit: -30% stop, +50% target, once the option is 15% up it is sold when
half of its best gain is gone, two hours at most. Alerts only: nothing is ordered.

Since 30 Dec 2026 (quant/run_switch.py, docs/models/switch.json), for days that turn round:
  SWITCH    your breadth-and-flow rule fired one way and later the same day (09:46-14:06) fires the other way. One message: sell the options on
            the old side, buy the new one, with its stop, target and exit. It happened on 23 days with 3 or more days to expiry, so its record is
            small, and the message says so. With under 3 days left, or after your daily STOP, it only says what to sell.
  EARLY     from 11:16 to 11:45, before the call can fire, a reading of 0.50 or more is no BUY, but an option against it is a SELL."""
from __future__ import annotations

import json
import statistics
from datetime import date, datetime
from pathlib import Path

FIRST, LAST, STEP = 150, 280, 10                         # minute bars counted from 09:15: 150 is the 11:45 bar, read at 11:46
FIRE, EACH, MIN_DAYS = 0.50, 0.20, 3
STOP, TARGET, LOCK_AT, LOCK_KEEP, HOLD = 0.30, 0.50, 0.15, 0.50, 120
OUT_HM = "15:26"
WINDOW = ("11:46", "13:59")                              # the first and last minute a call can fire
KEEP_DAYS, KEEP_REC = 40, 300
FLIP_FROM, FLIP_TO, FLIP_TRY = "09:46", "14:06", 5      # your rule turning round during the day; minutes to wait for the new option's price
EARLY = 120                                             # the 11:15 bar, read at 11:16: from here a reading against an option you hold is a SELL


def _clip(x: float) -> float:
    return max(-1.5, min(1.5, x)) / 1.5


def _hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _m(hm: str) -> int:
    return int(hm[:2]) * 60 + int(hm[3:5])


def _rs(v: float) -> str:
    return f"{'+' if v >= 0 else '-'}₹{abs(v):,.0f}"


def minutes(bars: list[list]) -> list[tuple]:
    """Today's finished one-minute bars [HH:MM, open, high, low, close, ...] as (open, high, low, close) from 09:15, a missing minute filled
    with the price before it."""
    by = {}
    for b in bars or []:
        i = _m(b[0]) - 555
        if 0 <= i < 375 and b[4]:
            by[i] = tuple(float(x) for x in b[1:5])
    if not by:
        return []
    out, last = [], by[min(by)][0]
    for i in range(max(by) + 1):
        out.append(by.get(i) or (last,) * 4)
        last = out[-1][3]
    return out


# ---------------------------------------------------------------------------------------------------------------- the two scores
def day_vol(closes: list[float]) -> float | None:
    """The normal day's move in %, from the last 21 daily closes (never under 0.35)."""
    import math
    c = [x for x in closes if x][-21:]
    if len(c) < 11:
        return None
    r = [math.log(b / a) * 100 for a, b in zip(c, c[1:])]
    mu = sum(r) / len(r)
    return max(0.35, math.sqrt(sum((x - mu) ** 2 for x in r) / len(r)))


def price_score(bars: list, prev_close: float, vol: float) -> dict:
    """bars: today's finished minutes [open, high, low, close] from 09:15. Returns the score and its parts."""
    c = bars[-1][3]
    h, lo = max(b[1] for b in bars), min(b[2] for b in bars)
    avg = sum(b[3] for b in bars) / len(bars)
    h15, l15 = max(b[1] for b in bars[:15]), min(b[2] for b in bars[:15])
    day, opn, mean = (c / prev_close - 1) * 100, (c / bars[0][0] - 1) * 100, (c / avg - 1) * 100
    pos = (c - lo) / (h - lo + 1e-9)
    brk = 1.0 if c > h15 else -1.0 if c < l15 else 0.0
    v = max(0.35, vol)
    return {"score": (_clip(day / v) + _clip(opn / v) + _clip(mean / v * 3) + 2 * (pos - 0.5) + brk) / 5, "day_pct": round(day, 2),
            "open_pct": round(opn, 2), "avg_pct": round(mean, 2), "place": round(pos, 2), "range15": brk}


def legs_of(rows: list[dict]) -> dict:
    """An Upstox option chain as {(strike, 'CE' or 'PE'): {px, bid, ask, vol, oi, base, key}}; px is the middle of bid and ask."""
    out = {}
    for r in rows or []:
        for side, kind in (("call_options", "CE"), ("put_options", "PE")):
            o = r.get(side) or {}
            m = o.get("market_data") or {}
            b, a, l_ = m.get("bid_price") or 0, m.get("ask_price") or 0, m.get("ltp") or 0
            out[(int(float(r["strike_price"])), kind)] = {"px": (b + a) / 2 if b and a and a - b <= 0.05 * a + 1 else l_, "bid": b or None, "ask": a or None,
                                                          "vol": m.get("volume") or 0, "oi": m.get("oi"), "base": m.get("prev_oi"), "key": o.get("instrument_key")}
    return out


def skew_of(L: dict, spot: float) -> float | None:
    """What the put 200 points below costs over the call 200 points above, in units of the at-the-money straddle."""
    k = int(round(spot / 50) * 50)
    p = [(L.get(x) or {}).get("px") or 0 for x in ((k, "CE"), (k, "PE"), (k - 200, "PE"), (k + 200, "CE"))]
    return (p[2] - p[3]) / (p[0] + p[1]) if min(p) > 0 else None


def _writing(L: dict, spot: float, base: dict | None = None) -> float:
    """(put OI added - call OI added) / both, within 300 points; since yesterday's close, or since base {'25500CE': oi}."""
    add = {"CE": 0.0, "PE": 0.0}
    for (k, t), o in L.items():
        b = o["base"] if base is None else base.get(f"{k}{t}")
        if abs(k - spot) <= 300 and o["oi"] is not None and b:
            add[t] += o["oi"] - b
    d = abs(add["CE"]) + abs(add["PE"])
    return (add["PE"] - add["CE"]) / d if d else 0.0


def _volume(L: dict, spot: float) -> float:
    v = {t: sum(o["vol"] or 0 for (k, x), o in L.items() if x == t and abs(k - spot) <= 300) for t in ("CE", "PE")}
    return (v["CE"] - v["PE"]) / (v["CE"] + v["PE"]) if v["CE"] + v["PE"] else 0.0


def option_score(L: dict, spot: float, oi_back: dict | None, skew_open: float | None, skew_hist: list[float]) -> dict:
    """skew_hist: the daily medians of the skew, oldest first (the last 20 are used; under 8 days that part counts as 0)."""
    fl = (_writing(L, spot) + _volume(L, spot)) / 2
    sk = skew_of(L, spot)
    h = skew_hist[-20:]
    level = _clip((sk - statistics.median(h)) / max(0.01, statistics.stdev(h))) if sk is not None and len(h) >= 8 else 0.0
    change = _clip((sk - skew_open) / 0.06) if sk is not None and skew_open is not None else 0.0
    w30 = _writing(L, spot, oi_back) if oi_back else 0.0
    return {"score": (max(-0.5, min(0.5, fl)) * 2 + level + change + max(-1.0, min(1.0, w30)) * 0.5) / 3.5, "flow": round(fl, 2),
            "skew": None if sk is None else round(sk, 4), "skew_level": round(level, 2), "skew_change": round(change, 2), "writing30": round(w30, 2)}


def side_of(p: float, q: float) -> int:
    """+1 calls, -1 puts, 0 no call."""
    t = (p + q) / 2
    s = 1 if t > 0 else -1
    return s if abs(t) >= FIRE and p * s >= EACH and q * s >= EACH else 0


# ------------------------------------------------------------------------------------------------------------------- the exit rule
def exit_why(ret: float, best: float, held: int) -> str | None:
    """ret and best: the option's gain now and at its best, as a share of what was paid; held in minutes."""
    return ("STOP" if ret <= -STOP else "TARGET" if ret >= TARGET else "LOCK" if best >= LOCK_AT and ret <= best * (1 - LOCK_KEEP) else
            "TIME" if held >= HOLD else None)


# ------------------------------------------------------------------------------------------------------------------- the live desk
def load_model(path: Path | str) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def restore(saved: dict | None, today: str, model: dict) -> dict:
    """Yesterday's state rolled over: the skew history and the paper record stay, the day starts clean."""
    s = saved if isinstance(saved, dict) else {}
    if s.get("day") == today:
        return s
    hist = {d: v for d, v in (model.get("skew_days") or [])}
    hist.update({d: v for d, v in s.get("skew_days") or []})
    if s.get("day") and len(s.get("skews") or []) >= 8:
        hist[s["day"]] = round(statistics.median(s["skews"]), 5)
    return {"day": today, "skew_days": sorted(hist.items())[-KEEP_DAYS:], "record": (s.get("record") or [])[-KEEP_REC:], "skews": [], "skew_open": None,
            "oi": {}, "reads": [], "calls": [], "active": None, "fired": None, "now": None, "looked": None, "rule_first": None, "flip_due": None, "switch": None, "early": None}


def read(st: dict, m: int, bars: list, L: dict, prev_close: float | None, vol: float | None) -> dict | None:
    """The reading at finished minute bar m (0 = 09:15); keeps what later readings need. None when something is missing."""
    if not bars or not L or not prev_close or not vol or m < 16:
        return None
    spot = bars[-1][3]
    sk = skew_of(L, spot)
    if st.get("skew_open") is None and m <= 25 and sk is not None:
        st["skew_open"] = round(sk, 5)
    slot = m // STEP * STEP
    if str(slot) not in st["oi"] and m >= 30:                       # every 10 minutes: the open interest near the price, and the skew
        st["oi"] = {k: v for k, v in st["oi"].items() if int(k) >= slot - 30}
        st["oi"][str(slot)] = {f"{k}{t}": o["oi"] for (k, t), o in L.items() if abs(k - spot) <= 600 and o["oi"]}
        if sk is not None and slot <= 290:
            st["skews"].append(round(sk, 5))
    if m < 30:
        return None
    P = price_score(bars, prev_close, vol)
    Q = option_score(L, spot, st["oi"].get(str(slot - 30)), st.get("skew_open"), [v for _, v in st.get("skew_days") or []])
    r = {"m": m, "hm": _hm(m + 556), "spot": round(spot, 2), "price": round(P["score"], 3), "options": round(Q["score"], 3),
         "score": round((P["score"] + Q["score"]) / 2, 3), "side": side_of(P["score"], Q["score"]), "parts": {**{k: v for k, v in P.items() if k != "score"}, **{k: v for k, v in Q.items() if k != "score"}},
         "missing": [w for w, bad in (("the 09:31 skew", st.get("skew_open") is None), ("30 minutes of open interest", str(slot - 30) not in st["oi"]),
                                      ("8 days of skew", len(st.get("skew_days") or []) < 8)) if bad]}
    st["now"] = r
    if not st["reads"] or st["reads"][-1][0] != _hm(slot + 556):
        st["reads"].append([_hm(slot + 556), r["score"], r["price"], r["options"], round(spot, 1)])
    return r


def record_line(model: dict) -> str:
    b, a = model.get("buy") or {}, model.get("all") or {}
    if not b.get("n"):
        return "Record: none yet"
    u = b.get("unseen") or {}
    return (f"Tested on real option prices {str(b.get('from'))[:4]}-{str(b.get('to'))[:4]}, after costs: {b['n']} trades, {b['win_pct']:.0f}% won, {_rs(b['avg_rs'])} a lot on average"
            + (f"; since Jul 2025 {u['n']} trades, {u['win_pct']:.0f}% won, {_rs(u['avg_rs'])}" if u.get("n") else "")
            + (f". Without your rule or with under 3 days left it is paper only (all {a['n']} trades: {_rs(a['avg_rs'])})" if a.get("n") else ""))


def _follow(st: dict, a: dict, hm: str, quote, charge) -> tuple[bool, list]:
    """One minute of an open trade on the tested exit: (closed now?, pushes). Paper trades send nothing."""
    bid, pushes = (quote([a["key"]]).get(a["key"]) or (None, None))[0], []
    if not bid:
        return False, pushes
    bid = float(bid)
    ret = bid / a["entry"] - 1
    a["now"], a["best"] = bid, max(a.get("best") or 0.0, bid)
    best = a["best"] / a["entry"] - 1
    if best >= LOCK_AT:
        new = round(a["entry"] * (1 + best * (1 - LOCK_KEEP)), 2)
        if not a.get("locked") and not a["paper"]:
            pushes.append((f"MOVE STOP to ₹{new:.2f} · {a['name']} (quantum)", f"It is {best * 100:.0f}% up from ₹{a['entry']:.2f}. From here half of its best gain is kept: "
                           "a SELL alert comes when it falls that far.", 4, "lock"))
        a["locked"], a["stop"] = a.get("locked") or hm, new
    why = exit_why(ret, best, _m(hm) - _m(a["at"])) or ("TIME" if hm >= OUT_HM else None)
    if not why:
        return False, pushes
    rs = _close(st, a, hm, bid, why, charge)
    if not a["paper"]:
        what = {"STOP": "stop", "TARGET": "target", "LOCK": "half of its best gain is gone", "TIME": "two hours are up"}[why]
        pushes.append((f"SELL {a['name']} @ ₹{bid:.2f} · {why} (quantum)", f"Bought ₹{a['entry']:.2f} at {a['at']} → ₹{bid:.2f}: {_rs(rs)} a lot after charges ({what}).\n"
                       "Alert only: you place the order.", 5, "atom_symbol"))
    return True, pushes


def _close(st: dict, a: dict, hm: str, bid: float, why: str, charge) -> float:
    rs = round((bid - a["entry"]) * a["lot"] - charge(a["entry"] * a["lot"], bid * a["lot"]), 1)
    a.update({"status": "CLOSED", "exit": bid, "exit_at": hm, "why_out": why, "rs": rs})
    st["record"] = (st.get("record") or [])[-KEEP_REC:] + [{k: a.get(k) for k in ("day", "at", "exit_at", "name", "expiry", "side", "entry", "exit", "why_out", "rs", "paper", "why_paper", "score", "spot", "again", "switch")}]
    return rs


def running(st: dict | None) -> dict | None:
    """The one trade your phone was told to BUY and has not been told to sell yet: the switch's or the 2-hour call's (never both); else the
    paper trade being followed, or None."""
    sw = ((st or {}).get("switch") or {}).get("call") or {}
    return sw if sw.get("status") == "OPEN" and not sw.get("paper") else (st or {}).get("active")


def switch_line(model: dict) -> str:
    x = (model.get("switch") or {}).get("new_side") or {}
    return (f"A small record: {x['n']} days like this since {str(x.get('from'))[:4]}, {x['win_pct']:.0f}% won, {_rs(x['avg_rs'])} a lot on average, worst {_rs(x['worst_rs'])}") if x.get("n") else "No record yet"


def _flip(st: dict, now: datetime, hm: str, day: str, r: dict | None, L: dict, expiry: str | None, rule_side: int, quote, lot: int, model: dict, charge, held: list, stopped: bool) -> list:
    """Your rule fired one way today and now fires the other way: the first time it does, SELL the old side and BUY the new one."""
    if not (FLIP_FROM <= hm <= FLIP_TO) and not st.get("flip_due") or st.get("switch"):
        return []
    f, due = st.get("rule_first"), st.get("flip_due")
    if not f:
        if rule_side:
            st["rule_first"] = {"side": rule_side, "at": hm}
        return []
    if not due:
        if rule_side != -f["side"]:
            return []
        due = st["flip_due"] = {"side": rule_side, "at": hm}
    s, late = due["side"], _m(hm) - _m(due["at"])
    if rule_side == -s:                                                # it turned straight back before there was a price
        st["flip_due"] = None
        return []
    kind, spot = "CE" if s > 0 else "PE", (r or {}).get("spot")
    k = int(round(spot / 50) * 50) if spot else None
    o = L.get((k, kind)) or {}
    ask = float(((quote([o["key"]]).get(o["key"]) or (None, None))[1] if o.get("key") else 0) or o.get("ask") or 0)
    if (ask < 2 or not o.get("key") or not expiry) and late < FLIP_TRY:
        return []                                                      # no price yet: the next minute tries again
    left = (date.fromisoformat(expiry) - now.date()).days if expiry else None
    word, was = ("CALLS", "puts") if s > 0 else ("PUTS", "calls")
    old = [l for l in held if l.get("qty") and l.get("kind") == ("PE" if s > 0 else "CE")]
    same = [l for l in held if l.get("qty") and l.get("kind") == kind]
    a = st.get("active") or {}
    mine = bool(a and not a.get("paper") and a.get("kind") == kind)     # the 2-hour BUY is already on the new side
    if ask < 2 or not o.get("key"):
        no = "there is no price for the new option"
    elif stopped:
        no = "your daily loss STOP is on"
    elif left < MIN_DAYS:
        no = f"the option has {left} day{'s' if left != 1 else ''} left (3 or more needed)"
    elif mine:
        no = f"you were already told to buy {a['name']} at {a['at']}"
    elif same:
        no = f"you already hold {', '.join(l['name'] for l in same)}"
    else:
        no = None
    out = []
    if a and not a.get("paper") and a.get("kind") != kind:              # a BUY on the old side is still open: it ends here
        bid = float((quote([a["key"]]).get(a["key"]) or (None, None))[0] or a.get("now") or a["entry"])
        _close(st, a, hm, bid, "TURN", charge)
        st["active"] = None
        if a["name"] not in [l["name"] for l in old]:
            old = old + [{"name": a["name"], "kind": a["kind"], "qty": a["lot"]}]
    until = _hm(min(_m(hm) + HOLD, _m(OUT_HM)))
    call = None
    if ask >= 2 and o.get("key") and not mine:
        call = {"day": day, "at": hm, "name": f"{k} {kind}", "key": o["key"], "strike": k, "kind": kind, "expiry": expiry, "side": "CALL" if s > 0 else "PUT", "entry": round(ask, 2),
                "stop": round(ask * (1 - STOP), 2), "target": round(ask * (1 + TARGET), 2), "until": until, "lot": lot, "status": "OPEN", "paper": no is not None, "why_paper": no,
                "spot": spot, "score": (r or {}).get("score"), "switch": True, "source": "your rule turned round"}
    names = ", ".join(l["name"] for l in old)
    st["switch"] = {"at": hm, "side": s, "first": f, "until": until, "buy": no is None, "why_paper": no, "call": call, "sell": [l["name"] for l in old]}
    st["flip_due"] = None
    M = model.get("switch") or {}
    keep = M.get("old_side") if left is not None and left >= MIN_DAYS else None
    lines = [f"Your rule said {was} at {f['at']} and says {word.lower()} now" + (f": NIFTY {spot:,.0f}." if spot else ".")]
    if old:
        lines.append(f"SELL {names}" + (f": kept after a turn like this, the old side lost {_rs(keep['avg_rs'])[1:]} a lot on average." if keep and keep.get("avg_rs", 0) < 0 else "."))
    if no is None:
        lines += [f"BUY 1 lot {k} {kind} at ₹{ask:.2f} (₹{ask * lot:,.0f}) · Target ₹{call['target']:.2f} · Stop ₹{call['stop']:.2f} · Exit by {until}",
                  f"At most about {_rs(-(ask * STOP * lot + 60))} at the stop. {switch_line(model)}."]
        title = f"SWITCH to {word}: SELL {names}, then BUY {k} {kind} @ ₹{ask:.2f}" if old else f"BUY {call['side']} · NIFTY {k} {kind} @ ₹{ask:.2f} · your rule turned (quantum)"
    else:
        lines.append(f"No new BUY: {no}.")
        title = f"SELL {names} · your rule turned to {word}" if old else f"Your rule turned to {word} · no BUY"
    lines.append("Alert only: you place the order" + ("s." if old and no is None else "."))
    out.append((title, "\n".join(lines), 5 if old or no is None else 4, "arrows_counterclockwise"))
    return out


def step(st: dict, now: datetime, r: dict | None, L: dict, expiry: str | None, rule_side: int, quote, lot: int, model: dict, charge, held: list | None = None,
         stopped: bool = False) -> tuple[dict, list]:
    """Once a minute. r: this minute's reading; L and expiry: the nearest chain that does not expire today; rule_side: your rule's side when
    it FIRES (0 when it only leans). quote(keys) -> {key: (bid, ask)}; charge(buy value, sell value) -> Rs. held: the NIFTY options you hold
    [{"name", "kind", "qty"}]; stopped: today's loss STOP is on. Returns (state, pushes)."""
    hm, day = now.strftime("%H:%M"), now.strftime("%Y-%m-%d")
    pushes: list = []
    pushes += _flip(st, now, hm, day, r, L, expiry, rule_side, quote, lot, model, charge, held or [], stopped)
    sw = (st.get("switch") or {}).get("call") or {}
    if sw.get("status") == "OPEN":
        pushes += _follow(st, sw, hm, quote, charge)[1]
    a = st.get("active")
    if a:
        done, p = _follow(st, a, hm, quote, charge)
        if done:
            st["active"] = None
            st["looked"] = (_m(hm) - 556) // STEP                          # the next trade: from the next 10-minute look, as tested
        return st, pushes + p
    st["days_left"] = (date.fromisoformat(expiry) - now.date()).days if expiry else None        # Desk TV says it when a BUY is ruled out today
    if r and EARLY <= r["m"] < FIRST and r["side"] and rule_side != -r["side"] and not st.get("early"):
        st["early"] = {"at": hm, "side": r["side"], "score": r["score"], "until": _hm(_m(hm) + HOLD)}       # no trade: only the options against it (view)
    if not r or not (FIRST <= r["m"] <= LAST + 3) or r["m"] % STEP > 3 or st.get("looked") == r["m"] // STEP or not expiry:
        return st, pushes
    st["looked"] = r["m"] // STEP                                      # one look every 10 minutes, as tested
    if not r["side"]:
        return st, pushes
    s, k = r["side"], int(round(r["spot"] / 50) * 50)
    kind = "CE" if s > 0 else "PE"
    o = L.get((k, kind)) or {}
    ask = float(o.get("ask") or 0)
    if ask < 2 or not o.get("key"):
        return st, pushes                                             # no price for the option: the next reading tries again
    left = (date.fromisoformat(expiry) - now.date()).days
    way = "UP" if s > 0 else "DOWN"
    if st.get("fired"):                                                # not the day's first: followed on paper
        return st, pushes + _again(st, r, s, k, kind, ask, o["key"], expiry, rule_side, lot, model, day, hm)
    st["fired"] = {"at": hm, "side": s, "score": r["score"], "until": _hm(min(_m(hm) + HOLD, _m(OUT_HM)))}
    if rule_side == -s:
        why_paper = f"your rule fires the other way ({'calls' if rule_side > 0 else 'puts'})"
    elif left < MIN_DAYS:
        why_paper = f"the option has {left} day{'s' if left != 1 else ''} left (3 or more needed)"
    elif rule_side == 0:
        why_paper = "your rule is not firing with it"
    else:
        why_paper = None
    sw = (st.get("switch") or {}).get("call") or {}
    if why_paper is None and sw.get("status") == "OPEN" and not sw.get("paper"):
        if sw["kind"] == kind:
            why_paper = f"you are already in the switch: {sw['name']} from {sw['at']}"
        else:                                                          # both point back the first way: the switch ends before the new BUY
            bid = float((quote([sw["key"]]).get(sw["key"]) or (None, None))[0] or sw.get("now") or sw["entry"])
            rs = _close(st, sw, hm, bid, "TURN", charge)
            pushes.append((f"SELL {sw['name']} @ ₹{bid:.2f} · turned back (quantum)", f"Bought ₹{sw['entry']:.2f} at {sw['at']} → ₹{bid:.2f}: {_rs(rs)} a lot after charges.\n"
                           "Alert only: you place the order.", 5, "atom_symbol"))
    st["fired"].update(buy=why_paper is None, why_paper=why_paper)
    call = {"day": day, "at": hm, "name": f"{k} {kind}", "key": o["key"], "strike": k, "kind": kind, "expiry": expiry, "side": "CALL" if s > 0 else "PUT", "entry": round(ask, 2),
            "stop": round(ask * (1 - STOP), 2), "target": round(ask * (1 + TARGET), 2), "until": st["fired"]["until"], "lot": lot, "status": "OPEN", "paper": why_paper is not None,
            "why_paper": why_paper, "spot": r["spot"], "score": r["score"], "price": r["price"], "options": r["options"], "source": "2-hour call"}
    st["calls"].append(call)
    st["active"] = call
    d = (model.get("all") or {})
    likely = f"NIFTY {r['spot']:,.0f} likely {way} for the next 2 hours: price {r['price']:+.2f}, option money {r['options']:+.2f}, together {r['score']:+.2f} (0.50 needed)"
    if why_paper:
        pushes.append((f"NIFTY likely {way} for 2 hours · no BUY (quantum)", f"{likely}.\nNo BUY: {why_paper}. Followed on paper.\n"
                       f"If you hold {'puts' if s > 0 else 'calls'}, this is against them" + (f": right {d['hit_pct']:.0f} times in 100." if d.get("hit_pct") else "."), 4, "compass"))
        return st, pushes
    pushes.append((f"BUY {call['side']} · NIFTY {k} {kind} @ ₹{ask:.2f} (quantum)", "\n".join([
        f"Target ₹{call['target']:.2f} · Stop ₹{call['stop']:.2f} · Exit by {call['until']}",
        f"Once it is up 15% (₹{ask * (1 + LOCK_AT):.2f}) a MOVE STOP alert locks half the gain.",
        likely + f". Your rule: {way} ✓",
        f"1 lot ₹{ask * lot:,.0f}, at most about {_rs(-(ask * STOP * lot + 60))} at the stop.",
        record_line(model) + ".",
        "Alert only: you place the order."]), 5, "atom_symbol"))
    return st, pushes


def again_line(model: dict) -> str:
    g = model.get("again") or {}
    w = g.get("after_a_win") or {}
    return (f"second trades after a BUY call: {g['n']} in the tests, {g['win_pct']:.0f}% won, {_rs(g['avg_rs'])} a lot" + (f"; {_rs(w['avg_rs'])} when the first one won" if w.get("n") else "")) if g.get("n") else "second trades have no record yet"


def _again(st: dict, r: dict, s: int, k: int, kind: str, ask: float, key: str, expiry: str, rule_side: int, lot: int, model: dict, day: str, hm: str) -> list:
    """The day's second (third ...) trade: on the desk with its whole plan, on paper. One phone message, marked PAPER, only on a day whose
    first call was a BUY and while your rule is not against it."""
    n, until = len(st["calls"]) + 1, _hm(min(_m(hm) + HOLD, _m(OUT_HM)))
    after_buy = bool(st["fired"].get("buy")) and rule_side != -s
    call = {"day": day, "at": hm, "name": f"{k} {kind}", "key": key, "strike": k, "kind": kind, "expiry": expiry, "side": "CALL" if s > 0 else "PUT", "entry": round(ask, 2),
            "stop": round(ask * (1 - STOP), 2), "target": round(ask * (1 + TARGET), 2), "until": until, "lot": lot, "status": "OPEN", "paper": True, "again": n,
            "why_paper": again_line(model) if after_buy else "the first call of the day was not a BUY" if not st["fired"].get("buy") else "your rule fires the other way",
            "spot": r["spot"], "score": r["score"], "price": r["price"], "options": r["options"], "source": "2-hour call"}
    st["calls"].append(call)
    st["active"] = call
    if not after_buy:
        return []
    return [(f"PAPER · trade {n} today: {call['side']} NIFTY {call['name']} @ ₹{ask:.2f} (quantum)",
             f"NIFTY {r['spot']:,.0f} still points {'UP' if s > 0 else 'DOWN'} ({r['score']:+.2f}).\nTarget ₹{call['target']:.2f} · Stop ₹{call['stop']:.2f} · Exit by {until}\n"
             f"On paper: {again_line(model)}.", 3, "memo")]


def summary(st: dict) -> dict:
    """The live record: the BUY calls, the first calls that were paper only, and the later trades of a day, apart."""
    out = {}
    for k in ("buy", "paper", "again", "switch"):
        x = [t["rs"] for t in st.get("record") or [] if (("switch" if not t.get("paper") else "switch_paper") if t.get("switch") else "again" if t.get("again") else "paper" if t.get("paper") else "buy") == k and t.get("rs") is not None]
        out[k] = {"n": len(x), "won": sum(v > 0 for v in x), "total_rs": round(sum(x), 1), "avg_rs": round(sum(x) / len(x), 1) if x else None}
    return out


def view(st: dict, now: datetime, model: dict | None = None) -> dict:
    """What the switch desk needs: the side of today's BUY while its two hours run (the 2-hour call, or the switch when your rule turned
    round), which options are on the wrong side and why, and this minute's reading."""
    hm, f, r, M = now.strftime("%H:%M"), st.get("fired") or {}, st.get("now") or {}, model or {}
    today = st.get("day") == now.strftime("%Y-%m-%d")
    w = (st.get("switch") or {}) if today else {}
    sw = w.get("call") or {}
    flip = bool(w.get("buy") and sw.get("status") == "OPEN" and hm <= w["until"])
    a = sw if flip else st.get("active") or {}
    src = w if flip else f
    live = bool(today and src and a and not a.get("again") and hm <= src["until"])
    # an option against the call, the switch or the early reading stays a SELL for its two hours, also after ours is sold; the latest one counts
    word, cost = {1: "up", -1: "down"}, lambda x: abs(round((x or {}).get("avg_rs") or 0))                                                       # noqa: E731
    e = (st.get("early") or {}) if today else {}
    bets = [(x["at"], n, x) for n, x in enumerate((e, f if today else {}, w)) if x and x["at"] <= hm <= x["until"]]
    against, head, note = {}, None, None
    if bets:
        _, n, against = max(bets, key=lambda b: b[:2])
        s = against["side"]
        S = M.get("switch") or {}
        head = ("against the market now", "against the 2-hour call", "your rule turned round")[n]
        note = (f"it bets against the market: the reading is {against.get('score', 0):+.2f} since {against['at']}, and an option bought or kept against one like it lost ₹{cost(S.get('early_against')) or 452:,} a lot on average in the next two hours",
                f"it bets against the 2-hour call ({word[s]} since {against['at']}, to {against['until']}): an option on the wrong side of it lost ₹{cost(M.get('against')) or 416:,} a lot on average in the next two hours",
                f"your rule turned to {'calls' if s > 0 else 'puts'} at {against['at']}: the old side, kept after a turn like this, lost ₹{cost(S.get('old_side')) or 1030:,} a lot on average")[n]
    return {"side": src.get("side") if live else 0, "against": -against["side"] if against else 0, "against_until": against.get("until") if against else None,
            "against_head": head, "against_note": note, "against_told": list(w.get("sell") or []), "buy": bool(live and src.get("buy")), "flip": flip,
            "at": src.get("at") if today else None, "until": src.get("until") if live else None,
            "late": _hm(_m(src["at"]) + 10) if live else None, "why_paper": src.get("why_paper") if live else None, "score": r.get("score") if today else None,
            "read_at": r.get("hm") if today else None, "fired": bool(today and f),
            "entry": {k: a.get(k) for k in ("strike", "kind", "expiry", "entry", "stop", "target", "until", "key")} if live and src.get("buy") else None,
            "window": WINDOW}


def public(st: dict, model: dict) -> dict:
    calls = st.get("calls") or []
    w = st.get("switch") or {}
    calls = calls + [w["call"]] if w.get("call") else calls
    return {"switch": w or None, "rule_first": st.get("rule_first"), "early": st.get("early"), "day": st.get("day"), "active": st.get("active"), "calls": calls, "today_rs": round(sum(c["rs"] for c in calls if c.get("status") == "CLOSED"), 2),
            "record_line": record_line(model), "reading": st.get("now"), "reads": st.get("reads") or [], "fired": st.get("fired"), "need": FIRE, "window": WINDOW, "days_left": st.get("days_left"), "min_days": MIN_DAYS,
            "live": summary(st), "last": (st.get("record") or [])[-10:][::-1], "model": {k: model.get(k) for k in ("buy", "all", "sealed", "against", "again", "switch")}}
