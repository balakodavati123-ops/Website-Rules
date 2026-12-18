"""Your own phone alerts, set from the dashboard (NIFTY Today -> Price alerts): NIFTY price levels, option premium levels, and new day
highs and lows of NIFTY and of options. Alerts only: nothing here places an order.

Commands arrive like every other CEO instruction (a GitHub issue titled "CEO ALERT ..." sent from the dashboard, or docs/ceo/commands.json):
  ALERT NIFTY ABOVE 26200 [REPEAT] [note]    NIFTY trades at or above 26,200
  ALERT NIFTY BELOW 25800 [REPEAT] [note]    at or below
  ALERT NIFTY CROSS 26000 [REPEAT] [note]    through the level either way
  ALERT 26000 CE ABOVE 150 [2026-12-15]      an option's premium (the nearest weekly expiry unless a date is given); BELOW and CROSS too
  ALERT WATCH 26000 PE [2026-12-15]          new day highs and lows of that option
  ALERT CANCEL L3 | ALERT CANCEL W2 | ALERT CANCEL ALL
  ALERT DAYHL NIFTY|OPTIONS|ATM ON|OFF       day high / low alerts for NIFTY; for your options (held in INDmoney, or watched); for the
                                             opening at-the-money call and put (off unless you turn it on)
  ALERT LIST

Levels: a one-time alert fires once and is done. REPEAT fires again each time the price comes back through the level, once it has moved
away by a buffer (0.1% for NIFTY, 5% for an option) and at least 10 minutes after the last one. An ABOVE level set while the price is
already above it arms once the price is back below (the reply says so); the same for BELOW. A level set while the market is shut fires on
the first price of the next session if the open is already through it (a gap). Option levels end with the option's expiry.

Day highs and lows: the exchange's day high and low (Upstox quote) for each instrument. Nothing before 09:30, while the opening range
forms. The first alert on a side comes when the day high breaks the highest point seen by 09:30 (NIFTY by 5 points, an option by 1%);
after that only when the high has gone a step further (NIFTY 0.1%, an option 8%) and at least 10 minutes after the last alert on that
side; at most 5 a side a day per instrument; none after 15:25. After a restart the desk starts from the current high and low, so no stale
alert fires.
"""
from __future__ import annotations

import re
from datetime import datetime

NIFTY = "NIFTY"
GAP_MIN = 10
CAP = 5
START, STOP = "09:30", "15:25"
OPS = {"ABOVE": "above", ">": "above", ">=": "above", "BELOW": "below", "<": "below", "<=": "below", "CROSS": "cross", "CROSSES": "cross"}
SRC_TXT = {"position": "your INDmoney position", "watch": "on your watch list", "atm": "opening at-the-money option"}


def new_state() -> dict:
    return {"day": None, "settings": {"nifty": True, "options": True, "atm": False}, "levels": [], "watch": [], "track": {}, "log": [],
            "next": 1, "last": {}, "atm": None, "sent_today": 0}


def _f(x: float | None, dp: int | None = None) -> str:
    if x is None:
        return "?"
    x = float(x)
    if dp is None:
        dp = 0 if abs(x) >= 1000 else 2
    s = f"{x:,.{dp}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def _mins(hm: str) -> int:
    return int(hm[:2]) * 60 + int(hm[3:5])


def _dd(d: str | None) -> str:
    try:
        return datetime.strptime(d, "%Y-%m-%d").strftime("%d %b")
    except (TypeError, ValueError):
        return ""


def opt_name(strike: float, kind: str, expiry: str | None) -> str:
    return f"NIFTY {int(float(strike))} {kind}" + (f" {_dd(expiry)}" if expiry else "")


def quote(q: dict) -> dict:
    """An Upstox quote as {last, prev, high, low}."""
    last, net, oh = q.get("last_price"), q.get("net_change"), q.get("ohlc") or {}
    if not last:
        return {}
    return {"last": float(last), "prev": float(last) - float(net) if net is not None else None,
            "high": float(oh["high"]) if oh.get("high") else None, "low": float(oh["low"]) if oh.get("low") else None}


# ---------------------------------------------------------------- commands

def parse(arg: str) -> dict:
    """The words after "CEO ALERT", as a command dict; {"err": ...} when they do not make sense."""
    w = str(arg or "").replace(",", "").split()
    m = re.fullmatch(r"(\d{4,6})(CE|PE)", w[0].upper()) if w else None
    if m:                                                   # 26000CE -> 26000 CE
        w = [m.group(1), m.group(2)] + w[1:]
    u = [x.upper() for x in w]
    if not u:
        return {"err": "empty"}
    if u[0] in ("LIST", "SHOW"):
        return {"do": "list"}
    if u[0] in ("CANCEL", "DELETE", "REMOVE", "UNWATCH", "OFF"):
        return {"do": "cancel", "id": u[1] if len(u) > 1 else ""}
    if u[0] == "DAYHL":
        if len(u) >= 3 and u[1] in ("NIFTY", "OPTIONS", "ATM") and u[2] in ("ON", "OFF"):
            return {"do": "dayhl", "what": u[1].lower(), "on": u[2] == "ON"}
        return {"err": "dayhl"}
    if u[0] == "WATCH":
        o = _opt(u[1:])
        return {"do": "watch", **o} if o else {"err": "option"}
    if u[0] == "NIFTY":
        if len(u) < 3 or u[1] not in OPS:
            return {"err": "level"}
        lv = _num(u[2])
        if lv is None:
            return {"err": "level"}
        rest = w[3:]
        return {"do": "level", "what": NIFTY, "op": OPS[u[1]], "level": lv, **_tail(rest)}
    o = _opt(u[:2])
    if o and len(u) >= 4 and u[2] in OPS and _num(u[3]) is not None:
        t = _tail(w[4:])
        return {"do": "level", "what": "OPTION", "op": OPS[u[2]], "level": _num(u[3]), "strike": o["strike"], "kind": o["kind"],
                "expiry": t.pop("expiry", None), **t}
    return {"err": "unknown"}


def _num(s: str) -> float | None:
    try:
        v = float(s)
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def _opt(u: list[str]) -> dict | None:
    """26000 CE [2026-12-15], or 26000CE."""
    if not u:
        return None
    m = re.fullmatch(r"(\d{4,6})(CE|PE)", u[0])
    if m:
        u = [m.group(1), m.group(2)] + u[1:]
    if len(u) < 2 or u[1] not in ("CE", "PE") or _num(u[0]) is None:
        return None
    ex = next((x for x in u[2:] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), None)
    return {"strike": float(u[0]), "kind": u[1], "expiry": ex}


def _tail(rest: list[str]) -> dict:
    rep = any(x.upper() == "REPEAT" for x in rest)
    ex = next((x for x in rest if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), None)
    note = " ".join(x for x in rest if x.upper() != "REPEAT" and x != ex)[:60]
    out = {"repeat": rep, "note": note}
    if ex:
        out["expiry"] = ex
    return out


HELP = ("Alert not understood. Examples: ALERT NIFTY ABOVE 26200 · ALERT NIFTY BELOW 25800 REPEAT · ALERT NIFTY CROSS 26000 · "
        "ALERT 26000 CE ABOVE 150 · ALERT WATCH 26000 PE · ALERT CANCEL L3 · ALERT DAYHL NIFTY OFF · ALERT LIST")


def apply(st: dict, cmd: dict, now: datetime, nifty_last: float | None = None, resolve=None) -> str:
    """Apply one command to the alert book and answer in plain words. resolve(strike, kind, expiry) -> {key, expiry, ltp} or None."""
    if nifty_last:
        st["last"][NIFTY] = float(nifty_last)
    do = cmd.get("do")
    if not do:
        return HELP
    if do == "list":
        return list_text(st)
    if do == "dayhl":
        st["settings"][cmd["what"]] = cmd["on"]
        what = {"nifty": "NIFTY's new day highs and lows", "options": "new day highs and lows of your options (INDmoney positions and watch list)",
                "atm": "new day highs and lows of the opening at-the-money call and put"}[cmd["what"]]
        return f"{'On' if cmd['on'] else 'Off'}: alerts for {what}."
    if do == "cancel":
        i = cmd.get("id", "")
        if i == "ALL":
            n = sum(1 for a in st["levels"] if a["status"] == "active") + len(st["watch"])
            for a in st["levels"]:
                if a["status"] == "active":
                    a["status"] = "cancelled"
            st["watch"] = []
            return f"Cancelled all {n} of your alerts. Day high / low alerts follow their switches (ALERT DAYHL ...)."
        a = next((a for a in st["levels"] if a["id"] == i and a["status"] == "active"), None)
        if a:
            a["status"] = "cancelled"
            return f"Cancelled {i}: {_level_txt(a)}."
        w_ = next((x for x in st["watch"] if x["id"] == i), None)
        if w_:
            st["watch"] = [x for x in st["watch"] if x["id"] != i]
            return f"Stopped watching {w_['name']} ({i})."
        return f"No active alert called {i or '?'}. " + list_text(st)
    if do == "watch":
        r = resolve(cmd["strike"], cmd["kind"], cmd.get("expiry")) if resolve else None
        if not r:
            return f"Could not find NIFTY {int(cmd['strike'])} {cmd['kind']}" + (f" for {cmd['expiry']}" if cmd.get("expiry") else " in the nearest weekly expiry") + "."
        if any(x["key"] == r["key"] for x in st["watch"]):
            return f"Already watching {opt_name(cmd['strike'], cmd['kind'], r['expiry'])}."
        wid = f"W{st['next']}"
        st["next"] += 1
        st["watch"].append({"id": wid, "key": r["key"], "strike": cmd["strike"], "kind": cmd["kind"], "expiry": r["expiry"],
                            "name": opt_name(cmd["strike"], cmd["kind"], r["expiry"]), "created": now.strftime("%Y-%m-%d %H:%M")})
        off = "" if st["settings"].get("options", True) else " Option day high / low alerts are switched off: turn them on with ALERT DAYHL OPTIONS ON."
        return f"Watching {opt_name(cmd['strike'], cmd['kind'], r['expiry'])} ({wid}): you get its new day highs and lows from 09:30.{off}"
    if do == "level":
        lid = f"L{st['next']}"
        a = {"id": lid, "what": cmd["what"], "op": cmd["op"], "level": float(cmd["level"]), "repeat": bool(cmd.get("repeat")), "note": cmd.get("note") or "",
             "created": now.strftime("%Y-%m-%d %H:%M"), "status": "active", "fired_n": 0, "fired_at": None, "fired_px": None}
        if cmd["what"] == NIFTY:
            px = st["last"].get(NIFTY)
            if px and not (0.7 * px <= a["level"] <= 1.3 * px):
                return f"{_f(a['level'])} is far from NIFTY ({_f(px)}). Check the number and send it again."
            a["key"], a["name"], a["buf"] = NIFTY, "NIFTY", round(a["level"] * 0.001, 2)
        else:
            r = resolve(cmd["strike"], cmd["kind"], cmd.get("expiry")) if resolve else None
            if not r:
                return f"Could not find NIFTY {int(cmd['strike'])} {cmd['kind']}" + (f" for {cmd['expiry']}" if cmd.get("expiry") else " in the nearest weekly expiry") + "."
            a.update(key=r["key"], strike=cmd["strike"], kind=cmd["kind"], expiry=r["expiry"], name=opt_name(cmd["strike"], cmd["kind"], r["expiry"]),
                     buf=round(a["level"] * 0.05, 2))
            px = r.get("ltp") or st["last"].get(r["key"])
        st["next"] += 1
        msg = ""
        if a["op"] == "cross":
            a["side"] = (1 if px > a["level"] else -1 if px < a["level"] else None) if px else None
        elif px:
            through = px >= a["level"] if a["op"] == "above" else px <= a["level"]
            a["armed"] = not through
            if through:
                msg = (f" {a['name']} is already {a['op']} it ({_f(px)}), so the alert arms once it is back "
                       f"{'below' if a['op'] == 'above' else 'above'} {_f(a['level'])}.")
        else:
            a["armed"] = None                    # no price yet: a first price already through the level fires (a gap)
        st["levels"].append(a)
        now_px = f" Now {_f(px)}." if px else ""
        return f"Set {lid}: {_level_txt(a)}.{now_px}{msg} You get a phone alert within about 20 seconds of it happening."
    return HELP


def _level_txt(a: dict) -> str:
    way = {"above": "at or above", "below": "at or below", "cross": "crosses"}[a["op"]]
    return f"{a.get('name', 'NIFTY')} {way} {_f(a['level'])}, {'every time' if a.get('repeat') else 'once'}" + (f" ({a['note']})" if a.get("note") else "")


def list_text(st: dict) -> str:
    lv = [a for a in st["levels"] if a["status"] == "active"]
    s = st["settings"]
    parts = [f"{a['id']}: {_level_txt(a)}" for a in lv] + [f"{w['id']}: watching {w['name']} day high / low" for w in st["watch"]]
    sw = f"Day high / low alerts: NIFTY {'on' if s.get('nifty') else 'off'}, your options {'on' if s.get('options') else 'off'}, opening ATM {'on' if s.get('atm') else 'off'}."
    return ("Your alerts: " + "; ".join(parts) + ". " if parts else "No price alerts set. ") + sw


# ---------------------------------------------------------------- each price tick

def new_day(st: dict, day: str) -> None:
    st["day"] = day
    st["track"], st["log"], st["atm"], st["sent_today"] = {}, [], None, 0
    st["levels"] = [a for a in st["levels"] if a["status"] == "active" and not (a.get("expiry") and a["expiry"] < day)]
    st["watch"] = [w for w in st["watch"] if not (w.get("expiry") and w["expiry"] < day)]


def atm_pick(st: dict, spot: float, resolve) -> dict | None:
    """Once a day (from 09:20): the at-the-money call and put of the nearest weekly expiry, fixed for the day."""
    if st.get("atm") or not spot or not resolve:
        return st.get("atm")
    k = round(spot / 50) * 50
    ce, pe = resolve(k, "CE", None), resolve(k, "PE", None)
    if ce and pe:
        st["atm"] = {"strike": k, "expiry": ce["expiry"], "ce": ce["key"], "pe": pe["key"]}
    return st.get("atm")


def step(st: dict, now: datetime, quotes: dict, names: dict) -> list[tuple]:
    """One look at the prices. quotes: {key: {last, prev, high, low}} with "NIFTY" for the index; names: {option key: {name, src, expiry}}
    for the options whose day highs and lows count (src: position / watch / atm). Returns phone alerts as (title, body, priority, tags)."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if st.get("day") != day:
        new_day(st, day)
    out: list[tuple] = []
    n = quotes.get(NIFTY) or {}
    for k, q in quotes.items():
        if q.get("last"):
            st["last"][k] = q["last"]
    for a in st["levels"]:
        q = quotes.get(a.get("key")) or {}
        if a["status"] == "active" and q.get("last"):
            p = _level_step(a, q["last"], now)
            if p:
                out.append(_level_push(a, q, n))
    s = st["settings"]
    if s.get("nifty", True) and n.get("last"):
        out += _hl(st, NIFTY, n, now, {"name": "NIFTY", "src": "index"}, n)
    for k, meta in names.items():
        on = s.get("atm", False) if meta.get("src") == "atm" else s.get("options", True)
        if on and (quotes.get(k) or {}).get("last"):
            out += _hl(st, k, quotes[k], now, meta, n)
    for t_, b_, *_ in out:
        st["log"].insert(0, {"at": hm, "title": t_, "body": b_})
    st["log"] = st["log"][:40]
    st["sent_today"] = st.get("sent_today", 0) + len(out)
    st["at"] = now.strftime("%Y-%m-%d %H:%M:%S")
    return out


def _level_step(a: dict, px: float, now: datetime) -> bool:
    lv, buf, t = a["level"], a.get("buf") or 0.0, _mins(now.strftime("%H:%M"))
    if a.get("fired_t") is not None and a.get("fired_day") == now.strftime("%Y-%m-%d") and t - a["fired_t"] < GAP_MIN:
        return False
    if a["op"] == "cross":
        side = 1 if px > lv else -1 if px < lv else 0
        if a.get("side") is None:
            a["side"] = side or None
            return False
        if a.get("armed") is False:                         # after a repeat fire: move a buffer away before the next crossing counts
            if abs(px - lv) >= buf:
                a["armed"], a["side"] = True, side
            return False
        if side != a["side"]:
            a["dir"] = "up" if a["side"] < 0 else "down"
            _fired(a, px, now)
            if a["repeat"]:
                a["armed"], a["side"] = False, side or -a["side"]
            return True
        return False
    hit = px >= lv if a["op"] == "above" else px <= lv
    if a.get("armed") is None:                              # set with no price known: a price already through the level is a gap
        a["armed"] = True
    if not a["armed"]:
        back = px < lv - (buf if a["fired_n"] else 0) if a["op"] == "above" else px > lv + (buf if a["fired_n"] else 0)
        if back:
            a["armed"] = True
        return False
    if hit:
        _fired(a, px, now)
        if a["repeat"]:
            a["armed"] = False
        return True
    return False


def _fired(a: dict, px: float, now: datetime) -> None:
    a["fired_n"] += 1
    a["fired_at"], a["fired_px"] = now.strftime("%Y-%m-%d %H:%M"), px
    a["fired_t"], a["fired_day"] = _mins(now.strftime("%H:%M")), now.strftime("%Y-%m-%d")
    if not a["repeat"]:
        a["status"] = "fired"


def _chg(q: dict) -> str:
    return f", {(q['last'] / q['prev'] - 1) * 100:+.2f}% today" if q.get("prev") else ""


def _level_push(a: dict, q: dict, n: dict) -> tuple:
    px = q["last"]
    way = {"above": "above", "below": "below"}.get(a["op"]) or ("up through" if a.get("dir") == "up" else "down through")
    title = f"{a['name']} {_f(px)} - {way} your {_f(a['level'])} level"
    rng = f" Day range {_f(q['low'])} to {_f(q['high'])}." if q.get("high") and q.get("low") else ""
    nf = f" NIFTY {_f(n['last'])}." if a["key"] != NIFTY and n.get("last") else ""
    rep = " It will alert again if the price comes back through the level." if a["repeat"] else " One-time alert: done."
    body = f"Your alert {a['id']}{' (' + a['note'] + ')' if a.get('note') else ''}: {a['name']} {_f(px)}{_chg(q)}.{rng}{nf}{rep} Alerts only; nothing was ordered."
    return title, body, 5, "bell"


def _hl(st: dict, key: str, q: dict, now: datetime, meta: dict, n: dict) -> list[tuple]:
    hm, tm = now.strftime("%H:%M"), _mins(now.strftime("%H:%M"))
    last = q["last"]
    hi, lo = max(q.get("high") or last, last), min(q.get("low") or last, last)
    t = st["track"].get(key)
    if t is None:
        t = st["track"][key] = {"name": meta.get("name", key), "src": meta.get("src"), "hi": hi, "lo": lo, "hi_t": hm, "lo_t": hm,
                                "ah": None, "al": None, "ah_at": None, "al_at": None, "ah_t": None, "al_t": None, "nh": 0, "nl": 0}
    if hi > t["hi"]:
        t["hi"], t["hi_t"] = hi, hm
    if lo < t["lo"]:
        t["lo"], t["lo_t"] = lo, hm
    t["last"], t["prev"] = last, q.get("prev")
    if hm < START:
        return []
    if t["ah"] is None:                                     # the reference: everything up to 09:30 (or up to a restart)
        t["ah"], t["ah_at"], t["al"], t["al_at"] = t["hi"], t["hi_t"], t["lo"], t["lo_t"]
        return []
    if hm > STOP:
        return []
    out = []
    idx = key == NIFTY
    for side in ("h", "l"):
        ref, cnt, at_ = t["a" + side], t["n" + side], t["a" + side + "_t"]
        cur = t["hi"] if side == "h" else t["lo"]
        if cnt >= CAP or (at_ is not None and tm - at_ < GAP_MIN):
            continue
        if idx:
            need = 5.0 if cnt == 0 else ref * 0.001
        else:
            need = max(0.5, ref * 0.01) if cnt == 0 else max(1.0, ref * 0.08)
        moved = cur - ref if side == "h" else ref - cur
        if moved < need:
            continue
        out.append(_hl_push(t, side, ref, t["a" + side + "_at"], cur, q, meta, n, idx))
        t["a" + side], t["a" + side + "_at"], t["a" + side + "_t"], t["n" + side] = cur, hm, tm, cnt + 1
    return out


def _hl_push(t: dict, side: str, ref: float, ref_at: str | None, cur: float, q: dict, meta: dict, n: dict, idx: bool) -> tuple:
    word = "high" if side == "h" else "low"
    title = f"{t['name']} new day {word} {_f(cur)}"
    unit = " pts" if idx else ""
    rng = f"Day range {_f(t['lo'])} to {_f(t['hi'])}" + (f" ({_f(t['hi'] - t['lo'], 0)}{unit})" if idx else "") + "."
    prev = f"Previous {word} {_f(ref)}" + (f" at {ref_at}" if ref_at else "") + "."
    src = SRC_TXT.get(meta.get("src"), "")
    who = f" {src[:1].upper()}{src[1:]}." if src and not idx else ""
    nf = f" NIFTY {_f(n['last'])}{_chg(n)}." if not idx and n.get("last") else ""
    cnt = t["n" + side] + 1
    body = f"{t['name']} {_f(cur)}{_chg(q)}. {prev} {rng}{who}{nf} Day-{word} alert {cnt} of {CAP} today."
    if meta.get("desk"):                                              # your position: the desk's one instruction for it rides along
        title += f" | desk: {meta['desk']}"
        body += f"\nDesk for this position: {meta['desk']}" + (f" ({meta['desk_why']})" if meta.get("desk_why") else "") + "."
    up = side == "h"
    tag = "chart_with_upwards_trend" if up else "chart_with_downwards_trend"
    return title, body, 4 if idx or meta.get("src") == "position" else 3, tag
