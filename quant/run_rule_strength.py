"""Can your rule be made to pay by asking more of it? Stricter versions of it, and longer holds, on 2023-2026 real data.

quant/run_rule_structures.py showed the rule's side wins about 6.7 NIFTY points a trade, less than a round trip costs on any instrument
(about 8.7 points on a future, more on an option or a spread). So this asks: do stricter thresholds (more of NIFTY's weight rising, more
of the 10 heaviest, stronger option flow) pick out bigger moves, and does holding longer (to 15:25, to the next morning, to the next
close) let the move outgrow the costs?

Every version is scored on the first signal of each day (one trade a day), on NIFTY's move in points and on the at-the-money option at
real prices. Thresholds and holds are chosen on 2023-24 and judged on 2025-26, which they never saw. Many versions are tried, so the
best of them on 2023-24 is expected to look better there than it is: the 2025-26 column is the one to read.

    python quant/run_rule_strength.py <nifty 1-minute db dir> <stock npz dir> <dir of options/NIFTY/*.parquet> [cache.pkl]"""
from __future__ import annotations

import itertools
import json
import os
import pickle
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
import flow_agent as FA                  # noqa: E402
import run_rule_replay as RR             # noqa: E402
import run_rule_structures as RS         # noqa: E402
from run_open_close import load_days     # noqa: E402

OUT = ROOT / "quant" / "results" / "rule_strength.json"
PAGE = ROOT / "docs" / "models" / "rule_strength.json"
SPLIT, LOT = RR.SPLIT, RR.LOT
GRID = {"w": (60, 65, 70, 75, 80), "top": (6, 7, 8, 9), "flow": (0.2, 0.3, 0.4, 0.5), "start": (30, 75, 135)}    # start: 09:45, 10:30, 11:30
HOLDS = ("1525", "next_0920", "next_1525")


def build(db: str, npz_dir: str, opt_dir: str, cache: str | None) -> list[dict]:
    """Per day: the minute series the rule reads, NIFTY, the next day's NIFTY, and at-the-money option closes."""
    if cache and os.path.exists(cache):
        return pickle.load(open(cache, "rb"))
    nd = {d: a for d, a in load_days(db) if d >= RR.FROM}
    S = RR.load_stocks(npz_dir)
    OPT, expiries = RR.load_options(opt_dir, set(nd))
    ds = sorted(nd)
    nxt = {d: ds[i + 1] for i, d in enumerate(ds[:-1])}
    rows = []
    for d in ds:
        if d in expiries or d not in OPT or d not in nxt:
            continue
        spot = nd[d][:, 3]
        b = RR.breadth_series(S, d)
        if b is None:
            continue
        fl = RR.flow_series(OPT[d], spot)
        lo, hi = np.nanmin(spot) - 100, np.nanmax(spot) + 100
        px = {f"{int(k)}{t}": v[0].astype(np.float32) for (k, t), v in ((k, v) for k, v in OPT[d].items() if isinstance(k, tuple)) if lo <= k <= hi}
        n = nd[nxt[d]][:, 3]
        rows.append({"day": d, "next": nxt[d], "exp": OPT[d]["exp"], "wu": b[0], "wd": b[1], "tu": b[2], "td": b[3], "fl": fl.astype(np.float32),
                     "spot": spot.astype(np.float32), "n0920": float(n[5]), "n1525": float(n[370]), "px": px})
    if cache:
        pickle.dump(rows, open(cache, "wb"))
    return rows


def first_signal(r: dict, w: float, top: int, flow: float, start: int) -> tuple[int, int] | None:
    spot = r["spot"].astype(float)
    m15 = np.full(375, np.nan)
    m15[15:] = (spot[15:] / spot[:-15] - 1) * 100
    up = (r["wu"] >= w) & (r["tu"] >= top) & (r["fl"] >= flow) & (m15 > -FA.M15_MAX_AGAINST)
    dn = (r["wd"] >= w) & (r["td"] >= top) & (r["fl"] <= -flow) & (m15 < FA.M15_MAX_AGAINST)
    for m in range(start, RR.E_TO + 1):
        if up[m]:
            return m, 1
        if dn[m]:
            return m, -1
    return None


def outcome(r: dict, m: int, side: int, hold: str) -> dict:
    s0 = float(r["spot"][m])
    s1 = {"1525": float(r["spot"][RR.OUT_M]), "next_0920": r["n0920"], "next_1525": r["n1525"]}[hold]
    pts = (s1 - s0) * side
    bv, sv = (s0, s1) if side > 0 else (s1, s0)
    fut = (pts - 2 * RS.FUT_SLIP) * LOT - RS.fut_charges(bv * LOT, sv * LOT)
    opt = None
    if hold == "1525":
        k = int(round(s0 / 50) * 50)
        p = r["px"].get(f"{k}{'CE' if side > 0 else 'PE'}")
        if p is not None and p[m] > 1 and np.isfinite(p[RR.OUT_M]):
            opt = RS.long_leg(np.array([float(p[m]), float(p[RR.OUT_M])]), 0, 1)
    return {"pts": pts, "fut": fut, "opt": opt}


def score(rows: list[dict], p: tuple, hold: str) -> dict:
    out = {"tr": [], "te": []}
    for r in rows:
        fs = first_signal(r, *p)
        if fs is None:
            continue
        o = outcome(r, fs[0], fs[1], hold)
        out["tr" if r["day"] < SPLIT else "te"].append({**o, "day": r["day"]})
    res = {}
    for k, xs in out.items():
        pts = np.array([x["pts"] for x in xs])
        fut = np.array([x["fut"] for x in xs])
        opt = np.array([x["opt"] for x in xs if x["opt"] is not None])
        res[k] = {"n": len(xs), "right_pct": round(float((pts > 0).mean() * 100), 1) if len(xs) else None,
                  "avg_pts": round(float(pts.mean()), 2) if len(xs) else None,
                  "fut_avg_rs": round(float(fut.mean()), 1) if len(xs) else None,
                  "fut_t": round(float(fut.mean() / (fut.std(ddof=1) / np.sqrt(len(fut)))), 2) if len(fut) > 2 and fut.std() > 0 else None,
                  "opt_avg_rs": round(float(opt.mean()), 1) if len(opt) else None,
                  "by_year_pts": {y: round(float(np.mean([x["pts"] for x in xs if x["day"][:4] == y])), 1) for y in sorted({x["day"][:4] for x in xs})}}
    return res


def main(rows: list[dict]) -> dict:
    combos = list(itertools.product(GRID["w"], GRID["top"], GRID["flow"], GRID["start"]))
    table = []
    for hold in HOLDS:
        for p in combos:
            s = score(rows, p, hold)
            if s["tr"]["n"] >= 40:
                table.append({"w": p[0], "top": p[1], "flow": p[2], "start": RR.hm(p[3]), "hold": hold, **{f"{k}_{a}": v for a in ("tr", "te") for k, v in s[a].items()}})
    base = [t for t in table if (t["w"], t["top"], t["flow"], t["start"], t["hold"]) == (60, 6, 0.2, "09:45", "1525")][0]
    out = {"days": len(rows), "split": SPLIT, "versions_tried": len(table), "live_rule": base, "best_on_2023_24": {}}
    for hold in HOLDS:
        cand = [t for t in table if t["hold"] == hold and t["n_tr"] >= 60]
        b = max(cand, key=lambda t: t["fut_avg_rs_tr"])
        out["best_on_2023_24"][hold] = b
        te = [t["fut_avg_rs_te"] for t in cand if t["fut_avg_rs_te"] is not None]
        out.setdefault("share_of_versions_paying_on_2025_26", {})[hold] = round(float(np.mean(np.array(te) > 0) * 100), 1)
    out["table"] = table
    return out


if __name__ == "__main__":
    rows = build(*sys.argv[1:4], sys.argv[4] if len(sys.argv) > 4 else None)
    print("days", len(rows), flush=True)
    R = main(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(R))
    PAGE.write_text(json.dumps({k: v for k, v in R.items() if k != "table"}, indent=1))
    keys = ("n_tr", "right_pct_tr", "avg_pts_tr", "fut_avg_rs_tr", "n_te", "right_pct_te", "avg_pts_te", "fut_avg_rs_te", "fut_t_te", "opt_avg_rs_te", "by_year_pts_te")
    print("live rule:", {k: R["live_rule"][k] for k in keys})
    for h, b in R["best_on_2023_24"].items():
        print(h, {k: b[k] for k in ("w", "top", "flow", "start")}, {k: b[k] for k in keys})
    print("share of versions paying on 2025-26 (future):", R["share_of_versions_paying_on_2025_26"])
    T = R["table"]
    for h in HOLDS:
        tt = sorted([t for t in T if t["hold"] == h and t["n_te"] >= 30], key=lambda t: -t["right_pct_te"])[:3]
        print(" top hit on 2025-26 (hindsight, for reference)", h, [(t["w"], t["top"], t["flow"], t["start"], t["n_te"], t["right_pct_te"], t["avg_pts_te"]) for t in tt])
