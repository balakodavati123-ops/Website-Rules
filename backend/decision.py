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
  3. Levels and risk (EPM): the expected move for the rest of the session, sigma = NIFTY x ATM IV x sqrt(time left), from the options
     themselves. Target = the expected move in the trade's direction; stop = HALF the adverse expected move. Once NIFTY is halfway to the
     target the stop moves to the entry (capital preserved, PROFIT ZONE alert). Option levels come from the chain's per-strike EPM.
     Every setup also carries the live-eligible version: the directional buy plus a protective opposite buy (a hedged debit structure;
     live execution allows only hedged or non-directional debit structures, see backend/executor.structure_ok).
     Streak cap: 1,000 simulated sequences of 100 trades at the desk's measured win rate give the 95th-percentile losing streak; risk per
     trade is set so that streak costs at most 10% of desk capital, and new setups halt for the day once a live streak reaches 10%.
  3b. Breakout: when NIFTY trades beyond the day's EPM envelope (previous close +/- one day's expected move) and the 1,000 paths give a
     40%+ chance of closing beyond today's range that way, a breakout payload projects the path to the target with a 15-minute entry
     window and the same strict exits.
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

import flow_agent as FA
import structures as STR

N_PATHS, STEP = 1000, 5
STREAK_CAP_PCT, MAX_LOTS = 10.0, 2
EXPIRY_DAY_TRADES = 1                  # on the day the chain expires, at most one new trade (quant/results/zero_dte.json: one vs three entries)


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


def monte_carlo(S: float, hi: float, lo: float, iv_pct: float, minutes: int, drift_pts: float, jump: float = 0.0, seed: int = 1, scale: float = 1.0) -> dict:
    steps = max(1, minutes // STEP)
    sig = S * iv_pct / 100 * math.sqrt(STEP / 375 / 252) * scale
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
            "exp_range": round(ranges[N_PATHS // 2], 1), "hist": _hist(closes, lo, hi), "q": [round(closes[int(i / 100 * N_PATHS)], 1) for i in range(1, 100)]}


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


def streak_mc(p_win: float, trades: int = 100, sims: int = 1000, seed: int = 7) -> dict:
    """1,000 simulated sequences of `trades` trades at win rate p_win: the 95th-percentile longest losing streak."""
    rnd, worst = random.Random(seed), []
    for _ in range(sims):
        run = best = 0
        for _k in range(trades):
            run = 0 if rnd.random() < p_win else run + 1
            best = max(best, run)
        worst.append(best)
    worst.sort()
    l95 = max(1, worst[int(0.95 * sims) - 1])
    return {"p_win": round(p_win, 3), "streak_p50": worst[sims // 2], "streak_p95": l95, "risk_per_trade_pct": round(STREAK_CAP_PCT / l95, 2)}


def size(capital: float, entry: float, stop: float, lot: int, risk_pct: float) -> dict:
    risk_lot = max(0.01, (entry - stop) * lot)
    by_risk = int(capital * risk_pct / 100 // risk_lot)
    by_cash = int(0.9 * capital // max(1, entry * lot))
    lots = max(0, min(MAX_LOTS, by_risk, by_cash))
    need = math.ceil(risk_lot * 100 / risk_pct) if risk_pct else None
    return {"lots": lots, "risk_rs": round(lots * risk_lot), "risk_pct_capital": round(100 * lots * risk_lot / capital, 2) if capital else None,
            "risk_per_trade_cap_pct": risk_pct, "premium_rs": round(lots * entry * lot),
            "why_lots": (f"within the streak cap ({risk_pct}% a trade), 2-lot maximum and 90% of capital" if lots else
                         f"one lot risks Rs {risk_lot:,.0f}, more than the streak cap allows ({risk_pct}% of capital); capital of Rs {need:,} would allow 1 lot")}


def _opt(chain: dict, side: int) -> dict | None:
    rows, k = (chain or {}).get("rows") or [], (chain or {}).get("atm")
    r = next((x for x in rows if x.get("k") == k), None)
    o = (r or {}).get("ce" if side > 0 else "pe") or {}
    px = o.get("ask") or o.get("ltp")
    return {"strike": k, "kind": "CE" if side > 0 else "PE", "px": float(px), "expiry": chain.get("expiry")} if px and k else None


def _row(chain: dict, k):
    return next((x for x in (chain or {}).get("rows") or [] if x.get("k") == k), None)


def payload(kind: str, agent: str, side: int, S: float, sig: float, chain: dict, capital: float, lot: int, risk_pct: float, rationale: list, layers: dict, now: datetime) -> dict:
    tgt, stp = S + side * sig, S - side * 0.5 * sig
    out = {"id": f"{now.strftime('%Y%m%d-%H%M')}-{agent}", "type": kind, "agent": agent, "time": now.strftime("%H:%M"),
           "directional_bias": "BULLISH" if side > 0 else "BEARISH", "direction": "BULLISH" if side > 0 else "BEARISH",
           "underlying": {"symbol": "NIFTY", "entry": round(S, 1), "expected_move_pts": round(sig, 1), "expected_move_target": round(tgt, 1),
                          "stop_loss": round(stp, 1), "stop_rule": "half the adverse expected move"},
           "exit_rule": "Exit at the expected-move target or at the stop (half the adverse expected move); once NIFTY is halfway to the target the stop moves to the entry; square off by 15:15.",
           "rationale": rationale, "layers": layers, "paper_only": True}
    o = _opt(chain, side)
    if o:
        r = _row(chain, o["strike"]) or {}
        e = ((r.get("ce" if side > 0 else "pe") or {}).get("epm") or {})
        ez = e.get("today") or e.get("session") or {}
        t_px = ez.get("target") or round(o["px"] + 0.5 * sig, 1)
        s_px = ez.get("stop") or max(round(o["px"] - 0.25 * sig, 1), round(o["px"] * 0.5, 1))
        out["instrument"] = {"buy": f"NIFTY {int(o['strike'])} {o['kind']}", "expiry": o["expiry"], "entry": round(o["px"], 1), "target": round(t_px, 1),
                             "stop": round(s_px, 1), "lot": lot, **size(capital, o["px"], s_px, lot, risk_pct)}
        hk = int(o["strike"]) - side * 200                              # the protective opposite buy, 200 points out
        h = _row(chain, hk) or {}
        hp = ((h.get("pe" if side > 0 else "ce") or {}).get("ask") or (h.get("pe" if side > 0 else "ce") or {}).get("ltp"))
        out["live_structure"] = {"legs": [f"BUY NIFTY {int(o['strike'])} {o['kind']} @ {round(o['px'], 1)}", f"BUY NIFTY {hk} {'PE' if side > 0 else 'CE'} @ {round(float(hp), 1) if hp else 'market'}"],
                                 "type": "hedged debit (directional buy + opposite protective buy)", "max_loss": "the two premiums paid",
                                 "note": "Live execution accepts only hedged or non-directional debit structures."}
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
    mc = monte_carlo(S, hi, lo, iv, mins, dr, jump, seed=_m(hm), scale=STR.REALIZED_TO_IMPLIED)
    mc.update(at=hm, spot=round(S, 1), day_high=round(hi, 1), day_low=round(lo, 1), drift_pts=round(dr, 1), drift_parts=parts, minutes_left=mins, iv=iv,
              flow=round(imb, 3) if imb is not None else None, atr15=round(a, 1))
    q_ = mc.pop("q")
    st["mc"] = mc
    if "10:00" <= hm < "10:05" and not st.get("mc10"):
        st["mc10"] = {k: mc[k] for k in ("p10", "p50", "p90", "p_break_up", "p_break_down", "p_inside", "day_high", "day_low")}
    if hm >= "15:29" and st.get("mc10") and "mc_scored" not in st:
        m0 = st["mc10"]
        calib["mc_days"] += 1
        calib["mc_inside_10_90"] += m0["p10"] <= S <= m0["p90"]
        st["mc_scored"] = {"close": round(S, 1), "inside_10_90": m0["p10"] <= S <= m0["p90"]}
    # EPM levels for the rest of the session, the day's envelope (zones) and the streak cap
    sig = S * iv / 100 * math.sqrt(mins / 375 / 252)
    prev = ctx.get("prev") or S
    sd_day = prev * iv / 100 * math.sqrt(1 / 252)
    rows_ = (ctx.get("chain") or {}).get("rows") or []
    up_ = [r for r in rows_ if r.get("k", 0) >= S and (r.get("ce") or {}).get("oi")]
    dn_ = [r for r in rows_ if r.get("k", 0) <= S and (r.get("pe") or {}).get("oi")]
    st["zones"] = {"prev_close": round(prev, 1), "day_sigma": round(sd_day, 1), "resistance": [round(prev + 0.8 * sd_day, 1), round(prev + 1.2 * sd_day, 1)],
                   "support": [round(prev - 1.2 * sd_day, 1), round(prev - 0.8 * sd_day, 1)], "session_sigma": round(sig, 1),
                   "call_wall": max(up_, key=lambda r: r["ce"]["oi"])["k"] if up_ else None, "put_wall": max(dn_, key=lambda r: r["pe"]["oi"])["k"] if dn_ else None}
    live_cap = ctx.get("capital_source") == "INDmoney buying power"                   # real buying power already includes your real P&L
    equity = float(ctx.get("capital") or 25000.0) + (0.0 if live_cap else calib.get("pnl_rs", 0.0))   # otherwise compound the base with paper P&L
    p_win = calib["wins"] / calib["setups"] if calib["setups"] >= 20 else 0.35       # until 20 setups are scored: the lab's typical win rate
    if st.get("streak_mc", {}).get("p_win") != round(p_win, 3):
        st["streak_mc"] = streak_mc(p_win)
    risk_pct = st["streak_mc"]["risk_per_trade_pct"]
    streak = calib.setdefault("streak", 0)
    sl_rs = calib.get("streak_loss_rs", 0.0)
    used = max(streak * risk_pct, 100 * sl_rs / equity if equity else 0)
    halted = used >= STREAK_CAP_PCT
    st["risk"] = {**st["streak_mc"], "current_losing_streak": streak, "streak_loss_rs": round(sl_rs), "streak_used_pct": round(used, 2), "halted": halted,
                  "equity_rs": round(equity), "capital_source": ctx.get("capital_source") or "default", "streak_risk_remaining_rs": round(max(0.0, equity * (STREAK_CAP_PCT - used) / 100))}
    # manage open paper positions: the structure's own value against its target and stop (repriced on each leg's IV), out by 15:15
    for p in st["positions"]:
        if p["status"] != "open":
            continue
        mte = max(1.0, p["mte"] - (_m(hm) - _m(p["opened"])))
        v = STR.value(p["legs"], S, mte) + p["adj"]
        p["value_now"] = round(v, 2)
        if v - p["debit"] >= 0.5 * (p["target_exit"] - p["debit"]) and not p.get("pz"):
            p["pz"], p["stop_exit"] = hm, max(p["stop_exit"], p["debit"])
            z = {"schema": "nifty-structure-signal/1", "id": p["id"] + "-pz", "type": "profit_zone", "agent": p["agent"], "time": hm, "strategy_structure": p["name"],
                 "value_now": round(v, 2), "net_debit": p["debit"], "target_exit": p["target_exit"], "stop_moved_to": p["stop_exit"],
                 "rationale": ["Halfway to the target: the stop moves to the entry cost, the trade can no longer lose (before charges)."], "paper_only": True}
            st["payloads"].append(z)
            new.append(z)
        hit_t, hit_s = v >= p["target_exit"], v <= p["stop_exit"]
        if hit_t or hit_s or hm >= "15:15":
            lots = p.get("lots") or 0
            pnl1 = (v - p["debit"]) * STR.LOT - STR.COST_PER_LEG * 2 * len(p["legs"])
            r = pnl1 / max(1.0, p["loss_at_stop_rs"])
            pnl = pnl1 * lots
            p.update(status="closed", exit_value=round(v, 2), exit_time=hm, r=round(r, 2), pnl_rs=round(pnl), why="target" if hit_t else "stop" if hit_s else "15:15 square-off")
            calib["setups"] += 1
            calib["r_total"] = round(calib["r_total"] + r, 2)
            calib["wins"] += r > 0
            calib["pnl_rs"] = round(calib.get("pnl_rs", 0.0) + pnl, 2)
            calib["streak"] = 0 if r > 0 else calib.get("streak", 0) + 1
            calib["streak_loss_rs"] = 0.0 if r > 0 else calib.get("streak_loss_rs", 0.0) - min(0.0, pnl)
    # new setups and breakouts
    last = max((_m(p["time"]) for p in st["payloads"] if p["type"] in ("setup", "breakout")), default=-999)
    n_today = sum(1 for p in st["payloads"] if p["type"] in ("setup", "breakout"))
    expiry_today = (ctx.get("chain") or {}).get("expiry") == day
    cap = EXPIRY_DAY_TRADES if expiry_today else 3                   # expiry day: one trade (same-day entries move together; quant/results/zero_dte.json)
    if halted or not ("09:45" <= hm <= "14:30") or n_today >= cap or _m(hm) - last < 45 or any(p["status"] == "open" for p in st["positions"]):
        return new
    call = ctx.get("call") or {}
    side, agent, kind, rat, layers = 0, "", "setup", [], {}
    sig_ev = next((g for g in (ctx.get("ev_signals") or []) if g.get("index_side") and _m(hm) - _m(g["at"]) <= 15 and g["id"] not in st.get("used_ev", [])), None)
    trend15 = None
    if len(b15) >= 21:
        e20 = ema([b[4] for b in b15[:-1]], 20)
        trend15 = 1 if b15[-2][4] > e20 else -1
    Z = st["zones"]
    brk = 1 if S > Z["resistance"][1] and mc["p_break_up"] >= 0.40 else -1 if S < Z["support"][0] and mc["p_break_down"] >= 0.40 else 0
    if sig_ev:
        side, agent = sig_ev["index_side"], "event-agent"
        st.setdefault("used_ev", []).append(sig_ev["id"])
        rat = [f"Event confirmed by prices: {sig_ev['name']} ({sig_ev['headline'][:120]})", f"Leaders beat laggards by {sig_ev['spread']}% since the headline."]
    elif brk:
        side, agent, kind = brk, "breakout", "breakout"
        rat = [f"NIFTY {S:,.0f} is beyond the day's EPM envelope ({'resistance' if brk > 0 else 'support'} {Z['resistance'][1] if brk > 0 else Z['support'][0]:,.0f}).",
               f"1,000 paths: {round(100 * (mc['p_break_up'] if brk > 0 else mc['p_break_down']))}% chance of a close beyond today's {'high' if brk > 0 else 'low'}."]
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
    if ctx.get("rule") is not None:                                   # your rule leads: a setup only on the side it says, in its buying hours
        ok_, why_ = FA.allows(ctx["rule"], side, now, (ctx.get("chain") or {}).get("expiry"))
        if not ok_:
            st["last_skip"] = {"time": hm, "agent": agent, "why": f"a {'call' if side > 0 else 'put'} setup from the {agent} was dropped: {why_}"}
            return new
    sel = STR.select(ctx.get("chain") or {}, S, side, sig, mins, now, equity, risk_pct, q_)
    if not sel.get("chosen"):
        return new
    ch_ = sel["chosen"]
    if not sel["ok"] and ((ch_.get("ev_rs") or 0) <= 0 or ch_["gain_at_target_rs"] < ch_["loss_at_stop_rs"]):   # no structure worth showing: record why
        st["last_skip"] = {"time": hm, "agent": agent, "why": "no hedged structure had positive expectancy with reward at least equal to risk", "rejected": sel["rejected"]}
        return new
    p = signal(kind, agent, side, S, sig, sel, equity, st["risk"], calib, ctx.get("validation") or {}, rat, layers, now)
    p["session_map"] = {k: mc[k] for k in ("p10", "p50", "p90", "p_break_up", "p_break_down", "p_inside")}
    steps = [(min(mins, j * 15)) for j in range(1, mins // 15 + 2)]
    p["projected_path"] = [[f"{(_m(hm) + t) // 60:02d}:{(_m(hm) + t) % 60:02d}", round(S + side * sig * math.sqrt(t / mins), 1)] for t in sorted(set(steps))]
    p["entry_window"] = [hm, f"{(_m(hm) + 15) // 60:02d}:{(_m(hm) + 15) % 60:02d}"]
    p["underlying"] = {"symbol": "NIFTY", "entry": round(S, 1), "expected_move_pts": round(sig, 1), "expected_move_target": round(S + side * sig, 1),
                       "stop_loss": round(S - side * 0.5 * sig, 1), "stop_rule": "half the adverse expected move"}
    st["payloads"].append(p)
    c = sel["chosen"]
    st["positions"].append({"id": p["id"], "agent": agent, "name": c["name"], "side": side, "legs": c["legs"], "debit": c["net_debit"], "target_exit": c["target_exit"],
                            "stop_exit": c["stop_exit"], "loss_at_stop_rs": c["loss_at_stop_rs"], "lots": sel["lots"], "mte": sel["minutes_to_expiry"],
                            "adj": c["net_debit"] - STR.value(c["legs"], S, sel["minutes_to_expiry"]), "entry": round(S, 1), "best": S, "status": "open", "opened": hm,
                            "target": p["underlying"]["expected_move_target"], "stop": p["underlying"]["stop_loss"], "sigma": sig})
    new.append(p)
    return new


TARGET_PNL = 50000


def signal(kind, agent, side, S, sig, sel, equity, risk, calib, validation, rat, layers, now) -> dict:
    """The notification schema (nifty-structure-signal/1)."""
    c, lots = sel["chosen"], sel["lots"]
    fam = c["family"]
    v = validation.get(fam) or {}
    checks = {k: bool(v.get(k)) for k in ("positive_backtest_expectancy", "profitable_every_year", "not_top5_dependent", "hedged_or_non_directional")}
    checks["hedged_or_non_directional"] = True
    live = all(checks.values())
    cum = calib.get("pnl_rs", 0.0)
    nxt = next((m for m in (10000, 20000, 30000, 40000, 50000) if m > cum), TARGET_PNL)
    gain = c["gain_at_target_rs"] * max(lots, 1)
    return {"schema": "nifty-structure-signal/1", "id": f"{now.strftime('%Y%m%d-%H%M')}-{agent}", "type": kind, "agent": agent, "time": now.strftime("%H:%M"),
            "directional_bias": "BULLISH" if side > 0 else "BEARISH", "direction": "BULLISH" if side > 0 else "BEARISH",
            "strategy_structure": {"name": c["name"], "family": fam, "live_eligible": live, "validation": checks, "status": "LIVE-ELIGIBLE" if live else "PAPER ONLY",
                                   "evidence": v.get("evidence")},
            "capital_base_rs": round(equity), "capital_source": risk.get("capital_source"), "streak_risk_remaining_rs": risk.get("streak_risk_remaining_rs"), "streak_risk_used_pct": risk.get("streak_used_pct"),
            "risk_per_trade_pct": risk.get("risk_per_trade_pct"), "recommended_lots": lots,
            "legs": [{"action": "BUY" if l["side"] == "B" else "SELL", "instrument": f"NIFTY {int(l['strike'])} {l['kind']}", "expiry": sel["expiry"],
                      "qty": lots * STR.LOT, "entry_price": l["px"], "cost_rs": round((1 if l["side"] == "B" else -1) * l["px"] * STR.LOT * max(lots, 1))} for l in c["legs"]],
            "total_net_debit_rs": round(c["net_debit_rs"] * max(lots, 1)), "net_debit_per_unit": c["net_debit"],
            "expected_target_exit": {"structure_value": c["target_exit"], "nifty_level": round(S + (side or 1) * sig, 1), "gain_rs": round(gain)},
            "downside_stop_loss": {"structure_value": c["stop_exit"], "nifty_level": round(S - side * 0.5 * sig, 1) if c["bias"] else None,
                                   "loss_rs": round(c["loss_at_stop_rs"] * max(lots, 1)), "rule": "50% of the adverse expected move"},
            "breakevens_at_expiry": {"downside": min(c["breakevens"]) if c["breakevens"] else None, "upside": max(c["breakevens"]) if len(c["breakevens"]) > 1 else None},
            "expectancy_rs_per_lot": c["ev_rs"], "min_capital_one_lot_rs": c["min_capital_one_lot_rs"],
            "pnl_milestone": {"cumulative_rs": round(cum), "target_rs": TARGET_PNL, "progress_pct": round(100 * cum / TARGET_PNL, 1), "next_milestone_rs": nxt,
                              "wins_like_this_to_target": math.ceil(max(0.0, TARGET_PNL - cum) / gain) if gain > 0 else None},
            "rejected": sel["rejected"], "note": sel.get("why"), "rationale": rat, "layers": layers, "paper_only": True}
