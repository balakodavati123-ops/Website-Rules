"""Can a NIFTY jump be seen coming, and does buying its first minute pay? 28 Dec 2026: "quantum should have seen it coming from far".

1. beforehand: every 5 minutes, did a big move (half a normal day within 30 minutes) follow, and did each reading of the desk point its way?
2. trades: the at-the-money option bought one minute after backend/jump.py finds a jump, on real option minutes, the live exit rule of the
   2-hour call and all costs; split by your rule's side at that minute.
3. neighbours: the same with other sizes and lengths of the jump, to see whether the result hangs on the numbers picked.

python3 quant/run_jump.py <the eight arguments of run_trend_call.py>   writes quant/results/jump.json and docs/models/jump.json"""
from __future__ import annotations

import json
import pickle
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "quant"), str(ROOT / "backend")]
import jump as J  # noqa: E402
import run_rule_replay as RR  # noqa: E402
import run_trend_call as X  # noqa: E402
import trend_call as T  # noqa: E402

NEW, GRID, BIG = "2025-07-01", [(5, 0.25), (5, 0.35), (10, 0.25), (10, 0.35), (10, 0.5), (15, 0.35), (15, 0.5)], 0.5
DAYS: list[str] = []


def one(day: str) -> tuple[list, list]:
    a, i0 = X.DAY[day], DAYS.index(day)
    q = next((q for e, q in X.OPT[day] if e > day), None)
    if i0 < 21 or q is None:
        return [], []
    e = next(e for e, _ in X.OPT[day] if e > day)
    c, prev, dv = a[:, 3], X.DAY[DAYS[i0 - 1]][-1, 3], T.day_vol([X.DAY[x][-1, 3] for x in DAYS[i0 - 21:i0]])
    vol, bars, sig = dv / 100 * prev, [tuple(r) for r in a], X.rule_at(day)
    trades, before = [], []
    for k, need in GRID:
        J.LOOK, J.NEED, last = k, need, -99
        for m in range(J.FIRST, J.LAST + 1):
            s = J.found(bars, m, vol) if m - last >= J.GAP else 0
            if s:
                last, t = m, X.play(day, e, m, float(c[m]), s)
                if t:
                    trades.append({"day": day, "k": k, "need": need, "m": m, "rule": None if sig is None else int(sig[m]) * s, "rs": t["rs"], "on60": float(s * (c[min(m + 60, 374)] - c[m]) / vol)})
    cum = {x: np.cumsum(z[1]) for x, z in q.items()}
    br, sk0 = RR.breadth_series(X.STK, day), T.skew_of(X.chain_at(q, 16, cum), a[16, 3])
    for m in range(30, 331, 5):
        f = a[m + 1:m + 31]
        up, dn = np.flatnonzero(f[:, 1] >= c[m] + BIG * vol), np.flatnonzero(f[:, 2] <= c[m] - BIG * vol)
        big = 0 if not len(up) and not len(dn) else 1 if len(up) and (not len(dn) or up[0] < dn[0]) else -1
        back = {f"{x}{t}": float(z[2][m - 30]) for (x, t), z in q.items() if not np.isnan(z[2][m - 30])}
        P, Q = T.price_score(bars[:m + 1], prev, dv)["score"], T.option_score(X.chain_at(q, m, cum), float(c[m]), back, sk0, [])["score"]
        lean = 0.0 if br is None else float(br[0][m] - br[1][m])
        before.append({"day": day, "big": big, "price score": np.sign(P) * (abs(P) >= 0.2), "option money": np.sign(Q) * (abs(Q) >= 0.2), "2-hour call": T.side_of(P, Q), "your rule": 0 if sig is None else int(sig[m]),
                       "the 50 stocks": np.sign(lean) * (abs(lean) >= 20), "last 30 minutes": np.sign(c[m] - c[m - 30]) * (abs(c[m] - c[m - 30]) >= 0.15 * vol)})
    return trades, before


def stats(g: pd.DataFrame) -> dict:
    f = lambda v: {"n": int(len(v)), "win_pct": round(100 * float((v > 0).mean()), 1), "avg_rs": round(float(v.mean()))} if len(v) else {"n": 0}          # noqa: E731
    v = g.rs.sort_values()
    return {**f(v), "median_rs": round(float(v.median())), "worst_rs": round(float(v.min())), "without_best_10_rs": round(float(v[:-10].mean())) if len(v) > 20 else None,
            "average_day_rs": round(float(g.groupby("day").rs.mean().mean())), "before_jul_2025": f(g[g.day < NEW].rs), "since_jul_2025": f(g[g.day >= NEW].rs)}


def main(argv: list[str]) -> dict:
    global DAYS
    a, b = pickle.loads(Path(argv[7]).read_bytes())
    X.DAY.update(a)
    X.OPT.update(b)
    X.STK.update(RR.load_stocks(argv[6]))
    DAYS = sorted(X.DAY)
    with Pool(4) as p:
        got = p.map(one, [d for d in sorted(X.OPT) if d in X.DAY and X.OPT[d]], chunksize=8)
    G, B = pd.DataFrame([r for x in got for r in x[0]]), pd.DataFrame([r for x in got for r in x[1]])
    main_ = G[(G.k == 10) & (G.need == 0.35)]
    seen = {}
    for n in list(B.columns)[2:]:
        s, w = B[B[n] != 0], B[(B[n] != 0) & (B.big != 0)]
        seen[n] = {"big_moves": int(len(w)), "right_side_pct": round(100 * float((w[n] == w.big).mean()), 1), "spoke_pct": round(100 * len(s) / len(B), 1),
                   "right_side_pct_average_day": round(100 * float((w[n] == w.big).groupby(w.day).mean().mean()), 1), "big_move_followed_pct": round(100 * float((s.big != 0).mean()), 1)}
    out = {"rule": f"{J.BEFORE}-minute range broken by 0.35 of a normal day's move within 10 minutes, 09:30-14:30, 20 minutes apart", "from": B.day.min(), "to": B.day.max(), "days": int(B.day.nunique()),
           "beforehand": {"readings": int(len(B)), "big_move_followed_pct": round(100 * float((B.big != 0).mean()), 1), "by_reading": seen},
           "after_60_minutes": {"n": int(len(main_)), "went_on_pct": round(100 * float((main_.on60 > 0).mean()), 1), "avg_of_a_normal_day": round(float(main_.on60.mean()), 3)},
           "trades": {"all": stats(main_), "rule_agrees": stats(main_[main_.rule == 1]), "rule_silent": stats(main_[main_.rule == 0])},
           "neighbours_rule_agrees": {f"{need} of a day in {k} min": stats(g[g.rule == 1]) for (k, need), g in G.groupby(["k", "need"])}}
    (ROOT / "quant/results/jump.json").write_text(json.dumps(out, indent=1))
    (ROOT / "docs/models/jump.json").write_text(json.dumps({k: out[k] for k in ("rule", "from", "to", "days", "beforehand", "after_60_minutes", "trades")}, indent=1))
    return out


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:]), indent=1))
