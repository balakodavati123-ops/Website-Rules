"""Your rule's signals (backend/flow_agent.py), traded five ways on 2023-2026 real prices: same entries, same exits, different instruments.

The rule's side was right more often than not (quant/run_rule_replay.py: NIFTY went its way 54% of the time), yet buying the at-the-money
option lost to time decay, the spread and charges. This replays the very same trades (as the live paper track: in on a fire 09:45-14:45,
out when it fires the other way or at 15:25, never on expiry day) through:

  option     buy the at-the-money option (the live track; the baseline)
  future     NIFTY future, one lot: NIFTY's move in points (the future moves with it intraday), 0.75 point lost each way, futures charges
  debit W    buy the at-the-money option, sell the one W points further out on the same side (pays less time decay, caps the gain)
  credit W   sell the at-the-money option on the other side, buy the one W points beyond it (collects time decay, risk capped at W)

Real one-minute option prices (Hugging Face: thetrademarkk/india-index-options-1m), half a spread each way per leg (0.4% + Rs 0.25),
full charges per leg. Spread widths are chosen on 2023-24 and judged on 2025-26, which they never saw.

    python quant/run_rule_structures.py <nifty 1-minute db dir> <stock npz dir> <dir of options/NIFTY/*.parquet> [cache.pkl]"""
from __future__ import annotations

import json
import os
import pickle
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
import quantum as Q                      # noqa: E402
import run_rule_replay as RR             # noqa: E402
from run_open_close import load_days     # noqa: E402

OUT = ROOT / "quant" / "results" / "rule_structures.json"
PAGE = ROOT / "docs" / "models" / "rule_structures.json"
LOT, SPLIT = RR.LOT, RR.SPLIT
WIDTHS = (100, 150, 200, 300)
FUT_SLIP = 0.75
FUT_MARGIN = 0.12                        # about 12% of the contract's value, blocked as margin


def fut_charges(buy_value: float, sell_value: float) -> float:
    """Rs 20 a side, exchange 0.00173%, SEBI, STT 0.02% on the sale, stamp 0.002% on the buy, GST."""
    brok, txn, sebi = 40.0, 0.0000173 * (buy_value + sell_value), 0.000001 * (buy_value + sell_value)
    return brok + txn + sebi + 0.0002 * sell_value + 0.00002 * buy_value + 0.18 * (brok + txn + sebi)


def long_leg(px: np.ndarray, i: int, j: int) -> float:
    return RR.trade(px, i, j)


def short_leg(px: np.ndarray, i: int, j: int) -> float:
    e = px[i] - RR.hs(px[i])
    x = px[j] + RR.hs(px[j])
    return float((e - x) * LOT - Q.charges(x * LOT, e * LOT))


def build(db: str, npz_dir: str, opt_dir: str, cache: str | None) -> list[dict]:
    """Every trade the live track would have made, with the prices each structure needs."""
    if cache and os.path.exists(cache):
        return pickle.load(open(cache, "rb"))
    nd = {d: a for d, a in load_days(db) if d >= RR.FROM}
    S = RR.load_stocks(npz_dir)
    OPT, expiries = RR.load_options(opt_dir, set(nd))
    print("days", len(nd), "with options", len(OPT), flush=True)
    rows = []
    for d in sorted(nd):
        if d in expiries or d not in OPT:
            continue
        spot = nd[d][:, 3]
        b = RR.breadth_series(S, d)
        if b is None:
            continue
        sig = RR.signals(*b, RR.flow_series(OPT[d], spot), spot)
        for t in RR.replay_day(sig, spot, OPT[d]):
            m, j, side, k = t["m"], t["j"], t["side"], t["strike"]
            px = {}
            for dk in range(-400, 401, 50):
                for kind in ("CE", "PE"):
                    key = (k + dk, kind)
                    if key in OPT[d]:
                        c = OPT[d][key][0]
                        px[f"{int(k + dk)}{kind}"] = (float(c[m]), float(c[j]))
            rows.append({"day": d, "m": m, "j": j, "side": side, "k": k, "spot_in": float(spot[m]), "spot_out": float(spot[j]), "px": px,
                         "exp": OPT[d]["exp"]})
    if cache:
        pickle.dump(rows, open(cache, "wb"))
    return rows


def leg(r: dict, strike: float, kind: str, short: bool) -> float | None:
    p = r["px"].get(f"{int(strike)}{kind}")
    if not p or not (p[0] > 0.5) or np.isnan(p[0]) or np.isnan(p[1]):
        return None
    a = np.array(p)
    return short_leg(a, 0, 1) if short else long_leg(a, 0, 1)


def results(r: dict) -> dict:
    """₹ per lot for each structure on one trade (None where a leg had no price)."""
    s, k = r["side"], r["k"]
    T, O_ = ("CE", "PE") if s > 0 else ("PE", "CE")
    out = {"option": leg(r, k, T, False)}
    pts = (r["spot_out"] - r["spot_in"]) * s
    bv, sv = (r["spot_in"], r["spot_out"]) if s > 0 else (r["spot_out"], r["spot_in"])
    out["future"] = round((pts - 2 * FUT_SLIP) * LOT - fut_charges(bv * LOT, sv * LOT), 1)
    for w in WIDTHS:
        a, b = leg(r, k, T, False), leg(r, k + s * w, T, True)
        out[f"debit {w}"] = round(a + b, 1) if a is not None and b is not None else None
        c, e = leg(r, k, O_, True), leg(r, k - s * w, O_, False)
        out[f"credit {w}"] = round(c + e, 1) if c is not None and e is not None else None
    out["pts"] = round(pts, 1)
    return out


def capital(r: dict, name: str) -> float | None:
    """Money a lot ties up: the premium paid, the most a credit spread can lose, or a future's margin."""
    s, k = r["side"], r["k"]
    T, O_ = ("CE", "PE") if s > 0 else ("PE", "CE")
    p = lambda st, kd: (r["px"].get(f"{int(st)}{kd}") or (None,))[0]
    if name == "future":
        return FUT_MARGIN * r["spot_in"] * LOT
    if name == "option":
        return (p(k, T) or 0) * LOT or None
    w = int(name.split()[1])
    if name.startswith("debit"):
        a, b = p(k, T), p(k + s * w, T)
        return (a - b) * LOT if a and b else None
    a, b = p(k, O_), p(k - s * w, O_)
    return (w - (a - b)) * LOT if a and b else None


def stats(x: list) -> dict:
    x = np.array([v for v in x if v is not None], float)
    if not len(x):
        return {"n": 0}
    eq = np.cumsum(x)
    return {"n": int(len(x)), "avg_rs": round(float(x.mean()), 1), "win_pct": round(float((x > 0).mean() * 100), 1), "total_rs": round(float(x.sum())),
            "worst_rs": round(float(x.min())), "max_drawdown_rs": round(float((np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]).max())),
            "t": round(float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))), 2) if len(x) > 2 and x.std() > 0 else None}


def summarise(rows: list[dict]) -> dict:
    R = [{**r, **results(r)} for r in rows]
    names = ["option", "future"] + [f"debit {w}" for w in WIDTHS] + [f"credit {w}" for w in WIDTHS]
    yrs = sorted({r["day"][:4] for r in R})
    tr = [r for r in R if r["day"] < SPLIT]
    te = [r for r in R if r["day"] >= SPLIT]
    out = {"period": [R[0]["day"], R[-1]["day"]] if R else None, "trades": len(R), "split": SPLIT,
           "right_pct": round(float(np.mean([r["pts"] > 0 for r in R]) * 100), 1), "avg_pts": round(float(np.mean([r["pts"] for r in R])), 2),
           "structures": {}}
    for n in names:
        cap = [capital(r, n) for r in R]
        cap = [c for c in cap if c and np.isfinite(c) and c > 0]
        out["structures"][n] = {"all": stats([r[n] for r in R]), "2023_24": stats([r[n] for r in tr]), "2025_26": stats([r[n] for r in te]),
                                "by_year": {y: stats([r[n] for r in R if r["day"][:4] == y])["avg_rs"] for y in yrs},
                                "capital_rs": round(float(np.median(cap))) if cap else None}
    for kind in ("debit", "credit"):
        best = max(WIDTHS, key=lambda w: out["structures"][f"{kind} {w}"]["2023_24"].get("avg_rs") or -1e9)
        out[f"best_{kind}_on_2023_24"] = {"width": best, "2025_26": out["structures"][f"{kind} {best}"]["2025_26"]}
    return out


if __name__ == "__main__":
    rows = build(*sys.argv[1:4], sys.argv[4] if len(sys.argv) > 4 else None)
    S = summarise(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(S, indent=1))
    PAGE.write_text(json.dumps(S, indent=1))
    for n, v in S["structures"].items():
        a, b, c = v["all"], v["2023_24"], v["2025_26"]
        print(f"{n:11s} n {a['n']:4d} avg {a.get('avg_rs')!s:>7} win {a.get('win_pct')!s:>5}% t {a.get('t')!s:>6} | 23-24 {b.get('avg_rs')!s:>7} | 25-26 {c.get('avg_rs')!s:>7} "
              f"win {c.get('win_pct')!s:>5}% | dd {a.get('max_drawdown_rs')!s:>7} worst {a.get('worst_rs')!s:>6} | capital {v['capital_rs']} | {v['by_year']}")
    print({k: v for k, v in S.items() if k.startswith("best_")}, "right", S["right_pct"], "avg pts", S["avg_pts"])
