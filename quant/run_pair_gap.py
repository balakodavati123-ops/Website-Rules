"""A call and a put held together: run them as one pair, or give each its own exit?

28 Dec 2026: a put bought 47 minutes after a call turned the call's SELL (stop hit) back into a HOLD, because the position coach took any call
and put of equal size for a straddle. Here the second leg is bought 0 to 60 minutes after the first (the first not yet sold by its own exit):
  pair:  the coach's rule: the first leg up 30% is the winner, sold 10% off its best; the other leg held to 15:15 (docs/models/leg_rule.json)
  alone: each leg on the day exit (backend/day_exit.py): 30% stop, half the gain, NIFTY turning, 15:15
At-the-money options that do not expire that day, real minute prices, spread and charges, one lot a leg, six start times from 09:45 to 12:45.

python3 quant/run_pair_gap.py <the cache.pkl of run_trend_call.py>   writes quant/results/pair_gap.json"""
from __future__ import annotations

import json
import pickle
import sys
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "quant"), str(ROOT / "backend")]
import day_exit as DX  # noqa: E402
import quantum as QM  # noqa: E402
import run_trend_call as X  # noqa: E402
import trend_call as T  # noqa: E402

LOT, END, NEW, GAPS, STARTS = 65, 360, "2025-07-01", (0, 5, 10, 15, 20, 30, 45, 60), (30, 60, 90, 120, 165, 210)
WIN, TRAIL = 0.30, 0.10
DAYS: list[str] = []


def hs(p: float) -> float:
    return 0.0012 * p + 0.10


def rs(pay: float, px: float) -> float:
    b = px - hs(px)
    return (b - pay) * LOT - QM.charges(pay * LOT, px * LOT)


def alone(z, i: int, pay: float, side: int, c, turn: float) -> tuple[int, float]:
    best, top = pay - 2 * hs(pay), c[i]
    for j in range(i + 1, END + 1):
        b = float(z[j]) - hs(float(z[j]))
        best, top = max(best, b), max(top, c[j]) if side > 0 else min(top, c[j])
        if j == END or DX.verdict(pay, b, best, side, c[j], top, turn, ""):
            return j, rs(pay, float(z[j]))
    return END, 0.0


def pair(Z, P, u: int) -> float:
    win, peak, res = None, 0.0, [None, None]
    for j in range(u + 1, END + 1):
        b = [float(z[j]) - hs(float(z[j])) for z in Z]
        if win is None:
            g = [b[x] / P[x] - 1 for x in (0, 1)]
            x = int(g[1] > g[0])
            if g[x] >= WIN:
                win, peak = x, b[x]
        if win is not None and res[win] is None:
            peak = max(peak, b[win])
            if b[win] <= (1 - TRAIL) * peak:
                res[win] = rs(P[win], float(Z[win][j]))
    return sum(rs(P[x], float(Z[x][END])) if res[x] is None else res[x] for x in (0, 1))


def one(day: str) -> list:
    c, i0 = X.DAY[day][:, 3], DAYS.index(day)
    near = next((q for e, q in X.OPT[day] if e > day), None)
    if i0 < 21 or near is None:
        return []
    turn, out = DX.turn_points(T.day_vol([X.DAY[x][-1, 3] for x in DAYS[i0 - 21:i0]]), X.DAY[DAYS[i0 - 1]][-1, 3]), []

    def buy(m: int, side: int):
        z = near.get((int(round(c[m] / 50) * 50), "CE" if side > 0 else "PE"))
        return None if z is None or z[4][m] > 3 or not z[0][m] > 0 else (z[0], float(z[0][m]) + hs(float(z[0][m])))
    for t in STARTS:
        for s in (1, -1):
            a = buy(t, s)
            if not a:
                continue
            j1, r1 = alone(a[0], t, a[1], s, c, turn)
            for gap in GAPS:
                b = buy(t + gap, -s) if not gap or j1 > t + gap else None
                if b:
                    out.append((day, gap, r1 + alone(b[0], t + gap, b[1], -s, c, turn)[1], pair((a[0], b[0]), (a[1], b[1]), t + gap)))
    return out


def main(argv: list[str]) -> dict:
    global DAYS
    a, b = pickle.loads(Path(argv[0]).read_bytes())
    X.DAY.update(a)
    X.OPT.update(b)
    DAYS = sorted(X.DAY)
    with Pool(4) as p:
        G = pd.DataFrame([r for x in p.map(one, [d for d in sorted(X.OPT) if d in X.DAY and X.OPT[d]], chunksize=8) for r in x], columns=["day", "gap", "alone", "pair"])
    G["d"], out = G.pair - G.alone, {}
    for gap, g in G.groupby("gap"):
        d, n = g.groupby("day").d.mean(), g[g.day >= NEW]
        out[f"{gap} min apart"] = {"n": int(len(g)), "days": int(len(d)), "pair_rs": round(float(g.pair.mean())), "each_alone_rs": round(float(g.alone.mean())), "pair_minus_alone_rs": round(float(g.d.mean())),
                                   "t_by_day": round(float(d.mean() / d.std() * len(d) ** 0.5), 2), "since_jul_2025_rs": round(float(n.d.mean())),
                                   "worst5_pair_rs": round(float(g.pair.quantile(0.05))), "worst5_alone_rs": round(float(g.alone.quantile(0.05)))}
    res = {"from": G.day.min(), "to": G.day.max(), "gaps": out}
    (ROOT / "quant/results/pair_gap.json").write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), indent=1))
