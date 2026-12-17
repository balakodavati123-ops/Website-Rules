"""The corrected quantum desk: learn from what REAL options paid on the past days most like today, not from a price model.

The model desk (backend/quantum.py) simulates option prices on past NIFTY paths. Tested on real option prices (run_quantum_real.py), its
expected results did not line up with what the options really paid. This desk keeps the same "days like today" weighting but replaces the
simulation with the record:

- for every day from 2023 with real one-minute option prices (Hugging Face thetrademarkk/india-index-options-1m, CC BY-NC 4.0), every
  plan (call or put at the money or 1-2 strikes out, or the straddle; buy at 10:00 or on a 20/40-point pullback; target, stop, time limit)
  is played on that day's REAL option prices, with a half spread of 0.4% + Rs 0.25 and full charges;
- on each test day the desk weights only EARLIER days by how much they look like today at 10:00 (India VIX, its change, the gap, the
  move, range and speed so far), averages each plan's real results over them, and takes the best plan if it is positive on average and
  also when picked on one half of those days and scored on the other;
- the pick is then scored on the test day's real prices.

    python quant/run_quantum_learned.py <nifty 1-minute db dir> <dir of options/NIFTY/*.parquet>"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
import quantum as Q                                                       # noqa: E402
from run_open_close import load_days                                      # noqa: E402
from run_quantum_real import LAST_M, LOT, M0, candidates, load_real, mins_to   # noqa: E402

OUT = ROOT / "quant" / "results" / "quantum_learned.json"
PAGE = ROOT / "docs" / "models" / "quantum_learned_record.json"
NAMES = ["CE", "PE", "CE+1", "PE+1", "CE+2", "PE+2", "straddle"]
PLANS = [(t, s, h) for t in Q.TARGETS for s in Q.STOPS for h in Q.HOLDS]
MIN_PAST, MIN_KEEP = 120, 60                                              # past days with real prices needed before it may pick


def day_grid(C: list[dict], sp: np.ndarray, spot: float, end: int) -> np.ndarray:
    """Real rupee result of every (candidate, dip, target, stop, hold) on this day: array len(NAMES) x len(DIPS) x len(PLANS), NaN if missing."""
    g = np.full((len(NAMES), len(Q.DIPS), len(PLANS)), np.nan)
    by = {c["name"]: c for c in C}
    for a, nm in enumerate(NAMES):
        c = by.get(nm)
        if not c:
            continue
        V = sum(x["series"][M0 + 1: M0 + 2 + end] for x in c["legs"])[None, :]
        mid = sum((x["bid"] + x["ask"]) / 2 for x in c["legs"])
        hs = min(0.2, max(0.002, sum(x["ask"] - x["bid"] for x in c["legs"]) / mid / 2))
        for b, dip in enumerate(Q.DIPS):
            if dip and not c["side"]:
                continue
            if dip:
                hit = (sp <= spot - dip) if c["side"] > 0 else (sp >= spot + dip)
                ok = hit[:60].any()
                f = int(np.argmax(hit[:60]))
                e_at, epx = np.array([f if ok else -1]), np.array([V[0, f if ok else 0] * (1 + hs)])
            else:
                e_at, epx = np.zeros(1, int), np.array([sum(x["ask"] for x in c["legs"])])
            O = Q.outcomes(V, epx, e_at, end, LOT, len(c["legs"]), hs)
            g[a, b] = O["pnl"][:, 0]
    return g


def wavg(G: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Weighted average over past days (axis 0), ignoring missing values."""
    ok = ~np.isnan(G)
    num = np.tensordot(w, np.nan_to_num(G), axes=1)
    den = np.tensordot(w, ok.astype(float), axes=1)
    return np.where(den > 0.5, num / np.maximum(den, 1e-12), np.nan)


def pick(G: np.ndarray, w: np.ndarray) -> tuple[tuple, float, float]:
    """(index of the best plan, its weighted average, its honest check: picked on one half of the days, scored on the other)."""
    ev = wavg(G, w)
    ev = np.where(np.isnan(ev), -1e18, ev)
    j = np.unravel_index(int(np.argmax(ev)), ev.shape)
    wa, wb = Q.halves(w)
    ea, eb = wavg(G, wa), wavg(G, wb)
    ea, eb = np.where(np.isnan(ea), -1e18, ea), np.where(np.isnan(eb), -1e18, eb)
    ja, jb = np.unravel_index(int(np.argmax(ea)), ea.shape), np.unravel_index(int(np.argmax(eb)), eb.shape)
    return j, float(ev[j]), (float(eb[ja]) + float(ea[jb])) / 2


def run(db: str, opt_dir: str) -> dict:
    B = Q.load_bank()
    days = {d: a for d, a in load_days(db)}
    pos = {d: i for i, d in enumerate(B["days"])}
    todo = [d for d in B["days"] if d >= "2023-01-01" and d in days]
    real = load_real(opt_dir, {d: float(days[d][M0, 3]) for d in todo})
    end = LAST_M - (M0 + 1)
    grid, feat, order = {}, {}, []
    for d in todo:
        if d not in real:
            continue
        a, R0 = days[d], real[d]
        spot = float(a[M0, 3])
        C = candidates(R0["px"], spot, mins_to(d, R0["exp"], M0))
        if len(C) < 5:
            continue
        grid[d] = day_grid(C, a[M0 + 1:, 3], spot, end)
        i = pos[d]
        r = B["r"][i]
        _, rng, rv = Q._so_far(r, M0)
        feat[d] = np.array([B["vix_prev"][i], B["vix_open"][i] / B["vix_prev"][i] - 1, B["gap"][i], float(np.cumsum(r[: M0 + 1])[-1]), float(rng), float(rv)])
        order.append(d)
    print("days with real prices:", len(order), flush=True)
    rows = []
    for n, d in enumerate(order):
        past = order[:n]
        if len(past) < MIN_PAST:
            continue
        idx, w = Q.weights(B, feat[d], M0, before=d)
        bd = [str(B["days"][k]) for k in idx]
        keep = [(k, x) for k, x in zip(bd, w) if k in grid]
        if len(keep) < MIN_KEEP:
            continue
        G = np.stack([grid[k] for k, _ in keep])
        wk = np.array([x for _, x in keep])
        wk = wk / wk.sum()
        j, ev, chk = pick(G, wk)
        jj, ev_all, _ = pick(np.stack([grid[k] for k in past]), np.full(len(past), 1 / len(past)))   # no weighting: the best plan on all past days
        real_ = float(grid[d][j]) if not np.isnan(grid[d][j]) and grid[d][j] != 0 else None     # None: no fill (the pullback never came)
        rows.append({"day": str(d), "pick": [NAMES[j[0]], Q.DIPS[j[1]], *PLANS[j[2]]], "ev": round(ev, 1), "check": round(chk, 1), "real": real_,
                     "pick_all": [NAMES[jj[0]], Q.DIPS[jj[1]], *PLANS[jj[2]]], "ev_all": round(ev_all, 1),
                     "real_all": float(grid[d][jj]) if not np.isnan(grid[d][jj]) and grid[d][jj] != 0 else None, "used": len(keep)})
        if n % 100 == 0:
            print(d, rows[-1], flush=True)
    return summarise(rows)


def _s(x):
    x = np.asarray([v for v in x if v is not None], dtype=float)
    return {"n": int(len(x)), "avg_rs": round(float(x.mean()), 1) if len(x) else None, "total_rs": round(float(x.sum())) if len(x) else 0,
            "win_pct": round(float((x > 0).mean() * 100), 1) if len(x) else None}


def summarise(rows: list[dict]) -> dict:
    yrs = sorted({r["day"][:4] for r in rows})
    buy = [r for r in rows if r["ev"] > 0 and r["check"] > 0]
    out = {"period": [rows[0]["day"], rows[-1]["day"]], "days": len(rows), "decide_at": "10:00", "exit": "plan's own, or 15:29",
           "source": "Hugging Face thetrademarkk/india-index-options-1m (CC BY-NC 4.0), real 1-minute option prices",
           "buy_signal": {**_s([r["real"] for r in buy]), "days_pct": round(len(buy) / len(rows) * 100, 1), "not_filled": sum(r["real"] is None for r in buy),
                          "predicted_avg_rs": round(float(np.mean([r["check"] for r in buy])), 1) if buy else None,
                          "by_year": {y: _s([r["real"] for r in buy if r["day"][:4] == y]) for y in yrs}},
           "best_plan_every_day": {**_s([r["real"] for r in rows]), "by_year": {y: _s([r["real"] for r in rows if r["day"][:4] == y]) for y in yrs}},
           "best_plan_all_past_days": {**_s([r["real_all"] for r in rows]), "by_year": {y: _s([r["real_all"] for r in rows if r["day"][:4] == y]) for y in yrs}},
           "picks": {k: int(v) for k, v in zip(*np.unique([r["pick"][0] for r in rows], return_counts=True))},
           "buy_picks": {k: int(v) for k, v in zip(*np.unique([r["pick"][0] for r in buy], return_counts=True))} if buy else {},
           "rows": rows}
    return out


if __name__ == "__main__":
    R = run(sys.argv[1], sys.argv[2])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(R))
    PAGE.write_text(json.dumps({k: v for k, v in R.items() if k != "rows"}, indent=1))
    print(json.dumps({k: v for k, v in R.items() if k != "rows"}, indent=1))
