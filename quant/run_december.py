"""December, measured: NIFTY in every December since 2015 (Upstox daily candles) and what foreign institutions did with their NIFTY
futures each December since 2022 (NSE participant-wise OI). Writes quant/results/december.json. Research only."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.data.upstox_client import IST, NIFTY, UpstoxClient   # noqa: E402

PART = json.loads((ROOT / "quant/data/participants_hist.json").read_text())


def main() -> None:
    c = UpstoxClient(min_interval=0.3)
    rows = c.index_candles(NIFTY, "days", 1, date(2014, 11, 1), datetime.now(IST).date(), chunk_days=360)
    d = {r.ts.date(): r for r in rows}
    days = sorted(d)
    out = []
    for y in range(2015, datetime.now(IST).year):
        dec = [x for x in days if x.year == y and x.month == 12]
        prev = [x for x in days if x < date(y, 12, 1)]
        if not dec or not prev:
            continue
        p0 = d[prev[-1]].close
        closes = [d[x].close for x in dec]
        lo, hi = min(d[x].low for x in dec), max(d[x].high for x in dec)
        mid = [x for x in dec if x.day <= 15]
        rng = [abs(d[x].close / d[days[days.index(x) - 1]].close - 1) * 100 for x in dec]
        row = {"year": y, "return_pct": round((closes[-1] / p0 - 1) * 100, 2), "first_half_pct": round((d[mid[-1]].close / p0 - 1) * 100, 2) if mid else None,
               "second_half_pct": round((closes[-1] / d[mid[-1]].close - 1) * 100, 2) if mid else None, "max_fall_from_start_pct": round((lo / p0 - 1) * 100, 2),
               "max_rise_from_start_pct": round((hi / p0 - 1) * 100, 2), "avg_daily_move_pct": round(sum(rng) / len(rng), 2), "sessions": len(dec)}
        ks = sorted(k for k in PART if k.startswith(f"{y}-12"))
        kp = sorted(k for k in PART if k < f"{y}-12-01")
        if ks and kp:
            net = lambda k: PART[k]["FII"]["Future Index Long"] - PART[k]["FII"]["Future Index Short"]
            row["fii_futures_net_change"] = net(ks[-1]) - net(kp[-1])
            row["fii_long_pct_end"] = round(100 * PART[ks[-1]]["FII"]["Future Index Long"] / (PART[ks[-1]]["FII"]["Future Index Long"] + PART[ks[-1]]["FII"]["Future Index Short"]), 1)
        out.append(row)
    allm = []
    for y in range(2015, datetime.now(IST).year):
        for m in range(1, 13):
            mm = [x for x in days if x.year == y and x.month == m]
            pv = [x for x in days if x < date(y, m, 1)]
            if mm and pv:
                allm.append((d[mm[-1]].close / d[pv[-1]].close - 1) * 100)
    res = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "status": "VERIFIED_HISTORICAL: Upstox NIFTY daily candles; NSE participant-wise OI",
           "decembers": out, "december_up": sum(1 for r in out if r["return_pct"] > 0), "december_count": len(out),
           "december_avg_pct": round(sum(r["return_pct"] for r in out) / len(out), 2),
           "all_months_avg_pct": round(sum(allm) / len(allm), 2), "all_months_up_pct": round(100 * sum(1 for x in allm if x > 0) / len(allm), 1),
           "december_avg_daily_move_pct": round(sum(r["avg_daily_move_pct"] for r in out) / len(out), 2)}
    (ROOT / "quant/results/december.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
