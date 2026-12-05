"""Breakout or chop? Can India VIX (or anything known before the open) tell a day that will break last week's high or low, and does
buying a straddle (ATM call + put) pay on those days?

Data: Upstox daily NIFTY 50 and India VIX candles since 2015; real NIFTY weekly option 1-minute prices (Oct 2024 on) for the straddle.
A breakout day: NIFTY's high goes above the highest high of the previous 5 sessions, or its low below their lowest low.
Predictors (all known at 09:15): India VIX percentile vs its past year; VIX's change the day before; last week's range width (a narrow week
is said to precede a breakout); the opening gap; the Choppiness Index (14) the day before (high = choppy).
Straddle: buy the ATM call and put at 09:20 (nearest weekly not expiring that day), sell at 15:15; 1 lot, full costs and slippage.
Writes quant/results/breakout.json. Research only."""
from __future__ import annotations

import json
import math
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
from src.backtest.costs import charges                                   # noqa: E402
from src.backtest.straddle_engine import Backtester, Config              # noqa: E402
from src.data.upstox_client import IST, NIFTY, UpstoxClient               # noqa: E402
from src.research import option_structures as OS                         # noqa: E402

slip = OS._slip


def tercile(rows, key):
    xs = sorted(r[key] for r in rows if r.get(key) is not None)
    if len(xs) < 30:
        return {}
    a, b = xs[len(xs) // 3], xs[2 * len(xs) // 3]
    out = {}
    for name, f in (("low", lambda v: v <= a), ("middle", lambda v: a < v <= b), ("high", lambda v: v > b)):
        rr = [r for r in rows if r.get(key) is not None and f(r[key])]
        out[name] = {"days": len(rr), "range": [round(min(r[key] for r in rr), 3), round(max(r[key] for r in rr), 3)],
                     "breakout_pct": round(100 * sum(r["breakout"] for r in rr) / len(rr), 1),
                     "avg_day_range_pct": round(sum(r["range_pct"] for r in rr) / len(rr), 2)}
    return out


def main() -> None:
    c = UpstoxClient(min_interval=0.35)
    today = datetime.now(IST).date()
    n = {x.ts.date(): x for x in c.index_candles(NIFTY, "days", 1, date(2014, 6, 1), today, chunk_days=360)}
    v = {x.ts.date(): x for x in c.index_candles("NSE_INDEX|India VIX", "days", 1, date(2014, 6, 1), today, chunk_days=360)}
    days = sorted(d for d in n if d in v)
    rows = []
    for i, d in enumerate(days):
        if i < 260:
            continue
        p5 = [n[x] for x in days[i - 5:i]]
        hi5, lo5 = max(x.high for x in p5), min(x.low for x in p5)
        t, y = n[d], n[days[i - 1]]
        vy = [v[x].close for x in days[i - 251:i - 1]]
        tr = [max(n[days[j]].high, n[days[j - 1]].close) - min(n[days[j]].low, n[days[j - 1]].close) for j in range(i - 14, i)]
        hh, ll = max(n[x].high for x in days[i - 14:i]), min(n[x].low for x in days[i - 14:i])
        chop = 100 * math.log10(sum(tr) / (hh - ll)) / math.log10(14) if hh > ll else None
        rows.append({"day": str(d), "breakout": int(t.high > hi5 or t.low < lo5), "up_break": int(t.high > hi5), "down_break": int(t.low < lo5),
                     "range_pct": (t.high - t.low) / y.close * 100,
                     "vix_pct": 100 * sum(1 for x in vy if x < v[days[i - 1]].close) / len(vy), "vix_chg": (v[days[i - 1]].close / v[days[i - 2]].close - 1) * 100,
                     "week_range_pct": (hi5 - lo5) / y.close * 100, "gap_pct": abs(t.open / y.close - 1) * 100, "chop": chop})
    base = round(100 * sum(r["breakout"] for r in rows) / len(rows), 1)
    pred = {k: tercile(rows, k) for k in ("vix_pct", "vix_chg", "week_range_pct", "gap_pct", "chop")}

    # straddle on real option prices, Oct 2024 on: breakout vs other days, and by predictor bucket
    bt = Backtester(c, Config(start=date(2024, 10, 1), end=today), log=lambda *a: None)
    bt.load()
    P = OS.Pricer(bt)
    byday = {r["day"]: r for r in rows}
    st = []
    for d in sorted(bt.n1):
        r = byday.get(str(d))
        S, e = P.spot(d, "09:20"), P.expiry_for(d, 1)
        if not r or not S or not e:
            continue
        K = int(round(S / 50) * 50)
        m_ = P.series(e, K, "CE")
        lot = int((m_[0] if m_ else {}).get("lot_size") or 75)
        legs = [(P.px(e, K, k, d, "09:20", back=3), P.px(e, K, k, d, "15:15", back=5)) for k in ("CE", "PE")]
        if not all(a and b for a, b in legs):
            continue
        net = sum(((max(0.05, b - slip(b)) - (a + slip(a))) * lot - charges((a + slip(a)) * lot, max(0.05, b - slip(b)) * lot, orders=2)["total"]) for a, b in legs)
        st.append({**r, "net": net})

    def s(xs):
        if not xs:
            return None
        w = [x["net"] for x in xs if x["net"] > 0]
        gl = -sum(x["net"] for x in xs if x["net"] <= 0)
        return {"trades": len(xs), "win_rate": round(100 * len(w) / len(xs), 1), "profit_factor": round(sum(w) / gl, 2) if gl else None, "net_rs": round(sum(x["net"] for x in xs))}

    strad = {"all": s(st), "breakout_days": s([x for x in st if x["breakout"]]), "inside_days": s([x for x in st if not x["breakout"]])}
    for k in ("vix_pct", "week_range_pct", "gap_pct", "chop"):
        t3 = tercile(st, k)
        strad[k] = {name: s([x for x in st if x.get(k) is not None and b["range"][0] <= x[k] <= b["range"][1]]) for name, b in t3.items()}
    out = {"generated": datetime.now(IST).isoformat(timespec="seconds"), "status": "VERIFIED_HISTORICAL: Upstox NIFTY and India VIX daily candles; expired NIFTY weekly option 1-minute prices",
           "period": f"{rows[0]['day']} to {rows[-1]['day']}", "days": len(rows), "breakout_base_pct": base, "predictors": pred,
           "straddle_period": f"{st[0]['day']} to {st[-1]['day']}" if st else None, "straddle": strad}
    (ROOT / "quant/results/breakout.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
