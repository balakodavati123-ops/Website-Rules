"""The position coach: a clear BUY / SELL / HOLD for every NIFTY option you hold in INDmoney, sent to your phone the moment it changes.

A call and a put you hold on the same expiry (a straddle or strangle) are run as ONE trade, the way you ran it on 14 Dec 2026:
  1. Both legs held. The first leg to rise W% (the rule's number) is the winner. From then on its best price is tracked.
  2. SELL the winner when it falls T% from its best: that is "the put reached its maximum". The profit is now locked.
  3. The other leg: SELL it when it gets back to its buy price (the pair keeps all of the winner's profit), or SELL it if it falls to the
     price where the whole pair would be back to zero (the loss is capped by the winner's profit). Out by 15:15 at the latest.
  4. Before any winner: if the pair is down S% (when the rule has a pair stop), SELL both.
W, T, the other-leg rule and S come from quant/run_leg_manager.py (real NIFTY option prices, Oct 2024 - Dec 2026, picked on the first
half and checked on the second; docs/models/leg_rule.json). A single option keeps the tested exit plan (backend/exit_plan.py).

Every alert carries the God's-eye view: the agent floor (the ten heaviest stocks, their order books, volume, news, your breadth-and-flow
rule), the quantum desk's range for NIFTY and its odds that the leg reaches its next price before its stop price, and the move the
options price in. The view explains; the rule decides. Nothing here places an order."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

DEFAULT = {"win": 0.5, "trail": 0.2, "loser": "cost", "stop": None}
GAP_MIN, CAP_DAY, REMIND_MIN, REMIND_N = 3, 12, 5, 3          # minutes between alerts on one leg, alerts a day per leg, SELL reminders
OUT_HM = "15:15"
PAIRS = False           # a call and a put you hold together: each follows its own exit. Run as a pair they made about ₹100 a trade less at every gap between
                        # the two buys, with larger worst days (quant/run_pair_gap.py, 28 Dec 2026), and a stop already hit was turned back into a HOLD
NEAR = 0.05                                                   # "get ready" when within 5% of a sell price


def load_rule(path: Path | str) -> dict:
    """The tested parameters for a pair held before expiry day (docs/models/leg_rule.json), else the defaults."""
    try:
        r = json.loads(Path(path).read_text())
        p, x = (r.get("live") or {}), (r.get("expiry_day") or {})
        out = {**DEFAULT, **{k: p[k] for k in DEFAULT if k in p}, "record": r.get("record"), "text": r.get("text")}
        if x:                                                         # the rule tested on expiry-day pairs, used when the pair expires today
            out["expiry_day"] = {**DEFAULT, **{k: x[k] for k in DEFAULT if k in x}}
        return out
    except (OSError, ValueError):
        return dict(DEFAULT)


def _key(r: dict) -> str:
    return f"NIFTY|{r.get('expiry')}|{int(float(r.get('strike') or 0))}|{r.get('kind')}"


def _f(x, d=0.0) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def _done(broker: dict, sid, side: str) -> list:
    """Today's filled orders of one contract on one side: [(time, quantity)], oldest first."""
    return sorted((str(o.get("time") or ""), _f(o.get("filled"))) for o in broker.get("orders") or [] if str(o.get("security_id")) == str(sid) and o.get("side") == side and _f(o.get("filled")) > 0)


def legs_from(broker: dict) -> tuple[list[dict], list[dict]]:
    """(open long NIFTY options, today's closed NIFTY option rows) from broker.json. today: True when today's buys cover all you hold of it,
    False when some of it is from an earlier day, None when the order list is not in: your orders decide it, not what a desk remembers
    (on 24 Dec 2026 a call sold after 15:31 and bought again next morning was taken for a carried one)."""
    rows = broker.get("positions") or broker.get("open") or []
    op, shut = [], []
    for r in rows:
        if r.get("symbol") != "NIFTY" or r.get("kind") not in ("CE", "PE") or not r.get("expiry") or not r.get("strike"):
            continue
        q = _f(r.get("qty"))
        leg = {"key": _key(r), "sid": r.get("security_id"), "kind": r["kind"], "strike": _f(r["strike"]), "expiry": r["expiry"], "qty": q,
               "avg": _f(r.get("avg")), "ltp": r.get("ltp"), "realized": _f(r.get("realized")), "name": f"{int(_f(r['strike']))} {r['kind']}"}
        buys, sells = _done(broker, leg["sid"], "BUY"), _done(broker, leg["sid"], "SELL")
        leg.update(today=sum(x for _, x in buys) >= q if broker.get("orders_ok") else None, bought=buys[-1][0] if buys else None, sold=sells[-1][0] if sells else None,
                   sold_qty=[sells[-1][1], sum(x for t, x in sells if not buys or t >= buys[-1][0])] if sells else None)   # the last sale, and all sold since the last buy
        if q > 0:
            op.append(leg)
        elif q == 0 and leg["realized"]:
            shut.append(leg)
    return op, shut


def both_open(book: dict, today: str) -> dict:
    """{position key: the coach's leg} for every pair with both legs still in your account: the trade card repeats the coach on these."""
    if book.get("day") != today:
        return {}
    held = {}
    for l in book.get("legs") or []:
        if l.get("pair"):
            held.setdefault(l["pair"], []).append(l)
    return {l["key"]: l for legs in held.values() if len(legs) == 2 for l in legs}


def _secs(t: str) -> int:
    h, m, s = (t.split(":") + ["0", "0"])[:3]
    return int(h) * 3600 + int(m) * 60 + int(float(s))


def _new_trade(p: dict, legs: dict) -> list[str]:
    """The legs of a pair that are no longer the trade the pair was made of: sold and bought again, added to, or sold in part. On 28 Dec 2026
    a call bought at 157.50 was sold and bought again at 187; the coach still held the first trade's profit and best price against it."""
    was = p.get("bought") or {}
    return [k for k in (p["ce"], p["pe"]) if k in legs and (abs(legs[k]["avg"] - p["entry"][k]) > 0.05 or legs[k]["qty"] != p["qty"]
                                                            or (was.get(k) and legs[k].get("bought") and legs[k]["bought"] != was[k]))]


def match_pairs(book: dict, op: list[dict], shut: list[dict], today: str | None = None) -> list[dict]:
    """The pairs: ones already followed (kept while a leg is open), new ones from a call and a put on one expiry with the same quantity,
    and a leg whose partner was sold earlier today (rebuilt from the broker's day rows). A leg held from an earlier day (book["carried"])
    is never paired: the pair rule was tested on same-day pairs, so a carried leg follows its exit plan."""
    keys_open, gone = {l["key"]: l for l in op}, {l["key"]: l for l in shut}
    pairs = []
    for p in book.get("pairs") or []:
        if p.get("status") == "DONE" or not any(k in keys_open for k in (p["ce"], p["pe"])):
            continue
        new = _new_trade(p, keys_open)
        if any(k in gone and gone[k].get("sold_qty") and p["qty"] not in gone[k]["sold_qty"] for k in (p["ce"], p["pe"])):
            continue                                               # the leg you sold was another size: the two were never one pair
        for k in new:                                              # a new trade: its own buy price, best price and alerts
            (book.get("sent") or {}).pop(k, None)
        if not new:
            pairs.append(p)
    used = {k for p in pairs for k in (p["ce"], p["pe"])} | set(book.get("carried") or [])   # legs held from an earlier day: exit plan
    free = [l for l in op if l["key"] not in used]
    for ce in sorted((l for l in free if l["kind"] == "CE"), key=lambda l: l["strike"]):
        cands = [l for l in free if l["kind"] == "PE" and l["expiry"] == ce["expiry"] and l["qty"] == ce["qty"] and l["key"] not in used]
        if cands:
            pe = min(cands, key=lambda l: abs(l["strike"] - ce["strike"]))
            pairs.append(_new_pair(ce, pe, today))
            used |= {ce["key"], pe["key"]}
    for l in op:                                                   # one leg open, its partner sold today: run the second half of the plan
        if l["key"] in used:
            continue
        other = [s for s in shut if s["expiry"] == l["expiry"] and s["kind"] != l["kind"] and s["realized"] > 0 and (not s.get("sold_qty") or l["qty"] in s["sold_qty"])
                 and not (l.get("bought") and s.get("sold") and s["sold"] < l["bought"])]                      # sold before this one was bought: not its partner
        if other:
            s = min(other, key=lambda s: (abs(_secs(s["bought"]) - _secs(l["bought"])) if s.get("bought") and l.get("bought") else 0, -s["realized"]))
            ce, pe = (l, s) if l["kind"] == "CE" else (s, l)
            p = _new_pair(ce, pe, today)
            p["win"], p["qty"] = s["key"], l["qty"]
            p["sold"] = {s["key"]: {"rs": round(s["realized"], 2), "at": None, "by": "you"}}
            pairs.append(p)
            used |= {l["key"], s["key"]}
    return pairs


def _new_pair(ce: dict, pe: dict, today: str | None = None) -> dict:
    return {"id": f"{ce['key']}+{pe['key']}", "ce": ce["key"], "pe": pe["key"], "name": f"{ce['name']} + {pe['name']}", "expiry": ce["expiry"],
            "qty": ce["qty"], "entry": {ce["key"]: ce["avg"], pe["key"]: pe["avg"]}, "bought": {l["key"]: l.get("bought") for l in (ce, pe)}, "peak": {}, "win": None, "sold": {}, "status": "OPEN", "day": today}


# ----------------------------------------------------------------------------------------------------------------- the God's-eye view
def eye(order_books: dict | None, quantum: dict | None, chain: dict | None, spot: float | None, today: str) -> dict:
    """The market read every alert carries: who controls the heaviest stocks, their order books, your rule, the quantum range, the move
    the options price in. tilt: +1 leaning up, -1 down, 0 neither."""
    ob = order_books or {}
    F = ob.get("floor") or {} if ob.get("day") == today else {}
    R = ob.get("now") or {} if ob.get("day") == today else {}
    lines, votes = [], 0
    if R:
        side = R.get("side") or 0
        votes += side
        lines.append(f"Heaviest stocks: {'buyers' if side > 0 else 'sellers' if side < 0 else 'nobody'} in control" +
                     (f", order books {R['book']:+.2f}" if R.get("book") is not None else ""))
    st = (F.get("strategist") or {})
    if st.get("rule") and st["rule"] != "NONE":
        votes += 1 if "CALL" in st["rule"].upper() or st["rule"].upper() == "UP" else -1 if "PUT" in st["rule"].upper() or st["rule"].upper() == "DOWN" else 0
    if st.get("call"):
        lines.append(f"Your rule: {st['call']}")
    q = quantum or {}
    if q.get("ok") and q.get("day") == today:
        lines.append(f"Quantum: NIFTY {q['close'][0]:,.0f}-{q['close'][2]:,.0f} at the close (8 in 10), middle {q['close'][1]:,.0f}")
        if spot:
            votes += 1 if q["close"][1] > spot + 15 else -1 if q["close"][1] < spot - 15 else 0
    ep = (chain or {}).get("epm") or {}
    if ep.get("moves") and (chain or {}).get("day") == today:
        lines.append(f"Options price ±{ep['moves'].get('today', 0):.0f} pts for the rest of today")
    tilt = 1 if votes >= 2 else -1 if votes <= -2 else 0
    return {"tilt": tilt, "votes": votes, "lines": lines, "spot": spot}


def _with(kind: str, tilt: int) -> str:
    if not tilt:
        return "market: no side"
    good = (kind == "CE") == (tilt > 0)
    return "market: with this leg" if good else "market: against this leg"


# ----------------------------------------------------------------------------------------------------------------- the plan
def plan_pair(p: dict, px: dict, rule: dict, hm: str, open_keys: set | None = None, realized: dict | None = None) -> dict:
    """Actions for the legs of one pair still in your account. px: {key: sell price now (bid, else last)}. open_keys: the pair's legs you
    still hold (a leg missing from it was sold by you: its realized profit from the broker counts). Updates p (peaks, winner, sales)."""
    W, T, L, S = rule["win"], rule["trail"], rule["loser"], rule.get("stop")
    e, q = p["entry"], p["qty"]
    keys = (p["ce"], p["pe"])
    other = {p["ce"]: p["pe"], p["pe"]: p["ce"]}
    open_keys = set(keys) if open_keys is None else set(open_keys)
    for k in keys:
        if k not in open_keys and k not in p["sold"]:                # you sold it
            rz = (realized or {}).get(k, 0.0)
            p["sold"][k] = {"rs": round(rz, 2), "at": hm, "by": "you"}
            if p["win"] is None:
                p["win"] = k if rz >= 0 else other[k]
                p["peak"].setdefault(p["win"], px.get(p["win"], 0.0))
        elif k in open_keys and k in p["sold"] and p["sold"][k].get("by") == "you":
            p["sold"].pop(k)                                         # it is back in the account (a broker blip): follow it again
    for k in keys:
        if k in px and k not in p["sold"]:
            p["peak"][k] = max(p["peak"].get(k, 0.0), px[k])
    acts = {}
    out = hm >= OUT_HM
    for k in keys:                                                   # the plan said SELL and the leg is still held: keep saying it
        if k in p["sold"] and p["sold"][k].get("by") == "plan" and k in open_keys and k in px:
            acts[k] = {"action": "SELL", "urgent": True, "why": p["sold"][k]["why"] + " (still held)"}
    live = [k for k in keys if k not in p["sold"] and k in px]
    if p["win"] is None:
        if S and len(live) == 2 and sum(px[k] for k in keys) <= sum(e[k] for k in keys) * (1 - S):
            for k in keys:
                _sell(p, k, px, e, q, hm, f"the pair is down {S * 100:.0f}% with no winner: the rule sells both", acts)
            return acts
        up = {k: px[k] / e[k] - 1 for k in live if e.get(k)}
        if len(up) == 2 and max(up.values()) >= W:
            p["win"] = max(up, key=up.get)
            p["peak"][p["win"]] = px[p["win"]]
            p["armed_at"] = hm
    if p["win"] is None:
        for k in live:
            tgt = e[k] * (1 + W)
            if out:
                _sell(p, k, px, e, q, hm, "15:15: the pair is out today", acts)
            else:
                acts[k] = {"action": "HOLD", "urgent": False, "level_up": round(tgt, 2),
                           "why": f"no winner yet: this leg becomes the winner at ₹{tgt:.2f} (+{W * 100:.0f}%)"}
        return acts
    w, lo = p["win"], other[p["win"]]
    if w in live:
        trail = p["peak"][w] * (1 - T)
        if px[w] <= trail or out:
            _sell(p, w, px, e, q, hm, ("15:15: out" if out else f"down {T * 100:.0f}% from its best ₹{p['peak'][w]:.2f}: the top is in") +
                  f" · locks {'+' if px[w] >= e[w] else '-'}₹{abs(px[w] - e[w]) * q:,.0f}", acts)
        else:
            near = px[w] <= trail * (1 + NEAR)
            acts[w] = {"action": "HOLD", "urgent": False, "near": near, "level_down": round(trail, 2), "level_up": round(p["peak"][w] * 1.1, 2),
                       "why": f"the winner (best ₹{p['peak'][w]:.2f}): let it run, SELL if it falls to ₹{trail:.2f}" + (" · close to it now" if near else "")}
    if lo not in live:
        return acts
    if w not in p["sold"]:
        acts[lo] = {"action": "HOLD", "urgent": False, "why": "the other leg: hold until the winner is sold, then sell this at its cost or at the pair's zero"}
        return acts
    locked = p["sold"][w]["rs"] / q                                 # per unit, what the winner made
    floor = e[lo] - max(locked, 0.0) * (0.5 if L == "half" else 1.0)
    target = e[lo]
    p["floor"], p["target"] = round(floor, 2), round(target, 2)
    if L == "both" or out:
        _sell(p, lo, px, e, q, hm, "15:15: out" if out else "the rule sells the other leg with the winner", acts)
    elif L in ("cost", "half") and px[lo] >= target:
        _sell(p, lo, px, e, q, hm, f"back to its buy price ₹{target:.2f}: the pair keeps all of the winner's profit", acts)
    elif L in ("cost", "half", "zero") and px[lo] <= floor:
        _sell(p, lo, px, e, q, hm, f"down to ₹{floor:.2f}, where the pair " + ("keeps half the winner's profit" if L == "half" else "is back to zero") +
              ": cap the loss", acts)
    else:
        near = (L != "hold" and px[lo] <= floor * (1 + NEAR)) or (L in ("cost", "half") and px[lo] >= target * (1 - NEAR))
        acts[lo] = {"action": "HOLD", "urgent": False, "near": near, "level_up": round(target, 2), "level_down": round(floor, 2) if L != "hold" else None,
                    "why": (f"SELL at ₹{target:.2f} (back to cost)" if L in ("cost", "half") else
                            f"HOLD to 15:15 (tested better than selling at cost ₹{target:.2f})" if L == "hold" else "hold") +
                           (f" or at ₹{floor:.2f} (pair at zero)" if L in ("cost", "zero") else f" or at ₹{floor:.2f} (pair keeps half)" if L == "half" else "") + ("" if L == "hold" else ", out by 15:15")}
    return acts


def _sell(p: dict, k: str, px: dict, e: dict, q: float, hm: str, why: str, acts: dict) -> None:
    p["sold"][k] = {"rs": round((px[k] - e[k]) * q, 2), "at": hm, "by": "plan", "px": px[k], "why": why}
    acts[k] = {"action": "SELL", "urgent": True, "why": why}


def _odds(qheld: dict | None) -> str:
    o = (qheld or {}).get("odds") or {}
    if not o:
        return ""
    return f"Quantum odds: up to ₹{o['up_px']:.2f} first {o['up'] * 100:.0f}%, down to ₹{o['down_px']:.2f} first {o['down'] * 100:.0f}%"


def message(leg: dict, act: dict, eye_: dict, qheld: dict | None, pair: dict | None) -> tuple[str, str, int, str]:
    """(title, body, priority, tags) for the phone: the instruction first, then why, then the view."""
    a = act["action"]
    px = leg.get("px")
    pnl = (px - leg["avg"]) * leg["qty"] if px is not None and leg.get("avg") else None
    title = f"{a} NIFTY {leg['name']}" + (f" @ ~{px:.2f}" if px is not None else "") + (" NOW" if act.get("urgent") else "")
    lines = [act["why"].strip()]                                     # short: the reason, the money, the market in one line each
    if pnl is not None:
        lines.append(f"Bought ₹{leg['avg']:.2f} → ₹{px:.2f}: {'+' if pnl >= 0 else '-'}₹{abs(pnl):,.0f}" +
                     (" · pair sold: " + ", ".join(f"{k.split('|')[2]} {k.split('|')[3]} {'+' if v['rs'] >= 0 else '-'}₹{abs(v['rs']):,.0f}"
                                                  for k, v in pair["sold"].items()) if pair and pair.get("sold") else ""))
    od = _odds(qheld)
    lines.append(_with(leg["kind"], eye_.get("tilt", 0)) + (f" · {(eye_.get('lines') or [''])[0]}" if eye_.get("lines") else "") + (f" · {od}" if od else ""))
    lines.append("Alert only: you place the order.")
    pr = 5 if a == "SELL" and act.get("urgent") else 4 if act.get("near") or a == "BUY" else 3
    tags = "rotating_light" if a == "SELL" else "eyes" if act.get("near") else "white_check_mark"
    return title, "\n".join(lines), pr, tags


def _mins(a: str, b: str) -> int:
    return (int(b[:2]) * 60 + int(b[3:5])) - (int(a[:2]) * 60 + int(a[3:5]))


def step(now: datetime, broker: dict, quotes: dict, book: dict, rule: dict, eye_: dict, quantum: dict | None = None,
         singles_advice: dict | None = None, against: dict | None = None) -> tuple[dict, list]:
    """One pass. quotes: {position key: (bid, ask, last)}. singles_advice: {position key: exit_plan advice} for options not in a pair.
    against: {position key: why} the one trade says SELL for a leg that bets against your rule or the 2-hour call: a leg held alone says the
    same here, with no second alert. A straddle with both legs open is left to its own rule.
    Returns (book, pushes). Pushes only when a leg's instruction changes, when a sell price is near, and SELL reminders."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if book.get("day") != today:                                     # a new day: the legs you held at yesterday's last read are carried
        book = {"day": today, "pairs": book.get("pairs") or [], "sent": {}, "carried": sorted({l["key"] for l in book.get("legs") or []}), "ended": []}
    stale = [p for p in book.get("pairs") or [] if p.get("day") != today]   # a pair is a same-day trade (tested out by 15:15): it ends with its day
    if stale:
        live_ = [p for p in stale if p.get("status") != "DONE"]
        book["carried"] = sorted(set(book.get("carried") or []) | {k for p in live_ for k in (p["ce"], p["pe"])})
        book["ended"] = (book.get("ended") or []) + [p["name"] for p in live_]
        book["pairs"] = [p for p in book["pairs"] if p.get("day") == today]
    op, shut = legs_from(broker)
    book["carried"] = sorted((set(book.get("carried") or []) - {l["key"] for l in op if l["today"] is True}) | {l["key"] for l in op if l["today"] is False})
    px = {}
    for l in op:
        b, a, last = (quotes.get(l["key"]) or (None, None, None))
        v = b or last or l.get("ltp")
        if v:
            px[l["key"]] = float(v)
            l["px"] = float(v)
    pairs = match_pairs(book, op, shut, today) if PAIRS else []
    qh = {h.get("name"): h for h in (quantum or {}).get("held") or []} if (quantum or {}).get("day") == today else {}
    legs = {l["key"]: l for l in op}
    out_legs, pushes = [], []
    sent = book.setdefault("sent", {})
    in_pair = set()
    realized = {l["key"]: l["realized"] for l in shut}
    for p in pairs:
        r_ = rule.get("expiry_day") if p.get("expiry") == today and rule.get("expiry_day") else rule
        acts = plan_pair(p, px, r_, hm, {k for k in (p["ce"], p["pe"]) if k in legs}, realized)
        for k, act in acts.items():
            in_pair.add(k)
            leg = legs.get(k)
            if not leg:
                continue
            if act["action"] != "SELL" and k in (against or {}) and not all(x in legs for x in (p["ce"], p["pe"])):
                out_legs.append({**leg, "pair": p["id"], **act, "action": "SELL", "why": against[k], "urgent": True})
                continue
            out_legs.append({**leg, "pair": p["id"], **act})
            pushes += _maybe(sent, leg, act, hm, eye_, qh.get(leg["name"]), p)
        if all(k not in legs for k in (p["ce"], p["pe"])):          # done when both legs have left your account, not when the plan says sell
            p["status"] = "DONE"
    for l in op:
        if l["key"] in in_pair:
            continue
        adv = (singles_advice or {}).get(l["key"]) or {}
        act = {"action": adv.get("action", "HOLD").split(",")[0], "why": adv.get("why") or "the tested exit plan", "urgent": adv.get("action") == "SELL"}
        if act["action"] != "SELL" and l["key"] in (against or {}):
            act = {"action": "SELL", "why": against[l["key"]], "urgent": True}
        out_legs.append({**l, "pair": None, **act})
    book.update({"at": now.isoformat(timespec="seconds"), "pairs": pairs, "legs": out_legs, "eye": eye_,
                 "rule": {k: rule.get(k) for k in ("win", "trail", "loser", "stop")}, "record": rule.get("record"), "text": rule.get("text")})
    return book, pushes


def _maybe(sent: dict, leg: dict, act: dict, hm: str, eye_: dict, qheld: dict | None, pair: dict) -> list:
    s = sent.setdefault(leg["key"], {"last": None, "at": None, "n": 0, "near": None, "sell_n": 0})
    tag = act["action"] + ("|" + str(act.get("level_down")) if act["action"] == "HOLD" and act.get("level_down") else "")
    out = []
    if s["n"] >= CAP_DAY and act["action"] != "SELL":
        return out
    if act["action"] == "SELL":
        if s["last"] != "SELL" or (s["sell_n"] < REMIND_N and s["at"] and _mins(s["at"], hm) >= REMIND_MIN):
            out.append(message(leg, act, eye_, qheld, pair))
            s["sell_n"] += 1
    elif s["last"] is None or (s["last"].split("|")[0] != act["action"]) or (tag != s["last"] and _mins(s["at"] or hm, hm) >= GAP_MIN):
        out.append(message(leg, act, eye_, qheld, pair))
    elif act.get("near") and s.get("near") != tag and _mins(s["at"] or hm, hm) >= 1:
        out.append(message(leg, {**act, "why": "GET READY: " + act["why"]}, eye_, qheld, pair))
        s["near"] = tag
    if out:
        s.update({"last": tag if act["action"] != "SELL" else "SELL", "at": hm, "n": s["n"] + 1})
    return out


# ----------------------------------------------------------------------------------------------------------------- over-trading guard
def churn(broker: dict, now: datetime, sent: dict, window: int = 30, limit: int = 8) -> tuple | None:
    """When there have been `limit` or more NIFTY option orders in the last `window` minutes: one PAUSE alert an hour."""
    hm = now.strftime("%H:%M")
    od = [o for o in broker.get("orders") or [] if o.get("status") in ("SUCCESS", "COMPLETE", "TRADED") and "NIFTY" in str(o.get("name", "")).upper()
          and o.get("time") and 0 <= _mins(o["time"][:5], hm) <= window]
    if len(od) < limit or (sent.get("churn") and _mins(sent["churn"], hm) < 60):
        return None
    sent["churn"] = hm
    return (f"PAUSE: {len(od)} option orders in {window} minutes",
            f"{len(od)} NIFTY option orders since {od[-1]['time'][:5]}. Each round trip pays the spread and about ₹50-60 in charges a lot. "
            "The coach sends SELL the moment a leg's rule fires: until then, nothing to do.", 4, "warning")
