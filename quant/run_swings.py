"""Next high after a fall, next low after a rise: do Fibonacci extensions, measured moves (AB = CD) and retests predict where NIFTY goes
next within the same day? Tested on NIFTY 1-minute candles (Upstox), Oct 2024 to today.

Swings: a zigzag that turns when price reverses THRESH (0.25%) from its last extreme. After an up-swing A (low) -> B (high) and a pullback to
C (a zigzag low that retraced 23.6-78.6% of AB), the turn is confirmed when price rises THRESH from C. From that moment (price P):
  retest      B again
  ext_1272    B + 0.272 x AB          ext_1618    B + 0.618 x AB          abcd      C + AB (measured move)
Each target counts as hit if NIFTY reaches it before falling back through C, by 15:29. Mirror image for "next low after a rise".
Fair benchmark: for a random walk with no drift, the chance of reaching a target T before a stop C, starting from P, is (P - C) / (T - C).
A method has an edge only if it hits more often than that. The comparison uses the setups that resolved (target or stop) before the
close, since the formula assumes unlimited time. Writes quant/results/swings.json. Research only."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.backtest.straddle_engine import Backtester, Config   # noqa: E402
from src.data.upstox_client import IST, UpstoxClient          # noqa: E402

THRESH = 0.0025
TARGETS = {"retest": lambda A, B, C: B, "ext_1272": lambda A, B, C: B + 0.272 * (B - A), "ext_1618": lambda A, B, C: B + 0.618 * (B - A), "abcd": lambda A, B, C: C + (B - A)}


def main() -> None:
    bt = Backtester(UpstoxClient(min_interval=0.3), Config(start=date(2024, 10, 1), end=datetime.now(IST).date()), log=lambda *a: None)
    bt.load()
    res = {k: {"setups": 0, "hits": 0, "fair": 0.0} for k in TARGETS}
    res_dn = {k: {"setups": 0, "hits": 0, "fair": 0.0} for k in TARGETS}
    for d in sorted(bt.n1):
        if d < date(2024, 10, 1):
            continue
        b = bt.n1[d]
        px = [b[k][0] for k in sorted(b) if "09:15" <= k <= "15:29"]
        if len(px) < 200:
            continue
        piv, ext, direction = [], px[0], 1                          # zigzag pivots (index, price, kind); start by tracking the high
        ext_i = 0
        for i, x in enumerate(px):
            if direction >= 0 and x > ext:
                ext, ext_i = x, i
            elif direction <= 0 and x < ext:
                ext, ext_i = x, i
            if direction >= 0 and x <= ext * (1 - THRESH):
                piv.append((ext_i, ext, "H"))
                direction, ext, ext_i = -1, x, i
            elif direction <= 0 and x >= ext * (1 + THRESH):
                piv.append((ext_i, ext, "L"))
                direction, ext, ext_i = 1, x, i
        for j in range(2, len(piv)):
            (ia, A, ka), (ib, B, kb), (ic, C, kc) = piv[j - 2], piv[j - 1], piv[j]
            up = ka == "L" and kb == "H" and kc == "L"
            dn = ka == "H" and kb == "L" and kc == "H"
            if not (up or dn):
                continue
            r = (B - C) / (B - A) if B != A else 0
            if not (0.236 <= r <= 0.786):
                continue
            s = 1 if up else -1
            conf = next((i for i in range(ic + 1, len(px)) if s * (px[i] - C) >= THRESH * C), None)
            if conf is None:
                continue
            P = px[conf]
            for name, f in TARGETS.items():
                T = f(A, B, C)
                if s * (T - P) <= 0:
                    continue
                hit, stopped = False, False
                for x in px[conf + 1:]:
                    if s * (x - C) <= 0:
                        stopped = True
                        break
                    if s * (x - T) >= 0:
                        hit = True
                        break
                R = res if up else res_dn
                R[name]["setups"] += 1
                R[name]["hits"] += hit
                R[name]["fair"] += (P - C) / (T - C)
                if hit or stopped:                                    # resolved before the close: the fair comparison
                    R[name]["res"] = R[name].get("res", 0) + 1
                    R[name]["res_hits"] = R[name].get("res_hits", 0) + hit
                    R[name]["res_fair"] = R[name].get("res_fair", 0.0) + (P - C) / (T - C)
    fmt = lambda R: {k: {"setups": v["setups"], "hit_pct": round(100 * v["hits"] / v["setups"], 1) if v["setups"] else None,
                         "random_walk_pct": round(100 * v["fair"] / v["setups"], 1) if v["setups"] else None,
                         "resolved": v.get("res", 0), "resolved_hit_pct": round(100 * v["res_hits"] / v["res"], 1) if v.get("res") else None,
                         "resolved_random_walk_pct": round(100 * v["res_fair"] / v["res"], 1) if v.get("res") else None,
                         "edge_pts": round(100 * (v["res_hits"] - v["res_fair"]) / v["res"], 1) if v.get("res") else None} for k, v in R.items()}
    out = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "status": "VERIFIED_HISTORICAL: Upstox NIFTY 1-minute candles",
           "period": f"{min(bt.n1)} to {max(bt.n1)}", "threshold_pct": THRESH * 100, "next_high_after_a_fall": fmt(res), "next_low_after_a_rise": fmt(res_dn)}
    (ROOT / "quant/results/swings.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
