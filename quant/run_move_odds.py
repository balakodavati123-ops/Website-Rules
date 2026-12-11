"""How often does NIFTY move 25, 50, 100 ... points your way? Measured on every 1-minute NIFTY candle since January 2022.

    python quant/run_move_odds.py DB_DIR          (DB_DIR holds nifty50_1m_YYYY.bin.gz from the `charts` branch)

For the positions card and the 50-point strategy finder on Desk TV: from an entry at 09:45, 10:30, 12:00, 13:30 or 14:30, how often
NIFTY finishes at least D points in ONE chosen direction (up and down averaged, so the market's drift does not flatter either side)
by the same day's close or by the close 1 to 4 sessions later (the weekly expiry is at most 4 sessions away), and how often it
TOUCHES that level on the way (1-minute highs and lows). Points are at NIFTY 25,650: each distance is used as the same percentage of
the price on every day, so 2022 (NIFTY near 17,000) counts the same size of move. Writes docs/models/move_odds.json.
Past frequencies, not a forecast. Research only; nothing here places an order.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_open_close import IST, load_days      # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "models" / "move_odds.json"
LEVEL = 25650.0
ENTRIES = {"09:45": 30, "10:30": 75, "12:00": 165, "13:30": 255, "14:30": 315}
DISTS = (25, 50, 75, 100, 150, 200, 300)
HORIZONS = (0, 1, 2, 3, 4)


def table(D: list) -> list[dict]:
    rows = []
    for en, m in ENTRIES.items():
        for h in HORIZONS:
            fin = {d: [] for d in DISTS}
            tch = {d: [] for d in DISTS}
            for i in range(len(D) - h):
                a = D[i][1]
                px = a[m, 3]
                path_hi = [a[m + 1:, 1].max()] + [D[i + j][1][:, 1].max() for j in range(1, h + 1)]
                path_lo = [a[m + 1:, 2].min()] + [D[i + j][1][:, 2].min() for j in range(1, h + 1)]
                hi, lo, end = max(path_hi), min(path_lo), D[i + h][1][-1, 3]
                for d in DISTS:
                    x = px * d / LEVEL
                    fin[d].append(((end - px) >= x) * 0.5 + ((px - end) >= x) * 0.5)
                    tch[d].append(((hi - px) >= x) * 0.5 + ((px - lo) >= x) * 0.5)
            for d in DISTS:
                rows.append({"entry": en, "sessions_after": h, "pts": d, "days": len(fin[d]),
                             "finish_pct": round(float(np.mean(fin[d])) * 100, 1), "touch_pct": round(float(np.mean(tch[d])) * 100, 1)})
    return rows


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    D = load_days(sys.argv[1])
    recent = [x for x in D if x[0] >= "2025-01-01"]
    R = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "level": LEVEL, "period": [D[0][0], D[-1][0]], "sessions": len(D),
         "recent_from": recent[0][0], "recent_sessions": len(recent),
         "note": "One chosen direction (up and down averaged). finish = at least that far your way at the close of the day `sessions_after` "
                 "sessions later (0 = the same day); touch = reached it at any minute on the way. Past frequencies, not a forecast.",
         "all": table(D), "recent": table(recent)}
    OUT.write_text(json.dumps(R, separators=(",", ":")))
    for r in R["recent"]:
        if r["entry"] in ("10:30", "13:30") and r["pts"] in (50, 100, 150, 200):
            print(r)
