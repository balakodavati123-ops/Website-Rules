"""The quantum desk tested on REAL NIFTY option prices, 2023-2026.

The earlier test (run_quantum_backtest.py) priced the options with a model both when choosing and when scoring, so a flaw in the model
could not show up in its own score. This test uses real one-minute option prices (Hugging Face dataset thetrademarkk/india-index-options-1m,
CC BY-NC 4.0, educational use; last traded price of each minute, so a half spread of 0.4% + Rs 0.25 and full charges are added):

- each day at 10:00 the desk sees only earlier days, prices the calls and puts at the money and 1-2 strikes either side at their REAL
  10:00 prices (volatility implied from each, as the live desk does from the live chain), and picks its best plan;
- every plan is then played on that option's REAL minute prices: bought at the real price (or at the real price when NIFTY reaches the
  pullback level), sold at the target, the stop, the time limit or 15:29 (the session ended at 15:30 before 7 Dec 2026);
- the same plan is also scored the old way (model prices on NIFTY's real path), to show how far the model is from the market;
- and the real prices give the market's own put and call volatilities, against the India VIX the model uses.

Nearest weekly expiry that is not today (the desk never buys options expiring today).

    python quant/run_quantum_real.py <nifty 1-minute db dir> <dir of options/NIFTY/*.parquet>"""
from __future__ import annotations

import glob
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "quant"))
sys.path.insert(0, str(ROOT / "backend"))
import quantum as Q                       # noqa: E402
from run_open_close import load_days      # noqa: E402

OUT = ROOT / "quant" / "results" / "quantum_real.json"
PAGE = ROOT / "docs" / "models" / "quantum_real_record.json"
M0, LOT, FROM, LAST_M = 44, 65, "2023-01-01", 374          # decide after the 09:59 minute (10:00); the session's last minute 15:29


def load_real(opt_dir: str, spot_at: dict[str, float], band: float = 400.0) -> dict:
    """{day: {"exp": expiry, "px": {(strike, "CE"/"PE"): 375 minute closes, gaps filled forward}}} for the nearest expiry after the day."""
    import pandas as pd
    out: dict = {}
    for f in sorted(glob.glob(os.path.join(opt_dir, "*.parquet"))):
        e = Path(f).stem
        if os.path.getsize(f) < 1000:
            continue
        df = pd.read_parquet(f, columns=["timestamp", "close", "trading_day", "strike", "option_type"])
        df["m"] = df["timestamp"].dt.hour * 60 + df["timestamp"].dt.minute - 555
        df = df[(df["m"] >= 0) & (df["m"] < 375)]
        for d, g in df.groupby("trading_day"):
            d = str(d)
            if d >= e or d in out or d not in spot_at:
                continue
            g = g[(g["strike"] - spot_at[d]).abs() <= band]
            px = {}
            for (k, t), h in g.groupby(["strike", "option_type"]):
                a = np.full(375, np.nan)
                a[h["m"].to_numpy()] = h["close"].to_numpy()
                for i in range(1, 375):
                    if np.isnan(a[i]):
                        a[i] = a[i - 1]
                px[(float(k), str(t))] = a
            if px:
                out[d] = {"exp": e, "px": px}
    return out


def mins_to(d: str, e: str, m: int) -> float:
    x, y = date.fromisoformat(d), date.fromisoformat(e)
    days = sum(1 for k in range(1, (y - x).days + 1) if (x + timedelta(days=k)).weekday() < 5)
    return float((Q.DAY_MIN - (m + 1)) + Q.DAY_MIN * days)


def half_spread(mid: float) -> float:
    return 0.004 * mid + 0.25


def candidates(px: dict, spot: float, mte: float) -> list[dict]:
    atm = round(spot / 50) * 50
    out = []

    def leg(k, kind):
        a = px.get((float(k), kind))
        if a is None or not (a[M0] > 0.5):
            return None
        mid = float(a[M0])
        iv = Q.implied(mid, spot, k, mte, kind)
        if not iv or iv <= 0:
            return None
        hs = half_spread(mid)
        return {"strike": float(k), "kind": kind, "bid": mid - hs, "ask": mid + hs, "iv": iv, "key": None, "series": a}
    for st in (0, 1, 2):
        for kind, sgn in (("CE", 1), ("PE", -1)):
            k = atm + sgn * st * 50
            g = leg(k, kind)
            if g:
                out.append({"name": f"{kind}{'+' + str(st) if st else ''}", "side": sgn, "legs": [g]})
    c, p = leg(atm, "CE"), leg(atm, "PE")
    if c and p:
        out.append({"name": "straddle", "side": 0, "legs": [c, p]})
    return out


def _entry(c: dict, plan: dict, spot_path: np.ndarray, V: np.ndarray, spot: float, end: int, hs: float):
    dip = plan.get("dip") or 0
    if dip:
        hit = (spot_path <= spot - dip) if c["side"] > 0 else (spot_path >= spot + dip)
        win = min(60, end)
        ok = hit[:win].any()
        f = int(np.argmax(hit[:win]))
        return np.array([f if ok else -1]), np.array([V[0, f if ok else 0] * (1 + hs)])
    ask = sum(g["ask"] for g in c["legs"])
    return np.zeros(1, int), np.array([ask])


def realize(c: dict, plan: dict, spot_path: np.ndarray, spot: float, mte: float, end: int, real: bool) -> float:
    """The plan played on the day: real=True on the options' real minute prices, else on model prices along NIFTY's real path."""
    if real:
        V = sum(g["series"][M0 + 1: M0 + 2 + end] for g in c["legs"])[None, :]
    else:
        T = mte - np.arange(1, end + 2)
        V = sum(Q.bs(spot_path[None, : end + 1], g["strike"], T, g["iv"], g["kind"]) for g in c["legs"])
    mid = sum((g["bid"] + g["ask"]) / 2 for g in c["legs"])
    hs = min(0.2, max(0.002, sum(g["ask"] - g["bid"] for g in c["legs"]) / mid / 2))
    e_at, epx = _entry(c, plan, spot_path, V, spot, end, hs)
    return float(Q.play(V, epx, e_at, end, LOT, len(c["legs"]), hs, plan["target"], plan["stop"], plan["hold"])[0])


def iv_at(px: dict, spot: float, k: float, kind: str, m: int, mte: float) -> float | None:
    a = px.get((float(k), kind))
    if a is None or not (a[m] > 0.5):
        return None
    v = Q.implied(float(a[m]), spot, k, mte, kind)
    return v if v and v > 0 else None


def run(db: str, opt_dir: str) -> dict:
    B = Q.load_bank()
    days = {d: a for d, a in load_days(db)}
    pos = {d: i for i, d in enumerate(B["days"])}
    todo = [d for d in B["days"] if d >= FROM and d in days]
    real = load_real(opt_dir, {d: float(days[d][M0, 3]) for d in todo})
    print("days with real option prices:", len(real), "of", len(todo), flush=True)
    rows = []
    for n, d in enumerate(todo):
        if d not in real:
            continue
        i, a, R0 = pos[d], days[d], real[d]
        spot = float(a[M0, 3])
        r = B["r"][i]
        _, rng, rv = Q._so_far(r, M0)
        move = float(np.cumsum(r[: M0 + 1])[-1])
        f0 = np.array([B["vix_prev"][i], B["vix_open"][i] / B["vix_prev"][i] - 1, B["gap"][i], move, float(rng), float(rv)])
        mte = mins_to(d, R0["exp"], M0)
        C = candidates(R0["px"], spot, mte)
        if len(C) < 5:
            continue
        R = Q.plan(B, f0, M0, spot, float(B["vix_open"][i]), C, mte, LOT, before=d, exit_m=LAST_M)
        if not R.get("ok"):
            continue
        end = LAST_M - (M0 + 1)
        sp = a[M0 + 1:, 3]
        byname = {c["name"]: c for c in C}
        cands = []
        for p in R["plans"]:
            c = byname[p["name"]]
            cands.append({"name": p["name"], "side": p["side"], "ev": p["ev"], "ev_check": p["ev_check"], "p": p["p_profit"], "dip": p.get("dip"),
                          "plan": [p["target"], p["stop"], p["hold"]], "real": round(realize(c, p, sp, spot, mte, end, True), 1),
                          "model": round(realize(c, p, sp, spot, mte, end, False), 1)})
        atm = round(spot / 50) * 50
        m14 = 284                                                         # 14:00
        mte14 = mins_to(d, R0["exp"], m14)
        s14 = float(a[m14, 3])
        ivs = {f"{kind}{off:+d}": [iv_at(R0["px"], spot, atm + off, kind, M0, mte), iv_at(R0["px"], s14, atm + off, kind, m14, mte14)]
               for kind in ("CE", "PE") for off in (-100, -50, 0, 50, 100)}
        best = cands[0]
        rows.append({"day": d, "exp": R0["exp"], "spot": spot, "s14": s14, "close": float(a[-1, 3]), "vix_prev": float(B["vix_prev"][i]),
                     "vix_open": float(B["vix_open"][i]), "check": R["check"], "best": best["name"], "cands": cands, "iv": ivs})
        if n % 50 == 0:
            print(d, len(rows), flush=True)
    return summarise(rows)


def _s(x):
    """Stats over the trades that were filled (exactly 0: the pullback never came, no trade)."""
    x = np.asarray(x, dtype=float)
    miss = int((x == 0).sum())
    x = x[x != 0]
    return {"n": int(len(x)), "not_filled": miss, "avg_rs": round(float(x.mean()), 1) if len(x) else None, "total_rs": round(float(x.sum())) if len(x) else 0,
            "win_pct": round(float((x > 0).mean() * 100), 1) if len(x) else None}


def summarise(rows: list[dict]) -> dict:
    yrs = sorted({r["day"][:4] for r in rows})

    def block(sel):
        g = [(r, c) for r in rows for c in sel(r)]
        return {"real": _s([c["real"] for _, c in g]), "model": _s([c["model"] for _, c in g]), "predicted_avg_rs": round(float(np.mean([c["ev"] for _, c in g])), 1) if g else None,
                "by_year_real": {y: _s([c["real"] for r, c in g if r["day"][:4] == y]) for y in yrs}}
    best = lambda r: r["cands"][:1]                                                                  # noqa: E731
    buy = lambda r: [c for c in r["cands"][:1] if c["ev"] > 0 and r["check"] > 0]                   # noqa: E731
    out = {"period": [rows[0]["day"], rows[-1]["day"]], "days": len(rows), "decide_at": "10:00", "exit": "plan's own, or 15:29",
           "source": "Hugging Face thetrademarkk/india-index-options-1m (CC BY-NC 4.0), real 1-minute option prices",
           "best_plan_every_day": block(best), "buy_signal": block(buy)}
    for kind in ("CE", "PE"):
        out[f"best_{kind}_every_day"] = block(lambda r, k=kind: [next(c for c in r["cands"] if c["name"].startswith(k))] if any(c["name"].startswith(k) for c in r["cands"]) else [])
    out["picks"] = {k: int(v) for k, v in zip(*np.unique([r["best"] for r in rows], return_counts=True))}
    ev = np.array([c["ev"] for r in rows for c in r["cands"]])
    re = np.array([c["real"] for r in rows for c in r["cands"]])
    mo = np.array([c["model"] for r in rows for c in r["cands"]])
    out["model_vs_real"] = {"corr_predicted_real": round(float(np.corrcoef(ev, re)[0, 1]), 3), "corr_model_real": round(float(np.corrcoef(mo, re)[0, 1]), 3),
                            "avg_model_minus_real_rs": round(float((mo - re).mean()), 1),
                            "by_side": {s: {"model": round(float(np.mean([c["model"] for r in rows for c in r["cands"] if c["side"] == sv])), 1),
                                            "real": round(float(np.mean([c["real"] for r in rows for c in r["cands"] if c["side"] == sv])), 1)}
                                        for s, sv in (("calls", 1), ("puts", -1), ("straddle", 0))}}
    skew = {}
    for key in ("CE-100", "CE-50", "CE+0", "CE+50", "CE+100", "PE-100", "PE-50", "PE+0", "PE+50", "PE+100"):
        v = [r["iv"][key][0] * 100 / r["vix_open"] for r in rows if r["iv"].get(key) and r["iv"][key][0]]
        skew[key] = round(float(np.median(v)), 3) if v else None
    out["iv_over_vix_at_1000"] = skew
    # how the market's volatility moves with NIFTY between 10:00 and 14:00 (the model holds it still)
    x, y = [], []
    for r in rows:
        for key in ("CE+0", "PE+0"):
            a = r["iv"].get(key)
            if a and a[0] and a[1]:
                x.append(np.log(r["s14"] / r["spot"]) * 100)
                y.append((a[1] - a[0]) * 100)
    x, y = np.array(x), np.array(y)
    out["iv_change_per_1pct_nifty_1000_1400"] = {"slope_vol_pts": round(float(np.polyfit(x, y, 1)[0]), 3), "avg_change_vol_pts": round(float(y.mean()), 3), "n": int(len(x))}
    out["rows"] = rows
    return out


def page(R: dict) -> dict:
    """The record the live desk reads (docs/models/quantum_real_record.json): real-price results in the shape of quantum_record.json."""
    return {"period": R["period"], "days": R["days"], "decide_at": R["decide_at"], "source": R["source"], "prices": "real",
            "buy_signal": {**R["buy_signal"]["real"], "predicted_avg_rs": R["buy_signal"]["predicted_avg_rs"], "by_year": R["buy_signal"]["by_year_real"]},
            "best_plan_every_day": {**R["best_plan_every_day"]["real"], "by_year": R["best_plan_every_day"]["by_year_real"]},
            "model_vs_real": R["model_vs_real"], "iv_over_vix_at_1000": R["iv_over_vix_at_1000"], "picks": R["picks"]}


if __name__ == "__main__":
    R = run(sys.argv[1], sys.argv[2])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(R))
    PAGE.write_text(json.dumps(page(R), indent=1))
    print(json.dumps({k: v for k, v in R.items() if k != "rows"}, indent=1))
