"""Price with volume: does a NIFTY move on thin volume fade, and a move on heavy volume carry on? Measured on the near-month NIFTY
future's 1-minute candles (the index has no volume), Oct 2024 to today.

Relative volume (RV) at a time t: the future's volume in the 15 minutes before t divided by the average volume in the same 15 clock
minutes over the previous 10 sessions (so the usual heavy open and close do not count as "high").
Test 1 (the index): every 15 minutes from 09:45 to 14:30, when the future moved 0.25% or more in the last 15 minutes (a push), how far it
went in the push's direction over the next 60 minutes, split by RV: thin (< 0.8), normal (0.8 to 1.3), heavy (> 1.3).
Test 2 (the desk's EMA9/VWAP option trades, real option prices, quant/results/ema_vwap_trades.csv.gz variant A): the same trades split
by RV at entry. Writes quant/results/volume.json. Research only.
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.backtest.straddle_engine import Backtester, Config, _minute   # noqa: E402
from src.data.upstox_client import IST, UpstoxClient                    # noqa: E402
from src.research import ema_vwap as EVR                                # noqa: E402


def main() -> None:
    cfg = Config(start=date(2024, 10, 1), end=datetime.now(IST).date())
    bt = Backtester(UpstoxClient(min_interval=0.3), cfg, log=lambda *a: None)
    bt.load()
    fut = EVR.futures_minutes(bt.c, bt.expiries, cfg.start, cfg.end, log=lambda *a: None)
    days = sorted(fut)

    def vol(d, t0, t1):
        b = fut.get(d) or {}
        return sum(v[4] for k, v in b.items() if t0 <= k < t1)

    def px(d, t):
        b = fut.get(d) or {}
        for k in range(6):
            x = b.get(_minute(t, -1 - k))
            if x:
                return x[3]
        return None

    def rv(i, t):
        d, t0 = days[i], _minute(t, -15)
        if i < 10:
            return None
        base = [vol(days[j], t0, t) for j in range(i - 10, i)]
        base = [x for x in base if x > 0]
        now_ = vol(d, t0, t)
        return now_ / (sum(base) / len(base)) if base and now_ > 0 else None

    def bucket(r):
        return "thin" if r < 0.8 else "heavy" if r > 1.3 else "normal"

    marks = [t for t in (f"{h:02d}:{m:02d}" for h in range(9, 15) for m in (0, 15, 30, 45)) if "09:45" <= t <= "14:30"]
    pushes = {"thin": [], "normal": [], "heavy": []}
    for i, d in enumerate(days):
        for t in marks:
            a, b, c = px(d, _minute(t, -15)), px(d, t), px(d, _minute(t, 60))
            r = rv(i, t)
            if not (a and b and c and r):
                continue
            mv = (b - a) / a * 100
            if abs(mv) < 0.25:
                continue
            s = 1 if mv > 0 else -1
            pushes[bucket(r)].append({"day": str(d), "t": t, "side": s, "push_pct": round(mv, 3), "rv": round(r, 2), "next60_pct": round(s * (c - b) / b * 100, 3)})

    def sm(xs, side=None):
        xs = [x for x in xs if side is None or x["side"] == side]
        if not xs:
            return None
        n = [x["next60_pct"] for x in xs]
        return {"pushes": len(xs), "carried_on_pct": round(100 * sum(1 for v in n if v > 0) / len(n), 1), "avg_next60_pct": round(sum(n) / len(n), 3),
                "reversed_by_0_2pct_or_more": round(100 * sum(1 for v in n if v <= -0.2) / len(n), 1)}

    t1 = {k: {"all": sm(v), "up": sm(v, 1), "down": sm(v, -1)} for k, v in pushes.items()}

    # test 2: the EMA9/VWAP option trades by RV at entry
    trades = []
    with gzip.open(ROOT / "quant/results/ema_vwap_trades.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            if not r["variant"].startswith("A:"):
                continue
            d = date.fromisoformat(r["day"])
            if d not in fut:
                continue
            i = days.index(d)
            x = rv(i, r["entry_time"])
            if x is None:
                continue
            trades.append({"rv": x, "net": float(r["net_pnl_inr"]), "side": r["side"]})

    def st(xs):
        if not xs:
            return None
        w = [x["net"] for x in xs if x["net"] > 0]
        gl = -sum(x["net"] for x in xs if x["net"] <= 0)
        return {"trades": len(xs), "win_rate": round(100 * len(w) / len(xs), 1), "profit_factor": round(sum(w) / gl, 2) if gl else None, "net_rs": round(sum(x["net"] for x in xs))}

    t2 = {k: st([x for x in trades if bucket(x["rv"]) == k]) for k in ("thin", "normal", "heavy")}
    t2["all"] = st(trades)
    t2["skip_thin"] = st([x for x in trades if x["rv"] >= 0.8])
    out = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "period": f"{days[0]} to {days[-1]}", "sessions": len(days),
           "status": "VERIFIED_HISTORICAL: near-month NIFTY futures 1-minute candles with volume (Upstox); EMA9/VWAP trades on real option prices",
           "pushes_next_60min": t1, "ema_vwap_trades_by_rv": t2}
    (ROOT / "quant/results/volume.json").write_text(json.dumps(out, indent=1))
    prof = {}                                                          # the usual share of a session's volume traded in each minute
    for d in days:
        b = fut[d]
        tot = sum(v[4] for k, v in b.items() if "09:15" <= k <= "15:29")
        if tot > 0:
            for k, v in b.items():
                if "09:15" <= k <= "15:29":
                    prof[k] = prof.get(k, 0.0) + v[4] / tot / len(days)
    (ROOT / "docs/models/volume_profile.json").write_text(json.dumps({"from": str(days[0]), "to": str(days[-1]), "sessions": len(days),
                                                                      "share": {k: round(v, 6) for k, v in sorted(prof.items())}}))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
