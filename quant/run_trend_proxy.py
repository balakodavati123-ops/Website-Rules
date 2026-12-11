"""Your breadth-and-flow rule, checked on history with the closest thing we have minute by minute since 2022: NIFTY's own move.

    python quant/run_trend_proxy.py DB_DIR       (DB_DIR holds nifty50_1m_YYYY.bin.gz from the `charts` branch)

Why a stand-in: we do not have the 50 stocks' minute prices or the option chain's open interest for 2022-2026, so the rule itself cannot
be replayed. But a moment when 60%+ of NIFTY's weight is rising, 6 of the 10 heaviest are rising and the future is not falling is, almost by
definition, a moment when NIFTY is up on the day and still moving up. So the test is: at 10:30, 12:30, 13:15 and 14:00, when NIFTY is at
least X% from yesterday's close and moved at least 0.15% the same way over the last hour, how often does it keep going to the close
(15:29), and by how many points (at NIFTY 25,650, so 2022's smaller prices count the same)? Up and down days together; the option flow
part of the rule is not in this test. Writes quant/results/trend_proxy.json. Past frequencies, not a forecast. Nothing here places an order.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_open_close import IST, load_days      # noqa: E402

OUT = Path(__file__).resolve().parent / "results" / "trend_proxy.json"
LEVEL = 25650.0
TIMES = {"10:30": 75, "12:30": 195, "13:15": 240, "14:00": 285}
DAY_MIN = (0.3, 0.5)            # NIFTY at least this % from yesterday's close
HOUR_MIN = 0.15                 # and at least this % the same way over the last 60 minutes


def study(D: list, lo: str, hi: str) -> list[dict]:
    rows = []
    for t, m in TIMES.items():
        for dm in DAY_MIN:
            got = []
            for i in range(1, len(D)):
                day, a = D[i]
                if not (lo <= day <= hi):
                    continue
                pc, px, hr, cl = D[i - 1][1][-1, 3], a[m, 3], a[m - 60, 3], a[-1, 3]
                s = np.sign(px - pc)
                if abs(px / pc - 1) * 100 < dm or s * (px / hr - 1) * 100 < HOUR_MIN:
                    continue
                got.append(s * (cl - px) / px * LEVEL)
            g = np.array(got)
            rows.append({"time": t, "day_min_pct": dm, "days": len(g),
                         "continued_pct": round(float((g > 0).mean()) * 100, 1) if len(g) else None,
                         "mean_pts": round(float(g.mean()), 1) if len(g) else None,
                         "median_pts": round(float(np.median(g)), 1) if len(g) else None})
    return rows


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    D = load_days(sys.argv[1])
    R = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "period": [D[0][0], D[-1][0]], "sessions": len(D), "level": LEVEL,
         "note": "Stand-in for the breadth-and-flow rule: NIFTY at least day_min_pct from yesterday's close and at least 0.15% the same way "
                 "over the last hour. continued_pct = share of those days the close was further that way; mean/median_pts = the move from "
                 "then to the close, in the trend's direction, at NIFTY 25,650. The option flow part of the rule is not tested here.",
         "early": {"from": "2022-01-01", "to": "2024-12-31", "rows": study(D, "2022-01-01", "2024-12-31")},
         "recent": {"from": "2025-01-01", "to": D[-1][0], "rows": study(D, "2025-01-01", "2099-12-31")}}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(R, indent=1))
    for k in ("early", "recent"):
        print(k, R[k]["from"], R[k]["to"])
        for r in R[k]["rows"]:
            print(f"  {r['time']} day>={r['day_min_pct']}%  n={r['days']:4d}  continued {r['continued_pct']}%  mean {r['mean_pts']:+} median {r['median_pts']:+}")
