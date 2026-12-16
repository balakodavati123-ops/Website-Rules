"""Walk-forward test of the quantum desk's pre-open plan (backend/preopen_q.py) on NIFTY 2023-2026.

Each morning the desk sees only the days before it and plans one option bought at 09:20, with its target, stop and exit time. The plan is
taken only if NIFTY at 09:20 is inside the range the plan needs, then played on what NIFTY actually did. Two mornings are tested:
- "auction": the open is known before 09:15 (NSE's pre-open auction at 09:08 sets it), as the 09:09 plan has it;
- "no gap": the open is taken as yesterday's close, as a plan made with no read on the gap would have it. The 08:45 plan uses the
  world-markets model, which explains about an eighth of NIFTY's daily moves, so it sits between the two, nearer this one.
Option prices are modelled (Black-Scholes on India VIX at yesterday's close scaled for days to expiry, 0.4% + Rs 0.25 half spread, full
charges), the same model as the quantum desk's own backtest. The bank ends at 15:29: after it the test holds NIFTY still, so an exit after
15:29 earns only time decay. Weekly expiry Thursday to Aug 2025, Tuesday from Sep 2025; on expiry day next week's options.

    python quant/run_quantum_preopen.py <nifty 1-minute db dir>"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
import preopen_q as PO                    # noqa: E402
import quantum as Q                       # noqa: E402
from run_open_close import load_days      # noqa: E402
from run_quantum_backtest import expiry_of  # noqa: E402

OUT = ROOT / "quant" / "results" / "quantum_preopen.json"
PAGE = ROOT / "docs" / "models" / "quantum_preopen_record.json"
LOT, FROM = 65, "2023-01-01"


def realize(p: dict, actual: np.ndarray, day: str, expiry: str) -> float:
    """The plan on the day's real one-minute closes (09:15 .. 15:29, then held still to the exit)."""
    ex_m = Q.exit_at(day, expiry)
    a = np.concatenate([actual, np.repeat(actual[-1:], max(0, ex_m + 1 - len(actual)))])[None, :]
    T = PO.mins_to(day, expiry) - np.arange(1, a.shape[1] + 1)
    V = sum(Q.bs(a, g["strike"], T, p["iv"], g["kind"]) for g in p["legs"])
    epx = V[:, PO.ENTRY_M] * (1 + p["hs"])
    return float(Q.play(V, epx, np.full(1, PO.ENTRY_M), min(ex_m, a.shape[1] - 1), LOT, len(p["legs"]), p["hs"], p["target"], p["stop"], p["hold"])[0])


def run(db: str) -> dict:
    B = Q.load_bank()
    days = dict(load_days(db))
    names = list(B["days"])
    pm = PO.prev_moves(B)
    rows = []
    for i, d in enumerate(names):
        if d < FROM or d not in days or i == 0 or names[i - 1] not in days:
            continue
        a, prev = days[d], days[names[i - 1]]
        pc, op, act = float(prev[-1, 3]), float(a[0, 0]), a[:, 3].astype(float)
        e = expiry_of(d).isoformat()
        for mode, open_est in (("auction", op), ("no_gap", pc)):
            R = PO.plan(B, d, pc, open_est, float(B["vix_prev"][i]), float(pm[i]), e, LOT, before=d)
            best = next(p for p in R["plans"] if p["name"] == R["top"])        # the best call or put
            inside = R["band_920"][0] <= act[PO.ENTRY_M] <= R["band_920"][1]
            stp = next(p for p in R["plans"] if p["side"] == 0)
            rows.append({"day": d, "mode": mode, "verdict": R["verdict"], "best": best["name"], "side": best["side"], "plan": [best["target"], best["stop"], best["hold"]],
                         "ev": best["ev"], "check": best["ev_check"], "p": best["p_profit"], "inside": bool(inside), "pnl": realize(best, act, d, e),
                         "st_pnl": realize(stp, act, d, e), "band": R["band_920"], "at920": round(float(act[PO.ENTRY_M]), 1),
                         "close_band": R["close"], "close": float(act[-1])})
        if len(rows) % 100 == 0:
            print(d, len(rows), flush=True)
    return summarise(rows)


def _s(x):
    x = np.asarray(x, dtype=float)
    return {"n": int(len(x)), "avg_rs": round(float(x.mean()), 1) if len(x) else None, "total_rs": round(float(x.sum())) if len(x) else 0,
            "win_pct": round(float((x > 0).mean() * 100), 1) if len(x) else None}


def summarise(rows: list[dict]) -> dict:
    out = {"period": [rows[0]["day"], rows[-1]["day"]], "entry": "09:20", "exit": "target, stop, time, or 15:40 (15:15 on an expiring option)"}
    for mode in ("auction", "no_gap"):
        R = [r for r in rows if r["mode"] == mode]
        yrs = sorted({r["day"][:4] for r in R})
        buy = [r for r in R if r["verdict"] == "BUY" and r["inside"]]
        buy_all = [r for r in R if r["verdict"] == "BUY"]
        pos = [r for r in R if r["ev"] > 0 and r["inside"]]
        cal = []
        for lo, hi in ((0, 0.3), (0.3, 0.4), (0.4, 0.5), (0.5, 1.01)):
            g = [r for r in R if lo <= r["p"] < hi and r["inside"]]
            if g:
                cal.append({"predicted": f"{lo:.0%}-{min(hi, 1):.0%}", "n": len(g), "won_pct": round(float(np.mean([r["pnl"] > 0 for r in g])) * 100, 1)})
        out[mode] = {"days": len(R),
                     "buy_signal": {**_s([r["pnl"] for r in buy]), "days_pct": round(len(buy) / len(R) * 100, 1),
                                    "predicted_avg_rs": round(float(np.mean([r["check"] for r in buy])), 1) if buy else None,
                                    "called_off_at_920": len(buy_all) - len(buy), "by_year": {y: _s([r["pnl"] for r in buy if r["day"][:4] == y]) for y in yrs},
                                    "calls": sum(r["side"] > 0 for r in buy), "puts": sum(r["side"] < 0 for r in buy), "straddles": sum(r["side"] == 0 for r in buy)},
                     "only_when_ev_positive": {**_s([r["pnl"] for r in pos]), "days_pct": round(len(pos) / len(R) * 100, 1)},
                     "best_plan_every_day": {**_s([r["pnl"] for r in R if r["inside"]]), "predicted_avg_rs": round(float(np.mean([r["ev"] for r in R])), 1)},
                     "straddle_at_920_every_day": _s([r["st_pnl"] for r in R if r["inside"]]),
                     "inside_920_band_pct": round(float(np.mean([r["inside"] for r in R])) * 100, 1),
                     "close_inside_80pct_band_pct": round(float(np.mean([r["close_band"][0] <= r["close"] <= r["close_band"][2] for r in R])) * 100, 1),
                     "calibration": cal}
    out["rows"] = rows
    return out


if __name__ == "__main__":
    R = run(sys.argv[1])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(R, indent=1))
    PAGE.write_text(json.dumps({k: v for k, v in R.items() if k != "rows"}, indent=1))
    print(json.dumps({k: v for k, v in R.items() if k != "rows"}, indent=1))
