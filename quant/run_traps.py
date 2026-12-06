"""Smart-money traps on NIFTY 1-minute closes (Upstox), Oct 2024 to today: when NIFTY breaks the day's high (or low) and closes back
inside within 5 minutes, were the buyers (sellers) who chased it trapped? Compared with breaks that held for 5 minutes.
Between 09:45 and 14:45; outcome = NIFTY's move 30 and 60 minutes after the trap is confirmed. Writes quant/results/traps.json."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.backtest.straddle_engine import Backtester, Config   # noqa: E402
from src.data.upstox_client import IST, UpstoxClient          # noqa: E402

FAIL_BARS, MARGIN = 5, 0.0003


def main() -> None:
    bt = Backtester(UpstoxClient(min_interval=0.3), Config(start=date(2024, 10, 1), end=datetime.now(IST).date()), log=lambda *a: None)
    bt.load()
    out = {k: [] for k in ("bull_trap", "bull_break_held", "bear_trap", "bear_break_held")}
    for d in sorted(bt.n1):
        b = bt.n1[d]
        ks = [k for k in sorted(b) if "09:15" <= k <= "15:29"]
        px = [b[k][0] for k in ks]
        if len(px) < 300:
            continue
        hi = lo = px[0]
        cool = -99
        for i in range(1, len(px) - 61):
            hi_b, lo_b = hi, lo
            hi, lo = max(hi, px[i]), min(lo, px[i])
            if not ("09:45" <= ks[i] <= "14:45") or i - cool < 15:
                continue
            for side, lvl, broke in ((1, hi_b, px[i] > hi_b * (1 + MARGIN)), (-1, lo_b, px[i] < lo_b * (1 - MARGIN))):
                if not broke:
                    continue
                back = next((j for j in range(i + 1, i + 1 + FAIL_BARS) if side * (px[j] - lvl) < 0), None)
                at = back if back is not None else i + FAIL_BARS
                p0 = px[at]
                mv = lambda n: side * (px[min(len(px) - 1, at + n)] - p0) / p0 * 100        # in the breakout's direction
                key = ("bull" if side > 0 else "bear") + ("_trap" if back is not None else "_break_held")
                out[key].append({"day": str(d), "t": ks[at], "m30": mv(30), "m60": mv(60)})
                cool = i
    sm = lambda xs, f: {"cases": len(xs), "continued_pct": round(100 * sum(1 for x in xs if x[f] > 0) / len(xs), 1) if xs else None,
                        "avg_move_pct": round(sum(x[f] for x in xs) / len(xs), 3) if xs else None}
    res = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "status": "VERIFIED_HISTORICAL: Upstox NIFTY 1-minute candles",
           "period": f"{min(bt.n1)} to {max(bt.n1)}", "note": "moves are in the breakout's direction: negative = against the trapped side",
           "results": {k: {"30min": sm(v, "m30"), "60min": sm(v, "m60")} for k, v in out.items()}}
    (ROOT / "quant/results/traps.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res["results"], indent=1))


if __name__ == "__main__":
    main()
