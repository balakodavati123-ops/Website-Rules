"""The quantum desk before the open: the day's trade worked out before 09:15, from where NIFTY is expected to open.

Twice a morning (backend/engine.py): about 08:45 from world markets (the pre-open model), and about 09:09 from NSE's pre-open auction,
which sets the actual opening price. Each past session since 2022 (docs/models/qbank.npz) is one possible day, weighted by how much its
morning looked like today's: India VIX at yesterday's close, the gap at the open, and yesterday's move. Every path is replayed from the
expected open. Calls and puts around it, and the straddle, are bought at 09:20 on every path at a modelled price, and every target, stop
and holding time is played to its end (15:40, or 15:15 on an option expiring today) with full charges.

The answer: BUY a named option at 09:20 if NIFTY is inside the range it reaches at 09:20 on 8 in 10 of those days, with its target, stop
and exit time; else no trade before the live desk starts at 09:20. The plan says BUY only when it also makes money on the half of the
past days it was not picked from. At 09:20 the engine confirms it at the live price or calls it off. Nothing here orders anything."""
from __future__ import annotations

import math
from datetime import date

import numpy as np

import quantum as Q

ENTRY_M = 4                       # buy at 09:20 (after the 09:19 minute): the first five minutes' wide spreads are past
PRE_W = np.array([1.0, 1.5, 0.8])  # India VIX at yesterday's close, the gap at the open, yesterday's move


def prev_moves(B: dict) -> np.ndarray:
    """Each bank day's previous session close-to-close move (log): its gap plus its open-to-close; 0 for the first day."""
    oc = B["r"].sum(axis=1)
    out = np.zeros(len(oc))
    out[1:] = B["gap"][:-1] + oc[:-1]
    return out


def iv_mult(dte_days: int) -> float:
    """Near-expiry options trade below India VIX (the straddle backtest's factors)."""
    return 0.85 if dte_days <= 4 else 0.92 if dte_days <= 7 else 1.0


def weights(B: dict, f0: np.ndarray, before: str | None = None, keep: int = Q.KEEP) -> tuple[np.ndarray, np.ndarray]:
    """The past days most like this morning: a Gaussian kernel on India VIX, the gap and yesterday's move, as quantum.weights."""
    F = np.column_stack([B["vix_prev"], B["gap"], B.setdefault("prev_move", prev_moves(B))])
    ok = np.ones(len(F), bool) if before is None else B["days"] < before
    ok[0] = False
    idx = np.flatnonzero(ok)
    F = F[idx]
    sd = F.std(axis=0)
    sd[sd == 0] = 1
    d = np.sqrt((((F - f0) / sd) ** 2 * PRE_W).sum(axis=1))
    order = np.argsort(d)[:keep]
    h = max(d[order[min(99, len(order) - 1)]], 1e-6)
    w = np.exp(-0.5 * (d[order] / h) ** 2)
    return idx[order], w / w.sum()


def spread(mid: np.ndarray | float) -> np.ndarray | float:
    """Half the bid-ask spread as a fraction of the price: 0.4% + Rs 0.25 (as the quantum backtest)."""
    return np.minimum(0.2, (0.004 * np.asarray(mid) + 0.25) / np.maximum(np.asarray(mid), 1e-6))


def candidates(open_est: float, step: float = 50.0) -> list[dict]:
    atm = round(open_est / step) * step
    out = [{"name": f"{atm + s * k * step:.0f} {kind}", "side": s, "legs": [(atm + s * k * step, kind)]} for k in (0, 1, 2) for kind, s in (("CE", 1), ("PE", -1))]
    out.append({"name": f"{atm:.0f} straddle", "side": 0, "legs": [(atm, "CE"), (atm, "PE")]})
    return out


def mins_to(day: str, expiry: str) -> float:
    """Trading minutes from 09:15 on `day` to 15:30 on `expiry` (weekdays)."""
    return Q.mins_to(day, expiry, -1)


def plan(B: dict, day: str, prev_close: float, open_est: float, vix_prev: float, prev_move: float, expiry: str, lot: int = 65,
         before: str | None = None, iv: float | None = None) -> dict:
    """The pre-open read: past days, paths from the expected open, and every candidate's best 09:20 plan with the honest check."""
    gap = math.log(open_est / prev_close)
    idx, w = weights(B, np.array([vix_prev, gap, prev_move]), before)
    ex_m = Q.exit_at(day, expiry)
    P = Q.paths(B, idx, -1, open_est, vix_prev, upto=max(Q.BANK_END, ex_m))   # column j = NIFTY after minute j (0 = 09:15)
    end = min(ex_m, P.shape[1] - 1)
    mte = mins_to(day, expiry)
    T = mte - np.arange(1, P.shape[1] + 1)
    cal = (date.fromisoformat(expiry) - date.fromisoformat(day)).days
    vol = iv if iv else vix_prev / 100 * iv_mult(cal)
    wa, wb = Q.halves(w)
    e_at = np.full(len(P), ENTRY_M)
    at920 = P[:, ENTRY_M]
    res, pick_a, pick_b = [], (-1e18, 0.0), (-1e18, 0.0)
    for c in candidates(open_est):
        V = sum(Q.bs(P, k, T, vol, kind) for k, kind in c["legs"])
        mid0 = V[:, ENTRY_M]
        hs = spread(np.median(mid0) / len(c["legs"]))
        epx = mid0 * (1 + hs)
        O = Q.outcomes(V, epx, e_at, end, lot, len(c["legs"]), float(hs))
        ev_w, ev_a, ev_b = O["pnl"] @ w, O["pnl"] @ wa, O["pnl"] @ wb
        j, ja, jb = int(np.argmax(ev_w)), int(np.argmax(ev_a)), int(np.argmax(ev_b))
        chk = (float(ev_b[ja]) + float(ev_a[jb])) / 2                      # picked on one half of the past days, scored on the other
        pick_a, pick_b = max(pick_a, (float(ev_a[ja]), float(ev_b[ja]))), max(pick_b, (float(ev_b[jb]), float(ev_a[jb])))
        st = Q.stats(O, j, w)
        pay = float(np.sum(epx * w))
        res.append({"name": c["name"], "side": c["side"], "legs": [{"strike": k, "kind": kind, "expiry": expiry} for k, kind in c["legs"]],
                    "iv": round(vol, 4), "hs": round(float(hs), 4), "pay": round(pay, 2), **Q._round({**st, "ev_check": chk})})
    res.sort(key=lambda r: -r["ev"])
    check = round((pick_a[1] + pick_b[1]) / 2, 1)
    band = Q.wq(at920, w, (0.1, 0.9))
    real = P[:, : Q.BANK_END + 1]
    best = next(p for p in res if p["side"])                          # a call or a put (the straddle desk trades its own straddle at 10:00)
    buy = best["ev"] > 0 and best["ev_check"] > 0
    return {"ok": True, "day": day, "prev_close": round(prev_close, 2), "open_est": round(open_est, 2), "gap_pts": round(open_est - prev_close, 1),
            "vix_prev": round(vix_prev, 2), "expiry": expiry, "lot": lot, "exit_by": Q._hm(ex_m), "entry_at": Q._hm(ENTRY_M + 1),
            "band_920": [round(band[0]), round(band[1])], "close": [round(v, 1) for v in Q.wq(real[:, -1], w, (0.1, 0.5, 0.9))],
            "days_used": len(idx), "nearest": [str(B["days"][i]) for i in idx[:5]], "check": check, "plans": [_ticket(p, ex_m) for p in res],
            "verdict": "BUY" if buy else "WAIT", "best": best["name"] if buy else None, "top": best["name"]}


def gate(R: dict, rec: dict | None, mode: str) -> dict:
    """A pre-open BUY stands only if the same kind of plan made money in the walk-forward test (docs/models/quantum_preopen_record.json):
    otherwise the plan is shown as the day's map with no trade, and the reason. rec: the record file; mode: "auction" or "no_gap"."""
    if not R.get("ok") or R.get("verdict") != "BUY":
        return R
    b = ((rec or {}).get(mode) or {}).get("buy_signal") or {}
    if b.get("n") and (b.get("avg_rs") or 0) > 0:
        return R
    why = (f"tested on {b['n']} past days like this it lost (average -₹{abs(b['avg_rs']):,.0f} a lot, {b['win_pct']:.0f}% won)" if b.get("n")
           else "not tested yet")
    return {**R, "verdict": "WAIT", "best": None, "locked": R["best"], "lock_why": why}


def _ticket(p: dict, ex_m: int) -> dict:
    pay = p["pay"]
    tg = round(pay * (1 + p["target"]), 2) if p.get("target") else None
    sp = round(pay * (1 - p["stop"]), 2) if p.get("stop") else None
    ex = Q._hm(min(ENTRY_M + 1 + p["hold"], ex_m)) if p.get("hold") else Q._hm(ex_m)
    return {**p, "ticket": {"entry": {"how": "at", "at": Q._hm(ENTRY_M + 1), "pay": pay}, "target": {"px": tg}, "stop": {"px": sp}, "exit_by": ex,
                            "hold_min": p.get("hold")}}


def words(R: dict, source: str) -> tuple[str, str]:
    """The phone message: (title, body)."""
    if not R.get("ok"):
        return "", ""
    head = f"NIFTY {R['open_est']:,.0f} expected at the open ({source}) · yesterday {R['prev_close']:,.0f} ({R['gap_pts']:+,.0f})"
    if R.get("locked"):
        return ("PRE-OPEN MAP: no trade before 09:20 (quantum)",
                f"{head}\nAt 09:20, 8 in 10 such days: NIFTY {R['band_920'][0]:,}–{R['band_920'][1]:,}.\n"
                f"Close, 8 in 10 such days: {R['close'][0]:,.0f}–{R['close'][2]:,.0f}.\n"
                f"The model likes {R['locked']}, but {R['lock_why']}: not a trade.\nThe live desk and your rule take over at 09:20.")
    if R["verdict"] != "BUY":
        p = next(x for x in R["plans"] if x["name"] == R["top"])
        return ("PRE-OPEN: no trade before 09:20 (quantum)",
                f"{head}\nNo call or put bought at 09:20 makes money on both halves of the {R['days_used']} similar past days "
                f"(best: {p['name']}, average {'+' if p['ev'] >= 0 else '-'}₹{abs(p['ev']):,.0f}; on the other half {'+' if p['ev_check'] >= 0 else '-'}₹{abs(p['ev_check']):,.0f}).\n"
                f"Close, 8 in 10 such days: {R['close'][0]:,.0f}–{R['close'][2]:,.0f}.\nThe live desk starts at 09:20.")
    p = next(x for x in R["plans"] if x["name"] == R["best"])
    t = p["ticket"]
    kind = "CALL" if p["side"] > 0 else "PUT" if p["side"] < 0 else "STRADDLE"
    lines = [head,
             f"At {t['entry']['at']}, if NIFTY is {R['band_920'][0]:,}–{R['band_920'][1]:,}:",
             f"BUY NIFTY {p['name']} ({R['expiry'][5:]}), about ₹{t['entry']['pay']:.2f} (₹{t['entry']['pay'] * R['lot']:,.0f} a lot)",
             (f"Target +{p['target'] * 100:.0f}% ≈ ₹{t['target']['px']:.2f} · " if p.get("target") else "No target · ") +
             (f"Stop -{p['stop'] * 100:.0f}% ≈ ₹{t['stop']['px']:.2f} · " if p.get("stop") else "No stop · ") + f"Exit by {t['exit_by']}",
             f"{R['days_used']} similar past days: {p['p_profit'] * 100:.0f}% chance of profit, average {'+' if p['ev'] >= 0 else '-'}₹{abs(p['ev']):,.0f} a lot "
             f"({'+' if p['ev_check'] >= 0 else '-'}₹{abs(p['ev_check']):,.0f} on the days it was not picked from)",
             f"Close, 8 in 10 such days: {R['close'][0]:,.0f}–{R['close'][2]:,.0f}"]
    return f"PRE-OPEN PLAN · BUY {kind} {p['name']} at {t['entry']['at']} (quantum)", "\n".join(lines)


def confirm(R: dict | None, spot: float, rule_side: int) -> tuple[dict | None, str]:
    """At 09:20: the pre-open plan to take now, or why it is off. Returns (plan or None, reason)."""
    if not R or not R.get("ok") or R.get("verdict") != "BUY":
        return None, "no pre-open plan"
    p = next((x for x in R["plans"] if x["name"] == R["best"]), None)
    if not p:
        return None, "no pre-open plan"
    lo, hi = R["band_920"]
    if not (lo <= spot <= hi):
        return None, f"NIFTY is {spot:,.0f} at 09:20, outside the {lo:,}–{hi:,} the plan needs"
    if rule_side and p["side"] and p["side"] != rule_side:
        return None, f"your rule says {'UP' if rule_side > 0 else 'DOWN'}"
    return p, "confirmed"
