"""Does option-writer open interest (OI) tell where NIFTY will close? Tested on real data: Upstox expired NIFTY weekly option 1-minute
candles (which carry each strike's OI minute by minute) and NIFTY 1-minute candles, Oct 2024 to today.

Each session, at 10:30, 12:30 and 14:30, from the nearest weekly expiry (the same-day one on expiry day), strikes within 600 points:
  walls      call wall = strike at or above NIFTY with the most call OI (resistance); put wall = at or below with the most put OI (support)
  max pain   the strike where option buyers' total payout would be smallest
  new walls  the strikes where call / put writers ADDED the most OI since the open (today's fresh writing)
  PCR        total put OI / total call OI
Checked against NIFTY's 15:29 close:
  inside the walls   how often the close lands between the put wall and the call wall, against a band of the same width centred on NIFTY
                     at that time (so a wide band does not look clever just by being wide)
  max pain pull      does the close end nearer max pain than NIFTY was at that time? mean error of "close = max pain" vs "close = now"
  PCR                PCR above 1.2 (writers selling puts: supportive) -> up; below 0.8 -> down
Expiry days are reported separately (pinning is said to be strongest then). With --cached, only option data already downloaded is used
(sessions_covered says how many). Writes quant/results/oi.json. Research only.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.backtest.straddle_engine import Backtester, Config, _minute     # noqa: E402
from src.data.upstox_client import IST, UpstoxClient                      # noqa: E402
from src.research import option_structures as OS                         # noqa: E402

SPAN, STEP, TIMES = 600, 50, ("10:30", "12:30", "14:30")


def main() -> None:
    t0 = time.time()
    c = UpstoxClient(min_interval=0.25)
    bt = Backtester(c, Config(start=date(2024, 10, 1), end=datetime.now(IST).date()), log=lambda *a: None)
    bt.load()
    P = OS.Pricer(bt)
    if "--cached" in sys.argv:                                          # Upstox rate-limits old option candles: use only what is already downloaded
        _get = c.get

        def _cached(url, cacheable=True):
            if cacheable and not (c.cache / (hashlib.sha1(url.encode()).hexdigest() + ".json.gz")).exists():
                raise RuntimeError("not cached (offline run)")
            return _get(url, cacheable)
        c.get = _cached
    exps = sorted(bt.expiries)
    days = [d for d in sorted(bt.n1) if d >= date(2024, 10, 1)]
    meta, series = {}, {}

    def oi_series(e: str, k: int, kind: str):
        key = (e, k, kind)
        if key in series:
            return series[key]
        if e not in meta:
            try:
                meta[e] = {(int(float(x.get("strike_price") or 0)), x.get("instrument_type")): x for x in bt.c.expired_contracts(e)}
            except RuntimeError:
                meta[e] = {}
        m = meta[e].get((k, kind))
        out = None
        if m:
            E = date.fromisoformat(e)
            try:
                out = {}
                for cd in bt.c.expired_candles(m["instrument_key"], "1minute", E - timedelta(days=13), E):
                    out.setdefault(cd.ts.date(), {})[cd.ts.strftime("%H:%M")] = cd.oi
            except RuntimeError:
                out = None
        series[key] = out
        return out

    def oi_at(e, k, kind, d, t):
        s = oi_series(e, k, kind)
        b = (s or {}).get(d) or {}
        for j in range(1, 16):
            v = b.get(_minute(t, -j))
            if v:
                return v
        return None

    rows = []
    for i, d in enumerate(days):
        e = next((x for x in exps if x >= d.isoformat()), None)
        close = P.spot(d, "15:29") or P.spot(d, "15:25")
        if not e or not close:
            continue
        for t in TIMES:
            S = P.spot(d, t)
            if not S:
                continue
            K0 = int(round(S / STEP) * STEP)
            ks = list(range(K0 - SPAN, K0 + SPAN + 1, STEP))
            co = {k: oi_at(e, k, "CE", d, t) for k in ks}
            po = {k: oi_at(e, k, "PE", d, t) for k in ks}
            c0 = {k: oi_at(e, k, "CE", d, "09:20") for k in ks}
            p0 = {k: oi_at(e, k, "PE", d, "09:20") for k in ks}
            good = [k for k in ks if co[k] and po[k]]
            if len(good) < 15:
                continue
            above, below = [k for k in good if k >= S], [k for k in good if k <= S]
            if not above or not below:
                continue
            cw, pw = max(above, key=lambda k: co[k]), max(below, key=lambda k: po[k])
            pain = min(good, key=lambda x: sum(max(0, x - k) * po[k] + max(0, k - x) * co[k] for k in good))
            ncw = max(above, key=lambda k: co[k] - (c0[k] or co[k]))
            npw = max(below, key=lambda k: po[k] - (p0[k] or po[k]))
            pcr = sum(po[k] for k in good) / sum(co[k] for k in good)
            rows.append({"day": str(d), "t": t, "expiry_day": e == d.isoformat(), "S": S, "close": close, "cw": cw, "pw": pw, "pain": pain,
                         "ncw": ncw, "npw": npw, "pcr": round(pcr, 3)})
        if i % 50 == 0:
            print(d, len(rows), "network", c.calls, round(time.time() - t0), flush=True)

    def summarise(rs):
        if not rs:
            return None
        n = len(rs)
        inside = sum(1 for r in rs if r["pw"] <= r["close"] <= r["cw"])
        band = sum(1 for r in rs if abs(r["close"] - r["S"]) <= (r["cw"] - r["pw"]) / 2)
        ninside = sum(1 for r in rs if r["npw"] <= r["close"] <= r["ncw"])
        nband = sum(1 for r in rs if abs(r["close"] - r["S"]) <= (r["ncw"] - r["npw"]) / 2)
        mp = [r for r in rs if abs(r["pain"] - r["S"]) >= 25]
        toward = sum(1 for r in mp if (r["close"] - r["S"]) * (r["pain"] - r["S"]) > 0)
        mae_pain = sum(abs(r["close"] - r["pain"]) for r in rs) / n
        mae_now = sum(abs(r["close"] - r["S"]) for r in rs) / n
        hi, lo = [r for r in rs if r["pcr"] > 1.2], [r for r in rs if r["pcr"] < 0.8]
        return {"sessions": n, "avg_wall_width_pts": round(sum(r["cw"] - r["pw"] for r in rs) / n),
                "close_inside_walls_pct": round(100 * inside / n, 1), "same_width_band_around_nifty_pct": round(100 * band / n, 1),
                "close_inside_new_walls_pct": round(100 * ninside / n, 1), "same_width_band_new_pct": round(100 * nband / n, 1),
                "moved_toward_max_pain_pct": round(100 * toward / len(mp), 1) if mp else None, "max_pain_cases": len(mp),
                "error_if_close_eq_max_pain_pts": round(mae_pain), "error_if_close_eq_now_pts": round(mae_now),
                "pcr_above_1_2": {"n": len(hi), "closed_higher_pct": round(100 * sum(1 for r in hi if r["close"] > r["S"]) / len(hi), 1) if hi else None},
                "pcr_below_0_8": {"n": len(lo), "closed_lower_pct": round(100 * sum(1 for r in lo if r["close"] < r["S"]) / len(lo), 1) if lo else None}}

    out = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "period": f"{days[0]} to {days[-1]}",
           "status": "VERIFIED_HISTORICAL: Upstox expired NIFTY weekly option 1-minute candles with open interest; NIFTY 1-minute",
           "sessions_covered": len({r["day"] for r in rows}), "first_day": min((r["day"] for r in rows), default=None), "last_day": max((r["day"] for r in rows), default=None),
           "results": {f"{t} {'expiry days' if ex else 'other days'}": summarise([r for r in rows if r["t"] == t and r["expiry_day"] == ex]) for t in TIMES for ex in (True, False)},
           "network_calls": c.calls, "seconds": round(time.time() - t0)}
    (ROOT / "quant/results/oi.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
