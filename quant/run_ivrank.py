"""IV rank: are NIFTY options cheap or expensive today against their own past, and does buying only when they are cheap work better?
Built only from our own data: Upstox expired NIFTY weekly option 1-minute candles and NIFTY 1-minute candles, Oct 2024 to today.

Each session at 10:00: the at-the-money call and put of the nearest weekly that does not expire today give the forward (put-call parity)
and the implied volatility (IV, Black-Scholes on the forward, in trading time as backend/epm.py). IV percentile = the share of the
previous 250 sessions (at least 100) whose IV was lower. Buckets: cheap (< 30th percentile), middle, expensive (> 70th).
Tested by bucket:
  move_ratio   NIFTY's actual move 10:00 -> 15:25 divided by the move the options priced for those hours (> 1: options were too cheap)
  straddle     buy the ATM call and put at 10:00, sell at 15:15 (call & put together)
  call_or_put  buy in the direction of the first 30 minutes at 09:45; exit once NIFTY comes back 0.25% from its best since entry, stop -25%,
               out by 15:15; strike at the money (ATM), 100 points out of the money (OTM) or 100 points in the money (ITM)
Stability: each call_or_put cell is also split into the first and second half of the ranked days.
Fills: 1-minute close plus slippage (0.3%, at least Rs 0.10) against us; full charges; 1 lot. Writes quant/results/ivrank.json and the daily
IV history docs/models/iv_history.json (the live desk ranks today's IV against it). Research only.
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
from src.backtest.costs import charges                                   # noqa: E402
from src.backtest.straddle_engine import Backtester, Config, _minute     # noqa: E402
from src.data.upstox_client import IST, UpstoxClient                      # noqa: E402
from src.research import option_structures as OS                         # noqa: E402
import epm as EPM                                                         # noqa: E402

slip = OS._slip


def stats(xs: list[float]) -> dict:
    if not xs:
        return {"trades": 0}
    w = [x for x in xs if x > 0]
    gl = -sum(x for x in xs if x <= 0)
    return {"trades": len(xs), "win_rate": round(100 * len(w) / len(xs), 1), "profit_factor": round(sum(w) / gl, 2) if gl else None,
            "net_rs": round(sum(xs)), "avg_rs": round(sum(xs) / len(xs))}


def main() -> None:
    t0 = time.time()
    c = UpstoxClient(min_interval=0.3)
    bt = Backtester(c, Config(start=date(2024, 10, 1), end=datetime.now(IST).date()), log=lambda *a: None)
    bt.load()
    P = OS.Pricer(bt)
    tr = sorted(bt.trading)
    days = [d for d in sorted(bt.n1) if d >= date(2024, 10, 1)]

    def tmin(d, e, t="10:00"):
        left = max(0, 930 - (int(t[:2]) * 60 + int(t[3:])))
        return left + 375 * sum(1 for x in tr if d < x <= date.fromisoformat(e))

    def mins(a, b):
        out, m = [], 1
        while True:
            t = _minute(a, m)
            if t > b:
                return out
            out.append(t)
            m += 1

    def lot_of(e, k):
        m_ = P.series(e, k, "CE")
        return int((m_[0] if m_ else {}).get("lot_size") or 75)

    def close_net(entries: list[tuple], exits: list[float], lot: int) -> float:
        net = 0.0
        for px0, x in zip(entries, exits):
            inp, outp = px0 + slip(px0), max(0.05, x - slip(x))
            net += (outp - inp) * lot - charges(inp * lot, outp * lot, orders=2)["total"]
        return net

    iv, rows = {}, []
    for d in days:
        S = P.spot(d, "10:00")
        e = P.expiry_for(d, 1)
        if not S or not e:
            continue
        K = int(round(S / 50) * 50)
        ce, pe = P.px(e, K, "CE", d, "10:00", back=3), P.px(e, K, "PE", d, "10:00", back=3)
        if not ce or not pe:
            continue
        T = EPM.years(tmin(d, e))
        F = K + ce - pe
        a, b = EPM.implied_vol(ce, F, K, T, "CE"), EPM.implied_vol(pe, F, K, T, "PE")
        if not a or not b:
            continue
        iv[d] = (a + b) / 2
        rows.append({"day": d, "S": S, "e": e, "K": K, "ce": ce, "pe": pe, "iv": iv[d]})

    ks = sorted(iv)
    for r in rows:
        past = [iv[k] for k in ks if k < r["day"]][-250:]
        r["pct"] = round(100 * sum(1 for x in past if x < r["iv"]) / len(past), 1) if len(past) >= 100 else None

    def bucket(p):
        return "cheap" if p < 30 else "expensive" if p > 70 else "middle"

    res = {k: {"move_ratio": [], "straddle": [], "ATM": [], "OTM": [], "ITM": []} for k in ("cheap", "middle", "expensive")}
    ranked = [r["day"] for r in rows if r["pct"] is not None]
    mid_, half_ = ranked[len(ranked) // 2] if ranked else date.today(), {}
    for r in rows:
        if r["pct"] is None:
            continue
        d, b = r["day"], bucket(r["pct"])
        c25 = P.spot(d, "15:25")
        if c25:
            implied = r["S"] * r["iv"] * math.sqrt(EPM.years(325))
            res[b]["move_ratio"].append(abs(c25 - r["S"]) / implied)
        # straddle: call & put at 10:00, out 15:15
        xc, xp = P.px(r["e"], r["K"], "CE", d, "15:15", back=5), P.px(r["e"], r["K"], "PE", d, "15:15", back=5)
        if xc and xp:
            res[b]["straddle"].append(close_net([r["ce"], r["pe"]], [xc, xp], lot_of(r["e"], r["K"])))
        # call or put in the first 30 minutes' direction, three strikes, exit near the day's best
        op, s45 = P.spot(d, "09:15"), P.spot(d, "09:45")
        if not (op and s45) or abs(s45 - op) / op < 0.0005:
            continue
        side = 1 if s45 > op else -1
        kind = "CE" if side > 0 else "PE"
        k0 = int(round(s45 / 50) * 50)
        for name, k in (("ATM", k0), ("OTM", k0 + side * 100), ("ITM", k0 - side * 100)):
            px0 = P.px(r["e"], k, kind, d, "09:45", back=3)
            if not px0 or px0 < 3:
                continue
            best_ix, x = s45, None
            for t in mins("09:45", "15:15"):
                q, ix = P.px(r["e"], k, kind, d, t, back=3), P.spot(d, t)
                if q is None:
                    continue
                x = q
                if ix is not None:
                    best_ix = max(best_ix, ix) if side > 0 else min(best_ix, ix)
                if q <= px0 * 0.75:
                    break
                if ix is not None and abs(ix - best_ix) / best_ix >= 0.0025 and (ix - best_ix) * side < 0:
                    break
            if x is not None:
                res[b][name].append(close_net([px0], [x], lot_of(r["e"], k)))
                half_.setdefault((b, name, "first half" if d < mid_ else "second half"), []).append(res[b][name][-1])

    out = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "period": f"{days[0]} to {days[-1]}",
           "status": "VERIFIED_HISTORICAL: Upstox expired NIFTY weekly option 1-minute candles; NIFTY 1-minute",
           "ranked_days": sum(1 for r in rows if r["pct"] is not None), "iv_now": round(100 * rows[-1]["iv"], 2) if rows else None,
           "iv_range": [round(100 * min(iv.values()), 2), round(100 * max(iv.values()), 2)] if iv else None, "buckets": {}}
    for b, v in res.items():
        mr = v["move_ratio"]
        out["buckets"][b] = {"days": len(mr), "move_ratio_avg": round(sum(mr) / len(mr), 2) if mr else None,
                             "moved_more_than_priced_pct": round(100 * sum(1 for x in mr if x > 1) / len(mr), 1) if mr else None,
                             "straddle": stats(v["straddle"]), "call_or_put": {k: stats(v[k]) for k in ("ATM", "OTM", "ITM")}}
    out["stability"] = {f"{b} {n} {h}": stats(v) for (b, n, h), v in sorted(half_.items())}
    out["halves_split_at"] = str(mid_)
    (ROOT / "quant/results/ivrank.json").write_text(json.dumps(out, indent=1))
    (ROOT / "docs/models/iv_history.json").write_text(json.dumps({"note": "ATM implied volatility (%) of the nearest weekly that does not expire that day, at 10:00 (quant/run_ivrank.py)",
                                                                  "iv": {str(k): round(100 * v, 2) for k, v in sorted(iv.items())}}))
    print(json.dumps(out, indent=1), "\nseconds", round(time.time() - t0), "network", c.calls)


if __name__ == "__main__":
    main()
