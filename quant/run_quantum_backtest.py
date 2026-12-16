"""Walk-forward test of the quantum desk (backend/quantum.py) on NIFTY 2023-2026.

Each day at 10:00 the desk sees only the days before it, weights them against today, plays every plan on the weighted paths, and picks the
best. The pick is then played on what NIFTY actually did that day. Option prices are modelled (Black-Scholes, India VIX at the previous
close scaled by the desk's days-to-expiry factors, 0.4% + Rs 0.25 half spread, full charges), the same model as the straddle desk's own
backtest; real bids, asks and intraday changes in volatility differ. Weekly expiry: Thursday to Aug 2025, Tuesday from Sep 2025; on expiry
day the next week's (the desk never buys options that expire today). Exits by 15:40 (those options trade to 15:45 since 7 Dec 2026); the
bank ends at 15:29, so after it NIFTY is held still and a later exit earns only time decay.

    python quant/run_quantum_backtest.py <nifty 1-minute db dir>"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
import quantum as Q                       # noqa: E402
from run_open_close import load_days      # noqa: E402

OUT = ROOT / "quant" / "results" / "quantum_backtest.json"
PAGE = ROOT / "docs" / "models" / "quantum_record.json"
M0, LOT, FROM = 44, 65, "2023-01-01"      # decide after the 09:59 minute (10:00)
FIXED = (0.5, 0.35, None)                 # the straddle desk's fixed exits: +50%, -35%, out at the session's exit


def iv_mult(dte_days: int) -> float:
    return 0.85 if dte_days <= 4 else 0.92 if dte_days <= 7 else 1.0


def expiry_of(d: str) -> date:
    x = date.fromisoformat(d)
    wd = 3 if d < "2025-09-01" else 1
    e = x + timedelta(days=(wd - x.weekday()) % 7)
    return e + timedelta(days=7) if e == x else e


def mins_to(d: str, e: date, m: int) -> tuple[float, int]:
    x = date.fromisoformat(d)
    days = sum(1 for k in range(1, (e - x).days + 1) if (x + timedelta(days=k)).weekday() < 5)
    return (Q.DAY_MIN - (m + 1)) + Q.DAY_MIN * days, (e - x).days


def legs_for(spot: float, iv: float, mte: float, hs_frac: float = 0.004) -> list[dict]:
    atm = round(spot / 50) * 50
    out = []

    def leg(k, kind):
        mid = float(Q.bs(spot, k, mte, iv, kind))
        hs = hs_frac * mid + 0.25
        return {"strike": float(k), "kind": kind, "bid": mid - hs, "ask": mid + hs, "iv": iv, "key": None}
    for st in (0, 1, 2):
        for kind, sgn in (("CE", 1), ("PE", -1)):
            k = atm + sgn * st * 50
            out.append({"name": f"{kind}{'+' if st else ''}{st if st else ''}", "side": sgn, "legs": [leg(k, kind)]})
    out.append({"name": "straddle", "side": 0, "legs": [leg(atm, "CE"), leg(atm, "PE")]})
    return out


def realize(c: dict, plan: dict, actual: np.ndarray, spot: float, mte: float, end: int) -> float:
    """The plan on the day's real path (one row), held still after 15:29 to the exit."""
    if actual.shape[1] < end + 1:
        actual = np.concatenate([actual, np.repeat(actual[:, -1:], end + 1 - actual.shape[1], axis=1)], axis=1)
    T = mte - np.arange(1, actual.shape[1] + 1)
    V = sum(Q.bs(actual, g["strike"], T, g["iv"], g["kind"]) for g in c["legs"])
    ask = sum(g["ask"] for g in c["legs"])
    mid = sum((g["bid"] + g["ask"]) / 2 for g in c["legs"])
    hs = min(0.2, max(0.002, (ask - sum(g["bid"] for g in c["legs"])) / mid / 2))
    dip = plan.get("dip") or 0
    if dip:
        hit = (actual <= spot - dip) if c["side"] > 0 else (actual >= spot + dip)
        win = min(60, end)
        ok = hit[:, :win].any(axis=1)
        f = np.argmax(hit[:, :win], axis=1)
        e_at, epx = np.where(ok, f, -1), V[np.arange(1), np.where(ok, f, 0)] * (1 + hs)
    else:
        e_at, epx = np.zeros(1, int), np.full(1, ask)
    return float(Q.play(V, epx, e_at, end, LOT, len(c["legs"]), hs, plan["target"], plan["stop"], plan["hold"])[0])


def run(db: str) -> dict:
    B = Q.load_bank()
    days = {d: a for d, a in load_days(db)}
    pos = {d: i for i, d in enumerate(B["days"])}
    rows = []
    for d in B["days"]:
        if d < FROM or d not in days:
            continue
        i = pos[d]
        a = days[d]
        spot = float(a[M0, 3])
        r = B["r"][i]
        _, rng, rv = Q._so_far(r, M0)
        move = float(np.cumsum(r[: M0 + 1])[-1])
        f0 = np.array([B["vix_prev"][i], B["vix_open"][i] / B["vix_prev"][i] - 1, B["gap"][i], move, float(rng), float(rv)])
        e = expiry_of(d)
        mte, cal = mins_to(d, e, M0)
        iv = B["vix_prev"][i] / 100 * iv_mult(cal)
        C = legs_for(spot, iv, mte)
        ex_m = Q.exit_at(d, e.isoformat())
        R = Q.plan(B, f0, M0, spot, float(B["vix_open"][i]), C, mte, LOT, before=d, exit_m=ex_m)
        end = ex_m - (M0 + 1)
        actual = a[M0 + 1:, 3][None, :]
        byname = {c["name"]: c for c in C}
        best = R["plans"][0]
        stp = next(p for p in R["plans"] if p["side"] == 0)
        rec = {"day": d, "best": best["name"], "dip": best.get("dip"), "plan": [best["target"], best["stop"], best["hold"]], "ev": best["ev"], "check": R["check"], "p": best["p_profit"],
               "pnl": realize(byname[best["name"]], best, actual, spot, mte, end),
               "st_ev": stp["ev"], "st_plan": [stp["target"], stp["stop"], stp["hold"]], "st_pnl": realize(byname["straddle"], stp, actual, spot, mte, end),
               "st_fixed": realize(byname["straddle"], {"target": FIXED[0], "stop": FIXED[1], "hold": FIXED[2]}, actual, spot, mte, end),
               "close_band": R["close"], "close": float(a[-1, 3])}
        rows.append(rec)
    return summarise(rows)


def _s(x):
    x = np.asarray(x, dtype=float)
    return {"n": int(len(x)), "avg_rs": round(float(x.mean()), 1) if len(x) else None, "total_rs": round(float(x.sum())), "win_pct": round(float((x > 0).mean() * 100), 1) if len(x) else None}


def summarise(rows: list[dict]) -> dict:
    yrs = sorted({r["day"][:4] for r in rows})
    trade = [r for r in rows if r["ev"] > 0]
    buy = [r for r in rows if r["ev"] > 0 and r["check"] > 0]          # the live desk's BUY: also positive when picked on one half of the past days and scored on the other
    cal = []
    for lo, hi in ((0, 0.3), (0.3, 0.4), (0.4, 0.5), (0.5, 0.6), (0.6, 1.01)):
        g = [r for r in rows if lo <= r["p"] < hi and r["pnl"] != 0]
        if g:
            cal.append({"predicted": f"{lo:.0%}-{min(hi, 1):.0%}", "n": len(g), "predicted_avg": round(float(np.mean([r["p"] for r in g])) * 100, 1),
                        "won_pct": round(float(np.mean([r["pnl"] > 0 for r in g])) * 100, 1)})
    inside = np.mean([r["close_band"][0] <= r["close"] <= r["close_band"][2] for r in rows]) * 100
    return {"period": [rows[0]["day"], rows[-1]["day"]], "days": len(rows), "decide_at": "10:00",
            "best_plan_every_day": {**_s([r["pnl"] for r in rows]), "predicted_avg_rs": round(float(np.mean([r["ev"] for r in rows])), 1),
                                    "by_year": {y: _s([r["pnl"] for r in rows if r["day"][:4] == y]) for y in yrs}},
            "only_when_ev_positive": {**_s([r["pnl"] for r in trade]), "days_pct": round(len(trade) / len(rows) * 100, 1),
                                      "predicted_avg_rs": round(float(np.mean([r["ev"] for r in trade])), 1) if trade else None,
                                      "by_year": {y: _s([r["pnl"] for r in trade if r["day"][:4] == y]) for y in yrs}},
            "buy_signal": {**_s([r["pnl"] for r in buy]), "days_pct": round(len(buy) / len(rows) * 100, 1),
                           "predicted_avg_rs": round(float(np.mean([r["check"] for r in buy])), 1) if buy else None,
                           "by_year": {y: _s([r["pnl"] for r in buy if r["day"][:4] == y]) for y in yrs}},
            "straddle_quantum_exits": {**_s([r["st_pnl"] for r in rows]), "predicted_avg_rs": round(float(np.mean([r["st_ev"] for r in rows])), 1),
                                       "by_year": {y: _s([r["st_pnl"] for r in rows if r["day"][:4] == y]) for y in yrs}},
            "straddle_fixed_exits": {**_s([r["st_fixed"] for r in rows]), "by_year": {y: _s([r["st_fixed"] for r in rows if r["day"][:4] == y]) for y in yrs}},
            "calibration": cal, "close_inside_80pct_band_pct": round(float(inside), 1),
            "picks": {k: int(v) for k, v in zip(*np.unique([r["best"] for r in rows], return_counts=True))},
            "rows": rows}


if __name__ == "__main__":
    R = run(sys.argv[1])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(R, indent=1))
    PAGE.write_text(json.dumps({k: v for k, v in R.items() if k != "rows"}, indent=1))
    print(json.dumps({k: v for k, v in R.items() if k not in ("rows",)}, indent=1))
