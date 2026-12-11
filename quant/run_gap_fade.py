"""Can you trade the opening gap reversal? Measured on every 1-minute NIFTY candle since January 2022.

    python quant/run_gap_fade.py DB_DIR          (DB_DIR holds nifty50_1m_YYYY.bin.gz from the `charts` branch)

The open/close study found that the first 30 minutes reverse the opening gap about 55% of the time. This asks whether a trader can
catch that reversal: after a gap of at least 0.2/0.4/0.6%, bet against the gap from a time you could really be filled (09:17 or 09:20,
the close of that minute) to 09:30, 09:45 or 10:15, with and without a 40-point stop, with and without "only if the price already
points against the gap at entry". Rules are picked on 2022-2024 and checked once on 2025-2026. Results are in NIFTY points per trade
(an at-the-money option moves about half of that, before about Rs 150-250 a lot of spread and charges). Writes quant/results/gap_fade.json.
Research only; nothing here places an order.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_open_close import IST, load_days      # noqa: E402

OUT = Path(__file__).resolve().parent / "results" / "gap_fade.json"
SPLIT = "2025-01-01"
ENTRIES = {"09:17": 2, "09:20": 5}             # minute index: 0 = the 09:15 candle; we enter at that minute's close
EXITS = {"09:30": 15, "09:45": 30, "10:15": 60}


def trades(rows: list[dict], thr: float, ent: int, ex: int, stop: float | None, confirm: bool) -> np.ndarray:
    out = []
    for r in rows:
        if abs(r["gap"]) < thr:
            continue
        s, a = -np.sign(r["gap"]), r["a"]           # +1 = bet on up (a call) after a gap down
        if confirm and s * (a[ent, 3] - r["o"]) <= 0:
            continue
        px, res = a[ent, 3], s * (a[ex, 3] - a[ent, 3])
        if stop:
            for m in range(ent + 1, ex + 1):
                if (a[m, 2] - px if s > 0 else px - a[m, 1]) <= -stop:
                    res = -stop
                    break
        out.append(res)
    return np.array(out)


def summary(x: np.ndarray) -> dict | None:
    if not len(x):
        return None
    return {"trades": int(len(x)), "won_pct": round(float((x > 0).mean() * 100), 1), "mean_pts": round(float(x.mean()), 1),
            "median_pts": round(float(np.median(x)), 1)}


def study(D: list) -> dict:
    rows, pc = [], None
    for d, a in D:
        if pc:
            rows.append({"d": d, "a": a, "o": float(a[0, 0]), "gap": float((a[0, 0] - pc) / pc * 100)})
        pc = float(a[-1, 3])
    pick, check = [r for r in rows if r["d"] < SPLIT], [r for r in rows if r["d"] >= SPLIT]
    # where the reversal happens: in the opening print's first minute, or later when you could be filled?
    where = {}
    for thr in (0.2, 0.4):
        x = np.array([(-np.sign(r["gap"]) * (r["a"][30, 3] - r["o"]) > 0, -np.sign(r["gap"]) * (r["a"][1, 3] - r["o"]),
                       -np.sign(r["gap"]) * (r["a"][30, 3] - r["a"][1, 3])) for r in rows if abs(r["gap"]) >= thr], dtype=float)
        where[f"gap_{thr}"] = {"days": int(len(x)), "fade_open_to_0945_pct": round(float(x[:, 0].mean() * 100), 1),
                               "mean_pts_open_to_0916": round(float(x[:, 1].mean()), 1), "mean_pts_0916_to_0945": round(float(x[:, 2].mean()), 1)}
    cells = []
    for thr in (0.2, 0.4, 0.6):
        for en, ei in ENTRIES.items():
            for xn, xi in EXITS.items():
                for stop in (None, 40.0):
                    for conf in (False, True):
                        a, b = summary(trades(pick, thr, ei, xi, stop, conf)), summary(trades(check, thr, ei, xi, stop, conf))
                        cells.append({"gap_min_pct": thr, "entry": en, "exit": xn, "stop_pts": stop, "confirm": conf, "pick_2022_24": a, "check_2025_26": b})
    good = [c for c in cells if c["pick_2022_24"] and c["pick_2022_24"]["trades"] >= 60 and c["pick_2022_24"]["mean_pts"] >= 6]
    best = max(cells, key=lambda c: (c["pick_2022_24"] or {}).get("mean_pts", -99))
    return {"generated": datetime.now(IST).isoformat(timespec="seconds"), "sessions": len(rows), "period": [rows[0]["d"], rows[-1]["d"]],
            "split": SPLIT, "where_the_reversal_happens": where, "best_on_2022_24": best, "rules_clearing_6_pts_on_2022_24": len(good),
            "verdict": ("No tradeable edge: the reversal happens mostly in the first minute after the open, before a fill. From 09:17 or 09:20 "
                        "the bet against the gap wins about half the time and averages a few NIFTY points, less than an option's spread and "
                        "charges. Not added to the desk.") if not good else "Some rules clear 6 points on 2022-24: check them on 2025-26.",
            "cells": cells}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    R = study(load_days(sys.argv[1]))
    OUT.write_text(json.dumps(R, indent=1))
    print(json.dumps({k: R[k] for k in ("sessions", "period", "where_the_reversal_happens", "best_on_2022_24", "rules_clearing_6_pts_on_2022_24", "verdict")}, indent=1))
