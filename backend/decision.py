"""Decision engine for the NIFTY F&O desk (paper): layered setups -> structured JSON payloads with entry, ATR stop, target and size.

Every minute in market hours:
  1. Session map: 1,000 Monte Carlo paths of NIFTY to 15:30. Volatility from the options' ATM IV (each path draws its own volatility
     regime); drift from the live call (weighted by its measured hit rate), the CAUTION level, the near-month future's order-book
     imbalance and the news tone; a jump component when a scheduled event lands inside the session. Output: closing percentiles, the
     probability NIFTY closes above today's high so far (breakout up), below today's low (breakout down) or inside (consolidation), and
     the expected remaining range.
  2. Setups (directional, trend-following, at most 3 a day, 45 minutes apart): the live call gives the side; it becomes a setup only when
     at least 3 of 4 other layers agree: the 1,000 paths (30%+ chance of a close beyond today's range that way), the 15-minute trend of
     the future (close vs EMA20), order-book flow, and the news layer (a confirmed event-agent signal or the CAUTION side). A confirmed
     event-agent signal on its own also makes a setup.
  3. Risk: stop = 2 x ATR(14, 15-minute future bars) on NIFTY, converted to the option premium with its delta; target = 2R; the stop then
     trails 2 ATR behind NIFTY's best level since entry (winners run, no fixed exit at the target). Size = the most lots whose loss at the
     stop stays within 10% of capital (a hard CAP, not a target), at most 2 lots and never more than 90% of capital in premium.
     PROFIT ZONE is announced once NIFTY is 1 ATR in favour, with the new trailing stop.
  4. Pre-market (07:30-09:15): world markets since NIFTY's close give the expected gap; the options' IV gives the first 10 minutes'
     spread; an "extreme gap" (0.6%+) is flagged with an entry window after the first 5-minute candle confirms.
  5. Scoring: every setup is tracked to its exit in R (risk units); the session map's 10:00 forecast is checked at the close (did the close
     fall inside the 10-90% band? 80% would be well calibrated) and the pre-market forecast against the first 10 minutes.
The layers are measured separately elsewhere (live call ~55% right; event playbooks 6-7 of 10); the combined rule is new and is scored
live. Payloads are paper decisions and alerts; nothing here places an order.
"""
from __future__ import annotations

import math
import random
from datetime import datetime

N_PATHS, STEP = 1000, 5
RISK_CAP_PCT, MAX_LOTS = 10.0, 2


def _m(t: str) -> int:
    return int(t[:2]) * 60 + int(t[3:5])


def bars_tf(bars: list, tf: int = 15) -> list[list]:
    """1-minute [HH:MM, o, h, l, c, v] -> tf-minute [start, o, h, l, c, v]."""
    out = {}
    for b in bars or []:
        k = (_m(b[0]) - 555) // tf
        if k < 0:
            continue
        o, h, l, c, v = (float(x or 0) for x in b[1:6])
        if k not in out:
            out[k] = [b[0], o, h, l, c, v]
        else:
            x = out[k]
            x[2], x[3], x[4], x[5] = max(x[2], h), min(x[3], l), c, x[5] + v
    return [out[k] for k in sorted(out)]


def atr(bars15: list, n: int = 14) -> float | None:
    if len(bars15) < 3:
        return None
    tr = [max(b[2], a[4]) - min(b[3], a[4]) for a, b in zip(bars15, bars15[1:])]
    tr = tr[-n:]
    return sum(tr) / len(tr) if tr else None


def ema(xs: list, n: int) -> float | None:
    if not xs:
        return None
    k, e = 2 / (n + 1), xs[0]
    for x in xs[1:]:
        e += k * (x - e)
    return e


def flow(q: dict | None) -> float | None:
    """Order-book imbalance of the future: (buy qty - sell qty) / total, -1..1."""
    if not q:
        return None
    b, s = float(q.get("total_buy_quantity") or 0), float(q.get("total_sell_quantity") or 0)
    return (b - s) / (b + s) if b + s > 0 else None


def _inv(p: float) -> float:
    p = min(0.99, max(0.01, p))
    t = math.sqrt(-2 * math.log(min(p, 1 - p)))
    z = t - (2.515517 + 0.802853 * t + 0.010328 * t * t) / (1 + 1.432788 * t + 0.189269 * t * t + 0.001308 * t ** 3)
    return z if p > 0.5 else -z


def monte_carlo(S: float, hi: float, lo: float, iv_pct: float, minutes: int, drift_pts: float, jump: float = 0.0, seed: int = 1) -> dict:
    steps = max(1, minutes // STEP)
    sig = S * iv_pct / 100 * math.sqrt(STEP / 375 / 252)
    rnd = random.Random(seed)
    closes, ranges, up, dn = [], [], 0, 0
    jp = 1 / steps if jump else 0.0
    for _ in range(N_PATHS):
        m = math.exp(rnd.gauss(0, 0.25) - 0.03)                       # each path its own volatility regime
        x, ph, pl = S, S, S
        for _k in range(steps):
            x += drift_pts / steps + rnd.gauss(0, 1) * sig * m
            if jp and rnd.random() < jp:
                x += rnd.choice((-1, 1)) * jump * abs(rnd.gauss(1, 0.3))
            ph, pl = max(ph, x), min(pl, x)
        closes.append(x)
        ranges.append(ph - pl)
        up += x > hi
        dn += x < lo
    closes.sort()
    ranges.sort()
    pc = lambda q: round(closes[min(N_PATHS - 1, int(q * N_PATHS))], 1)
    return {"paths": N_PATHS, "p5": pc(0.05), "p10": pc(0.10), "p25": pc(0.25), "p50": pc(0.50), "p75": pc(0.75), "p90": pc(0.90), "p95": pc(0.95),
            "p_break_up": round(up / N_PATHS, 3), "p_break_down": round(dn / N_PATHS, 3), "p_inside": round(1 - (up + dn) / N_PATHS, 3),
            "exp_range": round(ranges[N_PATHS // 2], 1), "hist": _hist(closes, lo, hi)}


def _hist(closes: list, lo: float, hi: float, bins: int = 24) -> dict:
    a, b = closes[int(0.01 * len(closes))], closes[int(0.99 * len(closes)) - 1]
    w = (b - a) / bins or 1
    h = [0] * bins
    for x in closes:
        if a <= x <= b:
            h[min(bins - 1, int((x - a) / w))] += 1
    return {"from": round(a, 1), "step": round(w, 2), "counts": h}


def drift(S: float, iv_pct: float, minutes: int, call: dict | None, caution: dict | None, imb: float | None, tone: dict | None) -> tuple[float, dict]:
    sdT = S * iv_pct / 100 * math.sqrt(max(minutes, 1) / 375 / 252)
    parts = {}
    c = call or {}
    if c.get("direction") in ("UP", "DOWN") and c.get("hit"):
        parts["call"] = _inv(c["hit"] / 100) * sdT * (1 if c["direction"] == "UP" else -1)
    if (caution or {}).get("level") == "HIGH":
        parts["caution"] = -0.15 * sdT
    if imb is not None:
        parts["flow"] = max(-0.1, min(0.1, imb * 0.2)) * sdT
    g, b = (tone or {}).get("good", 0), (tone or {}).get("bad", 0)
    if g or b:
        parts["news"] = (g - b) / (g + b + 3) * 0.2 * sdT
    return sum(parts.values()), {k: round(v, 1) for k, v in parts.items()}


def size(capital: float, entry: float, stop: float, lot: int) -> dict:
    risk_lot = max(0.01, (entry - stop) * lot)
    by_risk = int(capital * RISK_CAP_PCT / 100 // risk_lot)
    by_cash = int(0.9 * capital // max(1, entry * lot))
    lots = max(0, min(MAX_LOTS, by_risk, by_cash))
    return {"lots": lots, "risk_rs": round(lots * risk_lot), "risk_pct_capital": round(100 * lots * risk_lot / capital, 1) if capital else None,
            "premium_rs": round(lots * entry * lot), "why_lots": "within the 10% risk cap, 2-lot maximum and 90% of capital" if lots else "one lot would risk more than 10% of capital"}


def _opt(chain: dict, side: int) -> dict | None:
    rows, k = (chain or {}).get("rows") or [], (chain or {}).get("atm")
    r = next((x for x in rows if x.get("k") == k), None)
    o = (r or {}).get("ce" if side > 0 else "pe") or {}
    px = o.get("ask") or o.get("ltp")
    return {"strike": k, "kind": "CE" if side > 0 else "PE", "px": float(px), "expiry": chain.get("expiry")} if px and k else None


def payload(kind: str, agent: str, side: int, S: float, a: float, opt: dict | None, capital: float, lot: int, rationale: list, layers: dict, now: datetime) -> dict:
    d = "LONG" if side > 0 else "SHORT"
    idx_stop, idx_tgt = S - side * 2 * a, S + side * 4 * a
    out = {"id": f"{now.strftime('%Y%m%d-%H%M')}-{agent}", "type": kind, "agent": agent, "time": now.strftime("%H:%M"), "direction": "BULLISH" if side > 0 else "BEARISH",
           "underlying": {"symbol": "NIFTY", "entry": round(S, 1), "stop": round(idx_stop, 1), "target": round(idx_tgt, 1), "atr15": round(a, 1)},
           "exit_rule": "Stop 2 ATR from entry; once NIFTY is 1 ATR in favour the stop trails 2 ATR behind its best level; target 2R is a guide, winners are not cut there; square off by 15:15.",
           "rationale": rationale, "layers": layers, "paper_only": True}
    if opt:
        dlt = 0.5
        stop_px = max(round(opt["px"] - dlt * 2 * a, 1), round(opt["px"] * 0.5, 1))
        out["instrument"] = {"buy": f"NIFTY {int(opt['strike'])} {opt['kind']}", "expiry": opt["expiry"], "entry": round(opt["px"], 1), "stop": stop_px,
                             "target": round(opt["px"] + dlt * 4 * a, 1), "lot": lot, **size(capital, opt["px"], stop_px, lot)}
        out["direction_text"] = f"{d}: buy the {int(opt['strike'])} {'call' if side > 0 else 'put'}"
    return out


def premarket(S: float, implied_pts: float | None, iv_pct: float, model_sd_pct: float = 0.55) -> dict:
    gap = implied_pts or 0.0
    sd = math.hypot(S * model_sd_pct / 100, S * iv_pct / 100 * math.sqrt(10 / 375 / 252))
    pct = gap / S * 100
    bias = "BULLISH" if pct >= 0.15 else "BEARISH" if pct <= -0.15 else "NEUTRAL"
    extreme = abs(pct) >= 0.6
    return {"directional_bias": bias, "expected_gap_pts": round(gap), "expected_gap_pct": round(pct, 2),
            "first_10min_range": [round(S + gap - sd), round(S + gap + sd)], "extreme_gap": extreme,
            "entry_window": ("09:20-09:30, only if the first 5-minute candle closes in the gap's direction (a gap that fades in 5 minutes is skipped)" if extreme
                             else "No early entry: wait for 09:45 and the live call"),
            "note": "Expected gap from world markets since NIFTY's close; on a typical day they explain about a fifth of NIFTY's move, so the range is wide."}


def step(now: datetime, ctx: dict, st: dict) -> list[dict]:
    """ctx: S, prev, hi, lo, iv, bars (future 1-min), quote, call, caution, tone, implied, event_today, ev_signals, chain, capital, lot.
    st: persistent state. Returns new payloads (setups, profit zones, pre-market) to push now."""
    day, hm = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    calib = st.setdefault("calib", {"mc_days": 0, "mc_inside_10_90": 0, "pm_days": 0, "pm_dir_right": 0, "pm_in_range": 0, "setups": 0, "r_total": 0.0, "wins": 0})
    if st.get("day") != day:
        keep = {k: st[k] for k in ("calib",) if k in st}
        st.clear()
        st.update(keep, day=day, payloads=[], positions=[], mc=None, mc10=None, pm=None)
    new = []
    S, iv = ctx.get("S"), ctx.get("iv") or 14.0
    if not S:
        return new
    if "07:30" <= hm < "09:15" and not st.get("pm"):
        if ctx.get("implied") is not None:
            pm = premarket(S, ctx["implied"], iv)
            st["pm"] = {**pm, "made_at": hm, "prev_close": S}
            p = {"id": f"{day}-premarket", "type": "premarket", "agent": "pre-market", "time": hm, **pm, "paper_only": True}
            st["payloads"].append(p)
            new.append(p)
        return new
    if not ("09:15" <= hm <= "15:30"):
        return new
    if st.get("pm") and "pm_scored" not in st and hm >= "09:26":
        pm, act = st["pm"], S - st["pm"]["prev_close"]
        calib["pm_days"] += 1
        calib["pm_dir_right"] += (pm["expected_gap_pts"] >= 0) == (act >= 0)
        calib["pm_in_range"] += pm["first_10min_range"][0] <= S <= pm["first_10min_range"][1]
        st["pm_scored"] = {"actual_pts": round(act), "in_range": pm["first_10min_range"][0] <= S <= pm["first_10min_range"][1]}
    hi, lo = max(ctx.get("hi") or S, S), min(ctx.get("lo") or S, S)
    mins = max(5, 930 - _m(hm))
    b15 = bars_tf(ctx.get("bars") or [], 15)
    a = atr(b15) or S * iv / 100 * math.sqrt(15 / 375 / 252) * 1.2
    imb = flow(ctx.get("quote"))
    dr, parts = drift(S, iv, mins, ctx.get("call"), ctx.get("caution"), imb, ctx.get("tone"))
    jump = S * 0.007 if ctx.get("event_today") else 0.0
    mc = monte_carlo(S, hi, lo, iv, mins, dr, jump, seed=_m(hm))
    mc.update(at=hm, spot=round(S, 1), day_high=round(hi, 1), day_low=round(lo, 1), drift_pts=round(dr, 1), drift_parts=parts, minutes_left=mins, iv=iv,
              flow=round(imb, 3) if imb is not None else None, atr15=round(a, 1))
    st["mc"] = mc
    if "10:00" <= hm < "10:05" and not st.get("mc10"):
        st["mc10"] = {k: mc[k] for k in ("p10", "p50", "p90", "p_break_up", "p_break_down", "p_inside", "day_high", "day_low")}
    if hm >= "15:29" and st.get("mc10") and "mc_scored" not in st:
        m0 = st["mc10"]
        calib["mc_days"] += 1
        calib["mc_inside_10_90"] += m0["p10"] <= S <= m0["p90"]
        st["mc_scored"] = {"close": round(S, 1), "inside_10_90": m0["p10"] <= S <= m0["p90"]}
    # manage open paper positions: 2-ATR trailing on NIFTY, profit zone at +1 ATR, out by 15:15
    for p in st["positions"]:
        if p["status"] != "open":
            continue
        sd = p["side"]
        p["best"] = max(p["best"], S) if sd > 0 else min(p["best"], S)
        if sd * (p["best"] - p["entry"]) >= p["atr"]:
            p["stop"] = max(p["stop"], p["best"] - 2 * p["atr"]) if sd > 0 else min(p["stop"], p["best"] + 2 * p["atr"])
            if not p.get("pz"):
                p["pz"] = hm
                z = {"id": p["id"] + "-pz", "type": "profit_zone", "agent": p["agent"], "time": hm, "direction": "BULLISH" if sd > 0 else "BEARISH",
                     "underlying": {"symbol": "NIFTY", "now": round(S, 1), "entry": p["entry"], "trailing_stop": round(p["stop"], 1)},
                     "instrument": p.get("instrument"), "rationale": [f"NIFTY is {abs(S - p['entry']):.0f} points ({abs(S - p['entry']) / p['atr']:.1f} ATR) in favour: the stop now trails 2 ATR behind the best level."], "paper_only": True}
                st["payloads"].append(z)
                new.append(z)
        out = sd * (S - p["stop"]) <= 0 or hm >= "15:15"
        if out:
            r = sd * (S - p["entry"]) / (2 * p["atr"])
            p.update(status="closed", exit=round(S, 1), exit_time=hm, r=round(r, 2), why="trailing stop" if hm < "15:15" else "15:15 square-off")
            calib["setups"] += 1
            calib["r_total"] = round(calib["r_total"] + r, 2)
            calib["wins"] += r > 0
    # new setups
    last = max((_m(p["time"]) for p in st["payloads"] if p["type"] == "setup"), default=-999)
    n_today = sum(1 for p in st["payloads"] if p["type"] == "setup")
    if not ("09:45" <= hm <= "14:30") or n_today >= 3 or _m(hm) - last < 45 or any(p["status"] == "open" for p in st["positions"]):
        return new
    call = ctx.get("call") or {}
    side, agent, rat, layers = 0, "", [], {}
    sig = next((g for g in (ctx.get("ev_signals") or []) if g.get("index_side") and _m(hm) - _m(g["at"]) <= 15 and g["id"] not in st.get("used_ev", [])), None)
    trend15 = None
    if len(b15) >= 21:
        e20 = ema([b[4] for b in b15[:-1]], 20)
        trend15 = 1 if b15[-2][4] > e20 else -1
    if sig:
        side, agent = sig["index_side"], "event-agent"
        st.setdefault("used_ev", []).append(sig["id"])
        rat = [f"Event confirmed by prices: {sig['name']} ({sig['headline'][:120]})", f"Leaders beat laggards by {sig['spread']}% since the headline."]
    elif call.get("direction") in ("UP", "DOWN"):
        s0 = 1 if call["direction"] == "UP" else -1
        cz = ctx.get("caution") or {}
        layers = {"monte_carlo": (mc["p_break_up"] if s0 > 0 else mc["p_break_down"]) >= 0.30, "trend_15m": trend15 == s0,
                  "order_flow": imb is not None and imb * s0 >= 0.05,
                  "news": (cz.get("level") == "HIGH" and s0 < 0) or any(g.get("index_side") == s0 for g in (ctx.get("ev_signals") or []))}
        if sum(layers.values()) >= 3:
            side, agent = s0, "layered-trend"
            rat = [f"Live call {call['direction']} ({call.get('headline', '')}; right about {round(call.get('hit') or 0)} in 100 in tests).",
                   f"1,000 paths: {round(100 * (mc['p_break_up'] if s0 > 0 else mc['p_break_down']))}% chance of a close beyond today's {'high' if s0 > 0 else 'low'}; median close {mc['p50']}.",
                   f"Agreeing layers: {', '.join(k for k, v in layers.items() if v)}."]
    if not side:
        return new
    opt = _opt(ctx.get("chain") or {}, side)
    p = payload("setup", agent, side, S, a, opt, ctx.get("capital") or 100000.0, ctx.get("lot") or 65, rat, layers, now)
    p["session_map"] = {k: mc[k] for k in ("p10", "p50", "p90", "p_break_up", "p_break_down", "p_inside")}
    st["payloads"].append(p)
    st["positions"].append({"id": p["id"], "agent": agent, "side": side, "entry": round(S, 1), "atr": a, "stop": p["underlying"]["stop"], "best": S, "status": "open",
                            "opened": hm, "instrument": p.get("instrument")})
    new.append(p)
    return new
