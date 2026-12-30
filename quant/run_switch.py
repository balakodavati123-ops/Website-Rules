"""Days that turn round: your breadth-and-flow rule fires one way and later the same day fires the other way. What did the new side make, and
what did it cost to keep the old one? Real NIFTY option prices after costs, on the live exit of the 2-hour call (backend/trend_call.py).

Asked on 30 Dec 2026: calls all morning, NIFTY 25,496 at 09:47 and 25,027 at 15:02, your rule turned to puts at 12:15 and no switch was sent.

  new_side       at the first turn (09:46-14:06), one at-the-money option of the new side, 3 or more days to expiry
  old_side       the at-the-money option of the old side at the same minute: what keeping it would have made
  first_signal   the day's first signal of your rule, bought on its own
  early_against  a reading of 0.50 or more between 11:16 and 11:45, and one option against it; early_none: no reading, either side
Neighbours: 1-10 minutes later, and only when the turn lasts 2-10 minutes. Three ideas were tried (the rule turning, the 2-hour reading turning,
both turning); the rule turning was the only one that held up after July 2025. 23 days is a small sample: it can still be luck.

    python quant/run_switch.py <cache pickle of run_trend_call.py> <stock npz dir>"""
from __future__ import annotations

import json
import pickle
import sys
from datetime import date
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "quant"), str(ROOT / "backend")]
import run_rule_replay as RR        # noqa: E402
import run_trend_call as X          # noqa: E402
import trend_call as T              # noqa: E402

A, B = 30, 290                       # the bars your rule is read on: 09:46 to 14:06
OUT, PAGE = ROOT / "quant" / "results" / "switch.json", ROOT / "docs" / "models" / "switch.json"


def turn(sig, last: int = 1) -> tuple | None:
    """(minute, new side, minute of the first signal) of the day's first turn that lasts `last` minutes, or None."""
    first, m0, run, was = 0, None, 0, 0
    for m in range(A, B + 1):
        s = int(sig[m])
        run, was = (run + 1 if s == was else 1) if s else 0, s
        if s and run >= last:
            if first and s != first:
                return m, s, m0
            if not first:
                first, m0 = s, m
    return None


def one(a) -> list[dict]:
    day, e, rows = a
    c, dte, out = X.DAY[day][:, 3], (date.fromisoformat(e) - date.fromisoformat(day)).days, []

    def add(kind, m, side, **k):
        t = X.play(day, e, m, float(c[m]), side)
        if t:
            out.append({"kind": kind, "day": day, "m": m, "side": side, "dte": dte, **k, **t})

    for m, spot, P, Q in rows:
        if T.EARLY <= m < T.FIRST:
            s = T.side_of(P, Q)
            for side in (1, -1):
                add("early_none" if not s else "early_with" if side == s else "early_against", m, side)
    sig = X.rule_at(day)
    if sig is None:
        return out
    f = next((m for m in range(A, B + 1) if sig[m]), None)
    if f is not None:
        add("first_signal", f, int(sig[f]))
    for last in (1, 2, 3, 5, 10):
        t = turn(sig, last)
        if t:
            m, s, m0 = t
            if last > 1:
                add(f"lasting {last} min", m, s, first=m0)
                continue
            add("new_side", m, s, first=m0)
            add("old_side", m, -s, first=m0)
            for w in (1, 3, 5, 10):
                add(f"{w} min later", m + w, s, first=m0)
    return out


def stat(z: pd.DataFrame) -> dict:
    v = z.rs
    if not len(v):
        return {"n": 0}
    return {"n": len(v), "days": int(z.day.nunique()), "win_pct": round(100 * float((v > 0).mean()), 1), "avg_rs": round(float(v.mean()), 1), "median_rs": round(float(v.median()), 1),
            "worst_rs": round(float(v.min())), "t": round(float(v.mean() / v.std() * len(v) ** 0.5), 2) if len(v) > 2 else None, "from": z.day.min(), "to": z.day.max()}


def full(z: pd.DataFrame) -> dict:
    return {**stat(z), "before_jul_2025": stat(z[z.day < X.SEALED]), "since_jul_2025": stat(z[z.day >= X.SEALED])}


def main(cache: str, stocks: str) -> dict:
    a, b = pickle.loads(Path(cache).read_bytes())
    X.DAY.update(a)
    X.OPT.update(b)
    X.STK.update(RR.load_stocks(stocks))
    days = [d for d in sorted(X.OPT) if d in X.DAY]
    with Pool(4) as p:
        meds, todo = [], []
        for day, e, rows, sk in p.map(X.day_pass, days, chunksize=16):
            h, r = [v for _, v in meds], []
            for m, spot, P, Q0, s in rows:
                lvl = 0.0 if s is None or len(h) < 8 else T._clip((s - np.median(h[-20:])) / max(0.01, float(np.std(h[-20:], ddof=1)))) / 3.5
                r.append((m, spot, P, Q0 + lvl))
            if e:
                todo.append((day, e, r))
            if sk:
                meds.append((day, float(np.median(sk))))
        G = pd.DataFrame([r for x in p.map(one, todo, chunksize=16) for r in x])
    far, near = G[G.dte >= T.MIN_DAYS], G[G.dte < T.MIN_DAYS]
    K = lambda z, k: z[z.kind == k]                                                                         # noqa: E731
    new = K(far, "new_side")
    out = {"rule": "your rule fires one way and later the same day (09:46-14:06) the other way; the first such minute", "days": len(todo), "min_days": T.MIN_DAYS,
           **{k: full(K(far, k)) for k in ("new_side", "old_side", "first_signal")}, "new_side_without_best_2_rs": round(float(new.rs.sort_values()[:-2].mean()), 1),
           "short_dated": {k: full(K(near, k)) for k in ("new_side", "old_side")},
           "neighbours": {k: stat(K(far, k)) for k in G.kind.unique() if k.endswith("later") or k.startswith("lasting")},
           **{k: full(K(G, k)) for k in ("early_with", "early_against", "early_none")}}
    PAGE.write_text(json.dumps(out, indent=1))
    OUT.write_text(json.dumps({**out, "trades": new.round(2).drop(columns="kind").sort_values("day").to_dict("records")}, indent=1))
    return out


if __name__ == "__main__":
    for k, v in main(*sys.argv[1:3]).items():
        print(k, v)
