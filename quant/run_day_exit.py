"""The day exit (backend/day_exit.py) and the swing desk (backend/swing_desk.py), tested with the live code on real NIFTY option prices, 2021-2026.

  neutral     the at-the-money call AND put (nearest expiry after today) bought every 15 minutes 09:30-14:00: no entry skill assumed
  expiry_day  the same on options that expire that day
  swing       one lot on every turn of the day, as the swing desk trades it on paper
  hold        what the neutral buys make when simply held to 15:15
TURN was chosen after seeing 0.15 to 0.5 on all the years (they differ by about Rs 30 a lot); the stop and the lock come from the 2-hour call.
Data, loaders and costs: quant/run_trend_call.py. Out by 15:15, at each minute's close.

    python quant/run_day_exit.py <the eight arguments of run_trend_call.py>"""
from __future__ import annotations

import json
import sys
from datetime import date
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "quant"), str(ROOT / "backend")]
import day_exit as DX                    # noqa: E402
import quantum as QM                     # noqa: E402
import run_trend_call as X               # noqa: E402
import swing_desk as SW                  # noqa: E402
import trend_call as T                   # noqa: E402

LOT, END = 65, 360
OUT, PAGE = ROOT / "quant" / "results" / "day_exit.json", ROOT / "docs" / "models" / "day_exit.json"


def hs(p: float) -> float:
    return 0.0012 * p + 0.10


def play(z, c, i: int, side: int, turn: float, rule: bool = True, flips: set | None = None) -> tuple | None:
    """One lot bought at minute i: (rupees, exit minute, best gain, why). rule False: held to 15:15. flips: minutes a turn against it was confirmed."""
    if z[4][i] > 3 or not z[0][i] > 0 or i + 1 > END:
        return None
    p0 = float(z[0][i])
    pay = p0 + hs(p0)
    best, bs, why = pay, float(c[i]), "TIME"
    for j in range(i + 1, END + 1):
        bid, s = float(z[0][j]) - hs(float(z[0][j])), float(c[j])
        best, bs = max(best, bid), max(bs, s) if side > 0 else min(bs, s)
        if rule and j < END:
            w = DX.verdict(pay, bid, best, side, s, bs, turn) or ("TURN" if flips and j in flips else None)
            if w:
                why = w
                break
    return (bid - pay) * LOT - QM.charges(p0 * LOT, float(z[0][j]) * LOT), j, best / pay - 1, why


def one(day: str) -> dict | None:
    days = X.DAYS
    i = days.index(day)
    if i < 22:
        return None
    prev = X.DAY[days[i - 1]][-1, 3]
    turn = DX.turn_points(T.day_vol([X.DAY[x][-1, 3] for x in days[i - 21:i]]), float(prev))
    c = X.DAY[day][:, 3]
    out = {"day": day, "neutral": [], "hold": [], "expiry_day": [], "expiry_hold": [], "swing": []}
    for name, base, q in [("neutral", "hold", next((q for e, q in X.OPT[day] if e > day), None)), ("expiry_day", "expiry_hold", next((q for e, q in X.OPT[day] if e == day), None))]:
        if not q or len(q) < 14:
            continue
        for m in range(15, 286, 15):
            for side, kind in ((1, "CE"), (-1, "PE")):
                z = q.get((int(round(c[m] / 50) * 50), kind))
                a, b = (play(z, c, m + 1, side, turn), play(z, c, m + 1, side, turn, False)) if z is not None else (None, None)
                if a and b:
                    out[name].append(a)
                    out[base].append(b)
    q = next((q for e, q in X.OPT[day] if e > day), None)
    if q and len(q) >= 14:
        S, busy = SW.swings([float(x) for x in c[:SW.LAST + 1]], turn), -1
        for n, (m, side, _, _) in enumerate(S):
            if m < SW.FIRST or m < busy:
                continue
            z = q.get((int(round(c[m] / 50) * 50), "CE" if side > 0 else "PE"))
            r = play(z, c, m + 1, side, turn, flips={x[0] for x in S[n + 1:] if x[1] != side}) if z is not None else None
            if r:
                out["swing"].append(r)
                busy = r[1]
    return out


def stat(rows: list, days: int) -> dict:
    v, b = np.array([r[0] for r in rows]), np.array([r[2] for r in rows])
    up = b >= DX.LOCK_AT
    return {"n": len(v), "avg_rs": round(v.mean(), 1), "win_pct": round(100 * (v > 0).mean(), 1), "worst5_rs": round(np.quantile(v, .05)), "per_day": round(len(v) / days, 1),
            "gave_back_pct": round(100 * (v[up] < 0).mean(), 1) if up.any() else None}


def main(argv: list[str]) -> dict:
    import os
    import pickle
    if len(argv) > 7 and os.path.exists(argv[7]):
        a, b = pickle.loads(Path(argv[7]).read_bytes())
        X.DAY.update(a)
        X.OPT.update(b)
    else:
        X.load(argv)
    X.DAYS = sorted(X.DAY)
    days = [d for d in sorted(X.OPT) if d in X.DAY]
    with Pool(4) as p:
        R = [r for r in p.map(one, days, chunksize=8) if r]
    out = {"rule": f"stop {DX.STOP:.0%}, half the gain once up {DX.LOCK_AT:.0%}, NIFTY {DX.TURN} of a day's move back, out by 15:15", "from": R[0]["day"], "to": R[-1]["day"], "made": date.today().isoformat()}
    for k in ("neutral", "hold", "expiry_day", "expiry_hold", "swing"):
        part = lambda f: [x for r in R if f(r["day"]) for x in r[k]]                                                                     # noqa: B023,E731
        nd = lambda f: max(1, sum(1 for r in R if f(r["day"]) and r[k]))                                                                 # noqa: B023,E731
        al, new = (lambda d: True), (lambda d: d >= X.SEALED)                                                                            # noqa: E731
        out[k] = {**stat(part(al), nd(al)), "since_jul_2025": stat(part(new), nd(new)),
                  "by_year": {y: round(np.mean([x[0] for r in R if r["day"][:4] == y for x in r[k]])) for y in sorted({r["day"][:4] for r in R if r[k]}) if y > "2020"}}
    for f in (OUT, PAGE):
        f.write_text(json.dumps(out, indent=1, default=float))
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), indent=1, default=float))
