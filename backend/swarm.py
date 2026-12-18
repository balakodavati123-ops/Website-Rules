"""The swarm: one agent per order book the desk can read, all voting on NIFTY's next move, and every vote scored against what NIFTY
actually did 15 minutes later (CEO's ask, 18 Dec 2026: "get into every order book, give me the results").

Agents (about 93):
  50 stock agents   one per NIFTY 50 stock, weighted by index weight
   1 future agent   the near-month NIFTY future
  42 option agents  the 21 strikes around the money, call and put (nearer the money weighs more)
Each agent reads its own instrument: the order book (buy quantity against sell quantity, the whole book for stocks and the future, the best
five prices for options) and its price over the last 5 minutes. Its vote is half each, from -1 to +1, turned toward NIFTY: a put whose
buyers pile in votes DOWN. The coordinator averages each group and weighs the groups (stocks 40%, future 20%, calls 20%, puts 20%) into
one reading. UP or DOWN when it is 0.2 or more either way, else NO SIDE.

The scorecard is the point: every minute's vote, the swarm's, each group's and each agent's, is checked against NIFTY 15 minutes later
(a move under 1 point counts as neither). The record builds up day by day in swarm_record.json. Group weights stay fixed until each group
has 300 scored calls; after that each group weighs by how far its live hit rate is above 45%. There is no history of order books to
test this on before 18 Dec 2026, so until the record says otherwise this is a reading, not a signal: it sends no phone alerts and
places no orders."""
from __future__ import annotations

import math
from datetime import datetime

import nifty50 as N50

GROUP_W = {"stocks": 0.4, "future": 0.2, "calls": 0.2, "puts": 0.2}
CALL_AT, AGENT_AT = 0.2, 0.3          # the swarm and a group call a side at 0.2; one agent at 0.3
HORIZON, FLAT_PTS = 15, 1.0
MOVE_SCALE = {"stocks": 0.0015, "future": 0.0015, "calls": 0.03, "puts": 0.03}
MIN_SCORED = 300
KEEP_LOG = 420


def _imb(a, b) -> float | None:
    a, b = float(a or 0), float(b or 0)
    return (a - b) / (a + b) if a + b > 0 else None


def _depth5(q: dict, side: str) -> float:
    return float(sum(float(x.get("quantity") or 0) for x in ((q.get("depth") or {}).get(side) or [])[:5]))


def _mins(a: str, b: str) -> int:
    return (int(b[:2]) * 60 + int(b[3:5])) - (int(a[:2]) * 60 + int(a[3:5]))


def agents_from(rows: list[dict], fut: dict | None, chain_rows: list[dict], opt_q: dict, spot: float | None) -> list[dict]:
    """The agents' raw readings now. rows: the engine's snapshot of every NSE stock (symbol, price, buy_qty, sell_qty);
    fut: the future's full quote; chain_rows: fno_chain.json rows ({k, ce: {key}, pe: {key}}); opt_q: {option key: full quote}."""
    out = []
    by = {r.get("symbol"): r for r in rows or []}
    for s, _, _, w, _ in N50.TABLE:
        r = by.get(s)
        if r and r.get("price"):
            out.append({"id": s, "group": "stocks", "w": w, "px": float(r["price"]), "book": _imb(r.get("buy_qty"), r.get("sell_qty")), "sign": 1})
    if fut and fut.get("last_price"):
        out.append({"id": "NIFTY FUT", "group": "future", "w": 1.0, "px": float(fut["last_price"]),
                    "book": _imb(fut.get("total_buy_quantity"), fut.get("total_sell_quantity")), "sign": 1})
    for row in chain_rows or []:
        k = float(row.get("k") or 0)
        prox = math.exp(-abs(k - spot) / 150.0) if spot else 1.0
        for kind, grp, sg in (("ce", "calls", 1), ("pe", "puts", -1)):
            key = (row.get(kind) or {}).get("key")
            q = opt_q.get(key) if key else None
            if q and q.get("last_price"):
                out.append({"id": f"{int(k)} {kind.upper()}", "group": grp, "w": round(prox, 4), "px": float(q["last_price"]),
                            "book": _imb(_depth5(q, "buy"), _depth5(q, "sell")), "sign": sg})
    return out


def vote(agent: dict, past_px: float | None) -> float | None:
    """-1..+1 toward NIFTY: half the order book, half the price over the last 5 minutes."""
    parts = []
    if agent.get("book") is not None:
        parts.append(agent["book"])
    if past_px and agent.get("px"):
        parts.append(math.tanh((agent["px"] / past_px - 1) / MOVE_SCALE[agent["group"]]))
    if not parts:
        return None
    return round(agent["sign"] * sum(parts) / len(parts), 3)


def weights(record: dict) -> tuple[dict, str]:
    """Fixed group weights until every group has MIN_SCORED scored calls; then weighted by its live hit rate above 45%."""
    g = (record or {}).get("groups") or {}
    if all((g.get(k) or [0])[0] >= MIN_SCORED for k in GROUP_W):
        raw = {k: max(0.0, g[k][1] / g[k][0] - 0.45) for k in GROUP_W}
        if sum(raw.values()) > 0:
            return {k: round(v / sum(raw.values()), 3) for k, v in raw.items()}, "from each group's live record"
    return dict(GROUP_W), f"fixed until each group has {MIN_SCORED} scored calls"


def step(st: dict, record: dict, now: datetime, agents: list[dict], nifty: float | None) -> tuple[dict, dict]:
    """One pass (call it every 15-60 seconds in market hours). st: today's swarm.json; record: swarm_record.json (all days).
    Logs one row a minute, scores rows 15 minutes old. Returns (st, record)."""
    today, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    if st.get("day") != today:
        st = {"day": today, "log": [], "px": {}}
    record = record or {}
    record.setdefault("since", today)
    hist = st.setdefault("px", {})                                    # {agent id: [[hh:mm, price], ...]} for the 5-minute move
    votes = []
    for a in agents:
        h = hist.setdefault(a["id"], [])
        past = next((p for t, p in reversed(h) if _mins(t, hm) >= 5), None)
        v = vote(a, past)
        if not h or h[-1][0] != hm:
            h.append([hm, a["px"]])
            del h[:-12]
        if v is not None:
            votes.append({**a, "vote": v})
    W, wnote = weights(record)
    groups = {}
    for g in GROUP_W:
        xs = [(a["w"], a["vote"]) for a in votes if a["group"] == g]
        if xs and sum(w for w, _ in xs) > 0:
            groups[g] = {"vote": round(sum(w * v for w, v in xs) / sum(w for w, _ in xs), 3), "n": len(xs),
                         "up": sum(1 for _, v in xs if v >= AGENT_AT), "down": sum(1 for _, v in xs if v <= -AGENT_AT)}
    tw = sum(W[g] for g in groups)
    cons = round(sum(W[g] * groups[g]["vote"] for g in groups) / tw, 3) if tw else None
    side = None if cons is None else "UP" if cons >= CALL_AT else "DOWN" if cons <= -CALL_AT else "NO SIDE"
    st.update(at=now.isoformat(timespec="seconds"), nifty=nifty, consensus=cons, side=side, groups=groups, weights=W, weights_note=wnote,
              agents=[{"id": a["id"], "g": a["group"], "v": a["vote"], "b": round(a["book"], 3) if a.get("book") is not None else None}
                      for a in votes], n_agents=len(votes))
    log = st.setdefault("log", [])
    if nifty and cons is not None and (not log or log[-1]["t"] != hm):
        log.append({"t": hm, "nifty": nifty, "c": cons, "g": {g: x["vote"] for g, x in groups.items()},
                    "a": {a["id"]: a["vote"] for a in votes if abs(a["vote"]) >= AGENT_AT}})
        del log[:-KEEP_LOG]
    _score(st, record, today, hm)
    return st, record


def _tally(rec: list, sgn: int, move: float) -> None:
    rec[0] += 1
    rec[1] += 1 if sgn * move > 0 else 0
    rec[2] = round(rec[2] + sgn * move, 1)


def _score(st: dict, record: dict, today: str, hm: str) -> None:
    log = st.get("log") or []
    day = record.setdefault("days", {}).setdefault(today, [0, 0, 0.0])
    tot = record.setdefault("swarm", [0, 0, 0.0])
    grp = record.setdefault("groups", {})
    ag = record.setdefault("agents", {})
    for i, r in enumerate(log):
        if r.get("scored") or _mins(r["t"], hm) < HORIZON:
            continue
        later = next((x for x in log[i + 1:] if _mins(r["t"], x["t"]) >= HORIZON), None)
        if not later:
            continue
        r["scored"] = True
        move = later["nifty"] - r["nifty"]
        r["move"] = round(move, 1)
        if abs(move) < FLAT_PTS:
            r.pop("a", None)
            continue
        if abs(r["c"]) >= CALL_AT:
            s = 1 if r["c"] > 0 else -1
            _tally(tot, s, move)
            _tally(day, s, move)
        for g, v in (r.get("g") or {}).items():
            if abs(v) >= CALL_AT:
                _tally(grp.setdefault(g, [0, 0, 0.0]), 1 if v > 0 else -1, move)
        for a, v in (r.pop("a", None) or {}).items():                # each agent's vote is kept only until it is scored
            x = ag.setdefault(a, [0, 0, 0.0])
            _tally(x, 1 if v > 0 else -1, move)
    st["score_today"] = day
    st["score_all"] = tot


def card(record: dict, top: int = 5, min_n: int = 100) -> dict:
    """The scorecard for the page: the swarm, each group, and the agents with the best and worst live records (min_n calls or more)."""
    pct = lambda x: round(100 * x[1] / x[0], 1) if x and x[0] else None
    ag = [(a, x) for a, x in ((record or {}).get("agents") or {}).items() if x[0] >= min_n]
    ag.sort(key=lambda t: -t[1][1] / t[1][0])
    return {"since": (record or {}).get("since"), "swarm": {"calls": (record.get("swarm") or [0])[0], "hit_pct": pct(record.get("swarm")),
                                                             "pts": (record.get("swarm") or [0, 0, 0])[2]},
            "groups": {g: {"calls": x[0], "hit_pct": pct(x), "pts": x[2]} for g, x in (record.get("groups") or {}).items()},
            "best": [{"id": a, "calls": x[0], "hit_pct": pct(x)} for a, x in ag[:top]],
            "worst": [{"id": a, "calls": x[0], "hit_pct": pct(x)} for a, x in ag[::-1][:top]],
            "days": {d: {"calls": x[0], "hit_pct": pct(x), "pts": x[2]} for d, x in sorted((record.get("days") or {}).items())[-20:]}}
